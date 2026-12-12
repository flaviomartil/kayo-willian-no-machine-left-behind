"""Simulated computers on Linux. No physical device captures."""

import io
import os
import stat
import sys
from datetime import datetime, timezone

import pytest
from jsonschema import Draft202012Validator

from nmlb import cli, reports
from nmlb.assessment import assess, load_rules
from nmlb.manual import Cancelled, Form, capacity
from nmlb.model import SCHEMA, dumps, loads, walk_facts
from nmlb.scan import Context

LINUX = Context("linux", False, 10000, "3.13", "host-release", "aarch64", 64)
FULL = [
    "Example",
    "Lab PC",
    "Synthetic CPU",
    "1",
    "1",
    "4 GiB",
    "3900 MiB",
    "1",
    "32 GB",
    "1",
    "3",
    "1",
    "1",
    "1",
    "2",
    "1",
    "2",
    "1",
    "Display",
    "Linux",
]
NOW = datetime(2026, 12, 11, tzinfo=timezone.utc)


@pytest.fixture
def home(private, monkeypatch):
    monkeypatch.setenv("HOME", str(private))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("NMLB_LANG", "en")
    return private


def answers(monkeypatch, values):
    monkeypatch.setattr(sys, "stdin", io.StringIO("".join(a + "\n" for a in values)))


def forbid(*args):
    pytest.fail("Must not inspect the local computer")


@pytest.mark.parametrize("lang", ["en", "pt-BR"])
def test_complete(lang, monkeypatch, capsys, home):
    monkeypatch.setattr(cli, "scan", forbid)
    answers(
        monkeypatch,
        [*FULL, "999", "6", "4096", "1", "2", "Updated", "a", "Alias"],
    )
    assert cli.main(["--lang", lang, "manual", "-o", "-"], context=LINUX) == 0
    out, err = capsys.readouterr()
    msg = cli.messages(lang)
    assert msg["bad_answer"] in err and msg["review"] in err and msg["uses"] in err
    r = loads(out.encode())
    Draft202012Validator(SCHEMA).validate(r)
    assert r["mode"] == "manual" and r["collection"] == {"collectors": []}
    assert r["label"] == "Alias" and r["machine"]["model"]["value"] == "Updated"
    assert all(f["source"] in ("manual", "unknown") for f in walk_facts(r))
    assert r["os"]["kernel_arch"]["value"] is None
    assert "host-release" not in out + err
    assert r["memory"]["installed_bytes"]["value"] == 4 * 2**30
    assert r["storage"]["devices"][0]["size_bytes"]["value"] == 32000000000
    assert r["firmware"]["uefi_bitness"]["value"] == 64
    assert r["network"]["ethernet_present"]["value"] is False
    assert r["network"]["adapters"][0]["driver_bound"]["value"] is None
    assert msg["origin_manual"] in err and not list(home.iterdir())
    assert all(
        p["verdict"] == "candidate"
        for p in assess(out.encode(), NOW, load_rules())["profiles"]
    )


@pytest.mark.parametrize("skip", ["", "?", "Não sei", "I don't know"])
def test_all_unknown(skip, monkeypatch, capsys):
    answers(monkeypatch, [skip] * 14 + ["a"])
    assert (
        cli.main(["--lang", "en", "manual", "--label", "Lab", "-o", "-"], context=LINUX)
        == 0
    )
    out, err = capsys.readouterr()
    assert cli.messages("en")["manual_empty"] in err
    assert all(f["source"] == "unknown" for f in walk_facts(loads(out.encode())))
    assert all(
        p["verdict"] == "not_evaluable"
        for p in assess(out.encode(), NOW, load_rules())["profiles"]
    )


@pytest.mark.parametrize(
    "values", [[], FULL, FULL + ["s"], ["/q"], FULL + ["/q"], FULL + ["s", "/q"]]
)
def test_cancel(values, home, monkeypatch, capsys):
    answers(monkeypatch, values)
    assert cli.main(["manual"], context=LINUX) == 2
    assert not list(home.iterdir()) and not capsys.readouterr().out


def test_interrupt(home, monkeypatch):
    def interrupt(prompt):
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)
    assert cli.main(["manual"]) == 130
    assert not list(home.iterdir())


