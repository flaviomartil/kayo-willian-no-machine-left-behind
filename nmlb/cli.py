import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from importlib.resources import files
from pathlib import Path

from .assessment import (
    assess_with_machine,
    load_rules,
    validate_assessment,
    validate_previous,
)
from .io import publish, read_report
from .manual import Cancelled, Form, ask_label, label, questionnaire
from .model import dumps, walk_facts
from .report_text import render, validate_text
from .reports import browse, store
from .scan import VERSION, Context, scan
from .summary import hardware, palette, size, style, summary


class Parser(argparse.ArgumentParser):
    def __init__(self, **kwargs):
        super().__init__(add_help=False, allow_abbrev=False, **kwargs)
        self.add_argument("-h", "--help", action="store_true")

    def error(self, message):
        raise ValueError


def parse(argv):
    parser = Parser(prog="nmlb")
    parser.add_argument("--lang", choices=["en", "pt-BR"])
    parser.add_argument("--no-color", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--version", action="store_true")
    commands = parser.add_subparsers(dest="command")
    for name in ("scan", "assess", "check", "manual"):
        sub = commands.add_parser(name)
        for flag in ("--verbose", "--no-color"):
            sub.add_argument(flag, action="store_true", default=argparse.SUPPRESS)
        sub.add_argument(
            "-o", dest="output", default=None if name in ("scan", "manual") else "-"
        )
        sub.add_argument("--force", action="store_true")
        if name in ("scan", "manual"):
            sub.add_argument("--label")
        else:
            sub.add_argument("--format", choices=("text", "json"), default="text")
        if name == "assess":
            sub.add_argument("report", nargs="?")
    return parser.parse_args(argv)


def messages(lang):
    if not lang:
        lang = os.getenv("NMLB_LANG")
    if lang not in ("en", "pt-BR"):
        locale = next(
            (os.getenv(k) for k in ("LC_ALL", "LC_MESSAGES", "LANG") if os.getenv(k)),
            "",
        )
        lang = "pt-BR" if locale.lower().replace("-", "_").startswith("pt_br") else "en"
    return json.loads(files("nmlb").joinpath("i18n", lang + ".json").read_bytes())


def main(argv=None, *, root=Path("/"), context=None):
    argv = sys.argv[1:] if argv is None else argv
    # Select translated usage errors even when argument parsing fails.
    language = None
    for index, token in enumerate(argv):
        if token in ("scan", "assess", "check", "manual"):
            break
        if token == "--lang" and index + 1 < len(argv):
            language = argv[index + 1]
        elif token.startswith("--lang="):
            language = token.partition("=")[2]
    msg = messages(language)

    def warn(key, **params):
        print(msg[key].format(**params), file=sys.stderr)

    try:
        try:
            args = parse(argv)
            if args.version:
                print("nmlb", VERSION)
                return 0
            if args.help or (
                not args.command and not (sys.stdin.isatty() and sys.stdout.isatty())
            ):
                print(
                    msg[
                        "manual_help"
                        if args.command == "manual"
                        else args.command or "help"
                    ]
                )
                return 0
            if args.command == "assess" and not args.report:
                raise ValueError
            if args.command in ("scan", "manual") and args.label is not None:
                args.label = label(args.label)
        except ValueError:
            warn("usage")
            return 2
        system = context.system if context else sys.platform
        android = (
            context.android
            if context
            else Context.android_environment(root, os.environ)
        )
        if system != "linux" or android:
            raise NotImplementedError
        if not args.command:
            return menu(args, msg, warn, root, context)
        return execute(args, msg, warn, root, context)
    except Cancelled:
        warn("cancelled")
        return 2
    except EOFError:
        if args.command == "manual":
            warn("cancelled")
            return 2
        print()
        return 0
    except NotImplementedError:
        warn("platform")
        return 4
    except KeyboardInterrupt:
        warn("interrupt")
        return 130
    except Exception:
        warn("internal")
        return 1


def menu(options, msg, warn, root, context):
    colors = palette(sys.stdout, options.no_color)
    while True:
        print(style("No Machine Left Behind", colors))
        print(msg["menu"])
        answer = input(msg["choose"] + " ").strip().lower()
        if answer in ("6", "0", "q", "/q"):
            return 0
        if answer == "5":
            option = input("1 English   2 Português (Brasil) > ").strip()
            if option in ("1", "2"):
                msg.update(messages("en" if option == "1" else "pt-BR"))
            elif option and option.casefold() != "/q":
                warn("bad_answer")
            continue
        command = {"1": "check", "2": "manual", "3": "scan", "4": "assess"}.get(answer)
        if not command:
            warn("retry")
            continue
        args = parse([command])
        args.no_color = options.no_color
        args.verbose = options.verbose
        if command == "assess":
            data = browse(msg, warn)
            if data is not None:
                run_assessment(args, msg, warn, data)
            continue
        try:
            if command == "scan":
                args.label = ask_label(msg)
            execute(args, msg, warn, root, context)
        except Cancelled:
            warn("cancelled")
        except EOFError:
            warn("cancelled")
            return 2
        print()


def has_hardware(report):
    return any(
        f["source"] == "detected"
        for key in (
            "machine",
            "cpu",
            "memory",
            "storage",
            "firmware",
            "battery",
            "network",
            "graphics",
        )
        for f in walk_facts(report[key])
    )


def assess_manual(args, msg, warn, data):
    view = parse(["assess"])
    view.verbose = args.verbose
    view.no_color = args.no_color
    return run_assessment(view, msg, warn, data, to_stderr=args.output == "-")


def execute(args, msg, warn, root, context):
    if args.command == "assess":
        return run_assessment(args, msg, warn)
    if args.command == "manual":
        form = Form(msg)
        name = args.label
        ask_name = True
        pending = None
        while True:
            try:
                report, evaluate = questionnaire(msg, name, form, ask_name=ask_name)
            except (Cancelled, EOFError):
                if pending is not None:
                    return pending
                raise
            ask_name = False
            name = report.get("label")
            data = dumps(report)
            status = save_machine(args, msg, warn, report, data)
            if status == 0:
                if evaluate:
                    return assess_manual(args, msg, warn, data)
                return 0
            pending = status
            # Saving failed: keep the form/report for correction at review
            # or for an alternate destination. Giving up preserves status 5;
            # an assessment is only shown after a successful save.
            while True:
                print(msg["save_retry"], end=" ", file=sys.stderr, flush=True)
                try:
                    choice = input("").strip()
                except (EOFError, StopIteration):
                    return status
                lowered = choice.casefold()
                if lowered in ("", "/q", "q"):
                    return status
                if lowered == "r":
                    break
                if args.output != choice:
                    args.output = choice
                    args.force = False
                status = save_machine(args, msg, warn, report, data)
                if status == 0:
                    if evaluate:
                        return assess_manual(args, msg, warn, data)
                    return 0
    report = scan(context or Context.local(root, os.environ), root)
    if args.command == "scan" and args.label is not None:
        report["label"] = args.label
    data = dumps(report)
    if args.command == "check":
        status = run_assessment(args, msg, warn, data)
    else:
        status = save_machine(args, msg, warn, report, data)
    if not status and not has_hardware(report):
        warn("empty")
        return 6
    return status


def save_machine(args, msg, warn, report, data):
    stamp = report["generated_at"].replace("-", "").replace(":", "")
    try:
        if args.output == "-":
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
        elif args.output is None:
            name, folder = store(data, stamp)
            warn("default_saved", folder=folder, name=name)
        else:
            publish(args.output, data, args.force)
            warn("saved")
    except (OSError, ValueError):
        warn("output")
        return 5
    if report["mode"] == "manual":
        warn(
            "manual_summary"
            if any(f["source"] == "manual" for f in walk_facts(report))
            else "manual_empty"
        )
        return 0
    warn(
        "summary",
        model=report["cpu"]["model_name"]["value"] or msg["unknown"],
        arch=report["cpu"]["architecture"]["value"] or msg["unknown"],
        ram=size(report["memory"]["usable_bytes"]["value"], msg),
    )
    warn("smart")
    if args.verbose:
        warn("verbose_scan")
        for collector in report["collection"]["collectors"]:
            print(
                "  ",
                collector["id"],
                collector["status"],
                collector.get("reason", ""),
                file=sys.stderr,
            )
    return 0


def run_assessment(args, msg, warn, data=None, *, to_stderr=False):
    rules = load_rules()
    try:
        source = None
        if data is None:
            data, source = read_report(
                args.report, sys.stdin.buffer if args.report == "-" else None
            )
        machine, result = assess_with_machine(data, datetime.now(timezone.utc), rules)
    except (OSError, ValueError, OverflowError, RecursionError):
        warn("invalid")
        return 3
    validate_assessment(result, rules)
    interactive = False
    if args.format == "json":
        output = (
            json.dumps(
                result, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2
            )
            + "\n"
        ).encode()

        def validate(data):
            validate_previous(data, rules)
    elif args.verbose:
        output = render(result, msg, rules["references"], hardware(machine, msg))
        validate = validate_text
    else:
        terminal = not to_stderr and args.output == "-" and sys.stdout.isatty()
        interactive = terminal and sys.stdin.isatty()
        colors = palette(sys.stdout, args.no_color) if terminal else {}
        width = min(80, shutil.get_terminal_size().columns) if terminal else 80
        output = summary(machine, result, msg, colors, width)
        validate = validate_text
    try:
        if to_stderr:
            sys.stderr.write(output.decode())
        elif args.output == "-":
            sys.stdout.buffer.write(output)
            sys.stdout.buffer.flush()
        else:
            publish(
                args.output,
                output,
                args.force,
                validate=validate,
                source=source,
                text_report=args.format == "text",
                compact=args.format == "text" and not args.verbose,
            )
            warn("saved")
    except (ValueError, OSError):
        warn("output")
        return 5
    if interactive:
        details = render(result, msg, rules["references"], hardware(machine, msg))
        while True:
            print(msg["details_prompt"], end=" ", file=sys.stderr, flush=True)
            try:
                choice = input("").strip().casefold()
            except (EOFError, OSError, StopIteration):
                break
            if not choice or choice == "/q":
                break
            if choice in ("v", "d"):
                sys.stdout.buffer.write(details)
                sys.stdout.buffer.flush()
            else:
                warn("bad_answer")
    return 0
