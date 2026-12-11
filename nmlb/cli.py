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
from .model import dumps, walk_facts
from .render import clean
from .report_text import render, validate_text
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
    for name in ("scan", "assess", "check"):
        sub = commands.add_parser(name)
        for flag in ("--verbose", "--no-color"):
            sub.add_argument(flag, action="store_true", default=argparse.SUPPRESS)
        sub.add_argument("-o", dest="output", default=None if name == "scan" else "-")
        sub.add_argument("--force", action="store_true")
        if name == "scan":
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
        if token in ("scan", "assess", "check"):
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
                print(msg[args.command or "help"])
                return 0
            if args.command == "assess" and not args.report:
                raise ValueError
            if (
                args.command == "scan"
                and args.label is not None
                and not 1 <= len(clean(args.label)) <= 80
            ):
                raise ValueError
        except ValueError:
            warn("usage")
            return 2
        if not args.command:
            return menu(args, msg, warn, root, context)
        return execute(args, msg, warn, root, context)
    except EOFError:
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
        if answer in ("0", "q"):
            return 0
        command = {"1": "check", "2": "scan", "3": "assess"}.get(answer)
        if not command:
            warn("retry")
            continue
        args = parse([command])
        args.no_color = options.no_color
        args.verbose = options.verbose
        if command == "assess":
            path = input(msg["path_prompt"] + " ").strip()
            if not path:
                continue
            if path == "-":
                warn("invalid")
                continue
            args.report = path
        print(flush=True)
        execute(args, msg, warn, root, context)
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


def execute(args, msg, warn, root, context):
    if args.command == "assess":
        return run_assessment(args, msg, warn)
    report = scan(context or Context.local(root, os.environ), root)
    if args.command == "scan" and args.label is not None:
        report["label"] = clean(args.label)
    data = dumps(report)
    if args.command == "check":
        status = run_assessment(args, msg, warn, data)
    else:
        status = save_scan(args, msg, warn, report, data)
    if not status and not has_hardware(report):
        warn("empty")
        return 6
    return status


def save_scan(args, msg, warn, report, data):
    stamp = report["generated_at"].replace("-", "").replace(":", "")
    name = f"nmlb-report-{stamp}.json"
    try:
        if args.output == "-":
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
        else:
            publish(name if args.output is None else args.output, data, args.force)
            warn("saved" if args.output is not None else "default", name=name)
    except (OSError, ValueError):
        warn("output")
        return 5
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


def run_assessment(args, msg, warn, data=None):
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
        terminal = args.output == "-" and sys.stdout.isatty()
        colors = palette(sys.stdout, args.no_color) if terminal else {}
        width = min(80, shutil.get_terminal_size().columns) if terminal else 80
        output = summary(machine, result, msg, colors, width)
        validate = validate_text
    try:
        if args.output == "-":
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
    return 0