def test_edit_dependent_answers(monkeypatch, capsys):
    answers(
        monkeypatch,
        FULL
        + [
            "14",
            "2",
            "8",
            "2",
            "2 TB",
            "2",
            "1",
            "1",
            "16 GB",
            "1",
            "5",
            "2",
            "2",
            "s",
            "",
        ],
    )
    assert cli.main(["manual", "-o", "-"], context=LINUX) == 0
    report = loads(capsys.readouterr().out.encode())
    assert report["firmware"]["boot_mode"]["value"] == "bios"
    assert report["firmware"]["uefi_bitness"]["value"] is None
    storage = report["storage"]
    assert storage["enumeration"] == "partial"
    assert [d["removable"]["value"] for d in storage["devices"]] == [False, True]


@pytest.mark.parametrize("bus", ["", "5", "6"])
def test_uncertain_bus(bus, monkeypatch, capsys):
    values = FULL.copy()
    values[10] = bus
    answers(monkeypatch, values + ["s", ""])
    assert cli.main(["manual", "-o", "-"]) == 0
    report = assess(capsys.readouterr().out.encode(), NOW, load_rules())
    for p in report["profiles"]:
        assert p["verdict"] == "not_evaluable"
        assert "storage.devices[disk0].physical_origin" in p["missing_facts"]


@pytest.mark.parametrize(
    "text",
    ["-1 GiB", "0 GB", "32", "nan MB", "1e20 GB", "1 TB extra", "99999999999 TB"],
)
def test_bad_units(text):
    with pytest.raises(ValueError):
        capacity(text)


def test_units():
    assert capacity("2 GiB") == 2048 * 2**20
    assert capacity("2 GB") == 2 * 10**9
    assert capacity("29,1 GiB") == capacity("29.1GiB") == 31245887078


def test_capacity_bare_number_prompts_unit(monkeypatch):
    msg = cli.messages("en")
    form = Form(msg)
    choices = iter(["4096", "2"])  # bare number, then GiB
    monkeypatch.setattr("builtins.input", lambda prompt: next(choices))
    assert form.ask("installed", capacity) == 4096 * 2**30


def test_capacity_bad_unit_then_valid(monkeypatch):
    msg = cli.messages("en")
    form = Form(msg)
    choices = iter(["4096", "9", "1"])  # bare number, bad unit, MiB
    monkeypatch.setattr("builtins.input", lambda prompt: next(choices))
    assert form.ask("installed", capacity) == 4096 * 2**20


def test_capacity_cancel_unit_selection(monkeypatch):
    msg = cli.messages("en")
    form = Form(msg)
    monkeypatch.setattr("builtins.input", lambda prompt: "/q")
    with pytest.raises(Cancelled):
        form.ask("installed", capacity)


def configure(home, path):
    config = home / ".config"
    config.mkdir(mode=0o700)
    (config / "user-dirs.dirs").write_text(f'XDG_DOCUMENTS_DIR="{path}"\n')


def test_destination(home, monkeypatch, context, capsys):
    docs = home / "Meus documentos"
    docs.mkdir(mode=0o700)
    configure(home, "$HOME/Meus documentos")
    folder = docs / "NMLB/reports"
    assert reports.library() == folder and not folder.exists()
    answers(monkeypatch, FULL + ["a", "Work"])
    assert cli.main(["manual"], context=context) == 0
    (path,) = folder.iterdir()
    assert loads(path.read_bytes())["label"] == "Work"
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert str(home) not in capsys.readouterr().err
    assert cli.main(["assess", str(path)], context=LINUX) == 0


@pytest.mark.parametrize(
    "path",
    [
        "$HOME/gone",
        "$HOME/unsafe",
        "$HOME/link",
        "$HOME/../other",
        "$(touch unsafe)",
        "$HOME/",
    ],
)
def test_fallback(home, path):
    configure(home, path)
    (home / "unsafe").mkdir()
    (home / "unsafe").chmod(0o777)
    (home / "link").symlink_to(home)
    assert reports.library() == home / "NMLB/reports"
    assert not (home / "NMLB").exists()


def test_absolute_docs_and_config(home, monkeypatch):
    config = home / "config"
    config.mkdir(mode=0o700)
    docs = home / "data"
    docs.mkdir(mode=0o700)
    (config / "user-dirs.dirs").write_text(f'XDG_DOCUMENTS_DIR="{docs}"')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    assert reports.library() == docs / "NMLB/reports"


