import argparse
import json
import os
import sys
from importlib.resources import files
from pathlib import Path

from .io import publish
from .model import dumps, walk_facts
from .render import clean
from .scan import VERSION, Context, scan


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
    parser.add_argument("--version", action="store_true")
    sub = parser.add_subparsers(dest="command").add_parser("scan")
    sub.add_argument("-o", dest="output")
    sub.add_argument("--force", action="store_true")
    sub.add_argument("--label")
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
        if token == "scan":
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
            if not args.command or args.help:
                print(msg[args.command or "help"])
                return 0
            if args.label is not None and not 1 <= len(clean(args.label)) <= 80:
                raise ValueError
        except ValueError:
            warn("usage")
            return 2
        report = scan(context or Context.local(root, os.environ), root)
        if args.label is not None:
            report["label"] = clean(args.label)
        data = dumps(report)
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

        def display(section, field):
            value = report[section][field]["value"]
            return msg["unknown"] if value is None else value

        warn(
            "summary",
            machine=display("machine", "model"),
            model=display("cpu", "model_name"),
            arch=display("cpu", "architecture"),
            ram=display("memory", "usable_bytes"),
        )
        warn("smart")
        if not any(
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
        ):
            warn("empty")
            return 6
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
