"""Keyboard navigation and compact output using simulated hardware."""

import hashlib
import json
import re
import sys

import pytest

from nmlb import cli
from nmlb.assessment import load_rules, validate_assessment
from nmlb.model import dumps, loads
from nmlb.summary import size


@pytest.fixture
def terminal(monkeypatch, capsys):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(type(sys.stdout), "isatty", lambda self: True)
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("COLORTERM", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setenv("NMLB_LANG", "en")
    return capsys


def test_keyboard(terminal, private, tree, context, monkeypatch):
    monkeypatch.chdir(private)
    monkeypatch.setenv("HOME", str(private))
    answers = iter(
        [
            "bad",
            "1",
            "",
            "3",
            "Lab",
            "4",
            "",
            "4",
            "i",
            "-",
            "i",
            "missing",
            "i",
            "saved.json",
            "",
            "4",
            "1",
            "",
            "5",
            "1",
            "6",
        ]
    )
    (private / "saved.json").write_bytes(dumps(cli.scan(context, tree)))
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    assert cli.main(["--lang", "pt-BR", "--no-color"], root=tree, context=context) == 0
    out, err = terminal.readouterr()
    msg = cli.messages("pt-BR")
    assert msg["retry"] in err and err.count(msg["invalid"]) == 2
    assert out.count(msg["uses"]) == 3 and "\033" not in out + err
    assert "Lab" in out and cli.messages("en")["menu"] in out
    assert len(list((private / "NMLB/reports").glob("nmlb-report-*.json"))) == 1


def test_menu_slash_q_exits(terminal, monkeypatch):
    choices = iter(["/q"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(choices))
    assert cli.main([]) == 0
    out, err = terminal.readouterr()
    assert cli.messages("en")["menu"] in out


def test_menu_language_slash_q_goes_back(terminal, monkeypatch):
    choices = iter(["5", "/q", "6"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(choices))
    assert cli.main([]) == 0
    out, err = terminal.readouterr()
    assert cli.messages("en")["bad_answer"] not in err
    assert out.count(cli.messages("en")["menu"]) == 2


def test_assessment_details_after_summary(terminal, tree, context, monkeypatch):
    choices = iter(["v", ""])
    monkeypatch.setattr("builtins.input", lambda prompt: next(choices))
    assert cli.main(["check"], root=tree, context=context) == 0
    out, err = terminal.readouterr()
    assert cli.messages("en")["details_prompt"] in err
    assert "SHA-256" in out


def test_assessment_back_after_summary(terminal, tree, context, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    assert cli.main(["check"], root=tree, context=context) == 0
    out, err = terminal.readouterr()
    assert cli.messages("en")["details_prompt"] in err
    assert "SHA-256" not in out


def test_assessment_details_bad_answer(terminal, tree, context, monkeypatch):
    choices = iter(["x", "/q"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(choices))
    assert cli.main(["check"], root=tree, context=context) == 0
    out, err = terminal.readouterr()
    assert cli.messages("en")["bad_answer"] in err
    assert "SHA-256" not in out


@pytest.mark.parametrize("exception,status", [(KeyboardInterrupt, 130), (EOFError, 0)])
def test_exit(terminal, monkeypatch, exception, status):
    def stop(prompt):
        raise exception

    monkeypatch.setattr("builtins.input", stop)
    assert cli.main([]) == status
    out, err = terminal.readouterr()
    assert cli.messages("en")["menu"] in out
    assert "Traceback" not in err


@pytest.mark.parametrize("stream", ["stdin", "stdout"])
def test_redirect(terminal, monkeypatch, stream):
    monkeypatch.setattr(getattr(sys, stream), "isatty", lambda: False)
    assert cli.main([]) == 0
    assert terminal.readouterr().out.strip() == cli.messages("en")["help"]


def test_colors(terminal, monkeypatch, tree, context):
    def run(*args):
        assert cli.main(["check", *args], root=tree, context=context) == 0
        return terminal.readouterr().out

    colored = run()
    plain = run("--no-color")
    assert "\033[30;43m" in colored and "\033" not in plain
    assert re.sub(r"\033\[[0-9;]*m", "", colored) == plain
    monkeypatch.setenv("COLORTERM", "truecolor")
    assert "48;2;255;222;23" in run()
    assert "\033" not in run("--format", "json")
    monkeypatch.setenv("NO_COLOR", "")
    assert run() == plain
    monkeypatch.delenv("NO_COLOR")
    monkeypatch.setenv("TERM", "dumb")
    assert run() == plain


@pytest.mark.parametrize("lang", ["en", "pt-BR"])
def test_check_once(report, private, monkeypatch, capsys, lang):
    monkeypatch.chdir(private)
    calls = []

    def once(*args):
        calls.append(args)
        return report

    monkeypatch.setattr(cli, "scan", once)
    args = ["--lang", lang, "check"]
    assert cli.main(args) == 0
    assert len(calls) == 1 and not list(private.iterdir())
    compact = capsys.readouterr().out
    msg = cli.messages(lang)
    assert "2 MiB" in compact and msg["attention"] in compact
    assert not any(
        t in compact
        for t in ("SHA-256", "https:", "antiX", "memory.usable_bytes", "\033")
    )
    assert cli.main(["--verbose", *args]) == 0
    details = capsys.readouterr().out
    assert "SHA-256" in details and "antiX" in details and "https:" in details
    assert cli.main([*args, "--format", "json"]) == 0
    result = json.loads(capsys.readouterr().out)
    validate_assessment(result, load_rules())
    assert result["input"]["sha256"] == hashlib.sha256(dumps(report)).hexdigest()
    assert cli.main(["--lang", lang, "scan", "--verbose", "-o", "-"]) == 0
    out, err = capsys.readouterr()
    assert loads(out.encode())["memory"]["usable_bytes"]["value"] == 2097152
    assert msg["verbose_scan"] in err
    assert len(calls) == 4
    (private / "input.json").write_bytes(dumps(report))
    assert cli.main(["--lang", lang, "assess", "input.json"]) == 0
    assert capsys.readouterr().out == compact and len(calls) == 4


def test_saved_text(terminal, tree, context, private, monkeypatch):
    path = private / "report.txt"

    def save(*options):
        return cli.main(
            ["check", "-o", str(path), *options], root=tree, context=context
        )

    assert save() == 0
    assert "\033" not in path.read_text() and "SHA-256" not in path.read_text()
    path.write_text(path.read_text() + "edited")
    assert save("--force") == 5 and path.read_text().endswith("edited")

    def unsupported(*args):
        raise OSError

    monkeypatch.setattr("os.setxattr", unsupported)
    path = private / "portable.txt"
    assert save() == 0 and save("--force") == 5


def test_unknown_and_units(tmp_path, context, capsys):
    msg = cli.messages("en")
    assert size(None, msg) == msg["unknown_fact"]
    assert size(1536, msg) == "1.5 KiB"
    assert size(0, msg) == "0 B"
    assert cli.main(["--lang", "en", "check"], root=tmp_path, context=context) == 6
    out, err = capsys.readouterr()
    assert msg["unknown_fact"] in out and msg["empty"] in err