def test_same_second(home, report, monkeypatch):
    monkeypatch.setattr(cli, "scan", lambda *a: report)
    for name in ("One", "Two"):
        assert cli.main(["scan", "--force", "--label", name]) == 0
    assert {loads(p.read_bytes())["label"] for p in reports.library().iterdir()} == {
        "One",
        "Two",
    }


def test_no_unsafe_directory(home, report, monkeypatch):
    monkeypatch.setattr(cli, "scan", lambda *a: report)
    (home / "NMLB").symlink_to(home)
    assert cli.main(["scan"]) == 5
    assert not (home / "reports").exists()


def test_ignore_invalid_saved(home, report, monkeypatch, capsys):
    folder = reports.library(True)
    (folder / "bad.json").write_bytes(b"{}")
    (folder / "bad-link.json").symlink_to(folder / "safe.json")
    os.mkfifo(folder / "pipe.json")
    data = dumps(dict(report, label="LabPC"))
    (folder / "control.json").write_bytes(data.replace(b"LabPC", rb"\u001b[31mLab\nPC"))
    (folder / "safe.json").write_bytes(data)
    answers(monkeypatch, ["2", "1"])
    assert reports.browse(cli.messages("en"), lambda k: None) == data
    out = capsys.readouterr().out
    assert "1  LabPC" in out and "2  " not in out and "\033" not in out


def test_external_import(home, report, monkeypatch, capsys):
    monkeypatch.setattr(cli, "scan", forbid)
    path = home / "external.json"
    path.write_bytes(dumps(report))
    answers(monkeypatch, ["4", "i", str(path), "6"])
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert cli.main([], context=LINUX) == 0
    out, err = capsys.readouterr()
    assert "Synthetic CPU" in out and not err
    assert not (home / "NMLB").exists()


def test_protect_manual_output(home, monkeypatch):
    path = home / "output.json"
    path.write_text("unrelated")
    for force in ([], ["--force"]):
        answers(monkeypatch, FULL + ["s", ""])
        assert cli.main(["manual", "-o", str(path), *force]) == 5
        assert path.read_text() == "unrelated"


def test_library_changed_after_display(home, report, monkeypatch, capsys):
    folder = reports.library(True)
    path = folder / "machine.json"
    path.write_bytes(dumps(report))
    calls = []

    def replace(prompt=""):
        calls.append(prompt)
        if len(calls) > 1:
            return ""
        path.rename(folder / "previous.json")
        path.write_bytes(dumps(dict(report, label="Other")))
        return "1"

    monkeypatch.setattr("builtins.input", replace)
    warnings = []
    assert reports.browse(cli.messages("en"), warnings.append) is None
    assert warnings == ["invalid"]
    out = capsys.readouterr().out
    assert "2  Other" in out


def test_manual_bare_capacity_with_unit(monkeypatch, capsys, home):
    answers(
        monkeypatch,
        [
            "Example",
            "Lab PC",
            "Synthetic CPU",
            "1",
            "1",
            "4096",
            "2",
            "2048",
            "2",
            "0",
            "1",
            "2",
            "1",
            "1",
            "1",
            "Display",
            "Linux",
            "s",
            "Lab",
        ],
    )
    assert cli.main(["--lang", "en", "manual", "-o", "-"], context=LINUX) == 0
    out, err = capsys.readouterr()
    r = loads(out.encode())
    assert r["memory"]["installed_bytes"]["value"] == 4096 * 2**30
    assert r["memory"]["usable_bytes"]["value"] == 2048 * 2**30
    assert r["label"] == "Lab"


def test_manual_retains_answers_when_save_fails(monkeypatch, capsys, home):
    def fail_save(args, msg, warn, report, data):
        return 5

    monkeypatch.setattr(cli, "save_machine", fail_save)
    answers(monkeypatch, FULL + ["a", "Retain"])
    assert cli.main(["--lang", "en", "manual"], context=LINUX) == 0
    out, err = capsys.readouterr()
    assert cli.messages("en")["uses"] in out


def test_browse_quit_returns_none(home, report, monkeypatch):
    folder = reports.library(True)
    (folder / "machine.json").write_bytes(dumps(report))
    monkeypatch.setattr("builtins.input", lambda prompt: "/q")
    assert reports.browse(cli.messages("en"), lambda k: None) is None


def test_browse_import_quit_returns_none(home, report, monkeypatch):
    folder = reports.library(True)
    (folder / "machine.json").write_bytes(dumps(report))
    choices = iter(["i", "/q"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(choices))
    assert reports.browse(cli.messages("en"), lambda k: None) is None
