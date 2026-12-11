"""Simulated computers and Android contexts. No physical device captures."""

import io
import os
import stat
import sys
from datetime import datetime, timezone

import pytest
from jsonschema import Draft202012Validator

from nmlb import cli, reports
from nmlb.assessment import assess, load_rules
from nmlb.manual import capacity
from nmlb.model import SCHEMA, dumps, loads, walk_facts
from nmlb.scan import Context

ANDROID = Context("android", False, 10000, "3.13", "phone-release", "aarch64", 64)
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
    pytest.fail("Must not inspect the phone")


@pytest.mark.parametrize("lang", ["en", "pt-BR"])
@pytest.mark.parametrize("context", [ANDROID, Context("linux", True, 10000, "3.11")])
def test_complete(lang, context, monkeypatch, capsys, home):
    monkeypatch.setattr(cli, "scan", forbid)
    answers(
        monkeypatch,
        [*FULL, "999", "6", "4096", "4096 MiB", "2", "Updated", "a", "Alias"],
    )
    assert cli.main(["--lang", lang, "manual", "-o", "-"], context=context) == 0
    out, err = capsys.readouterr()
    msg = cli.messages(lang)
    assert msg["bad_answer"] in err and msg["review"] in err and msg["uses"] in err
    r = loads(out.encode())
    Draft202012Validator(SCHEMA).validate(r)
    assert r["mode"] == "manual" and r["collection"] == {"collectors": []}
    assert r["label"] == "Alias" and r["machine"]["model"]["value"] == "Updated"
    assert all(f["source"] in ("manual", "unknown") for f in walk_facts(r))
    assert r["os"]["kernel_arch"]["value"] is None
    assert "phone-release" not in out + err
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
        cli.main(
            ["--lang", "en", "manual", "--label", "Lab", "-o", "-"], context=ANDROID
        )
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
    assert cli.main(["manual"], context=ANDROID) == 2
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
    assert cli.main(["manual", "-o", "-"], context=ANDROID) == 0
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


def configure(home, path):
    config = home / ".config"
    config.mkdir(mode=0o700)
    (config / "user-dirs.dirs").write_text(f'XDG_DOCUMENTS_DIR="{path}"\n')


@pytest.mark.parametrize("mobile", [False, True])
def test_destination(home, monkeypatch, mobile, context, capsys):
    docs = home / "Meus documentos"
    docs.mkdir(mode=0o700)
    configure(home, "$HOME/Meus documentos")
    base = home if mobile else docs
    folder = base / "NMLB/reports"
    assert reports.library(mobile) == folder and not folder.exists()
    answers(monkeypatch, FULL + ["a", "Work"])
    assert cli.main(["manual"], context=ANDROID if mobile else context) == 0
    (path,) = folder.iterdir()
    assert loads(path.read_bytes())["label"] == "Work"
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert str(home) not in capsys.readouterr().err
    assert cli.main(["assess", str(path)], context=ANDROID) == 0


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
    assert reports.library(False) == home / "NMLB/reports"
    assert not (home / "NMLB").exists()


def test_absolute_docs_and_config(home, monkeypatch):
    config = home / "config"
    config.mkdir(mode=0o700)
    docs = home / "data"
    docs.mkdir(mode=0o700)
    (config / "user-dirs.dirs").write_text(f'XDG_DOCUMENTS_DIR="{docs}"')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    assert reports.library(False) == docs / "NMLB/reports"


def test_same_second(home, report, monkeypatch):
    monkeypatch.setattr(cli, "scan", lambda *a: report)
    for name in ("One", "Two"):
        assert cli.main(["scan", "--force", "--label", name]) == 0
    assert {
        loads(p.read_bytes())["label"] for p in reports.library(False).iterdir()
    } == {"One", "Two"}


def test_no_unsafe_directory(home, report, monkeypatch):
    monkeypatch.setattr(cli, "scan", lambda *a: report)
    (home / "NMLB").symlink_to(home)
    assert cli.main(["scan"]) == 5
    assert not (home / "reports").exists()


def test_ignore_invalid_saved(home, report, monkeypatch, capsys):
    folder = reports.library(False, True)
    (folder / "bad.json").write_bytes(b"{}")
    (folder / "bad-link.json").symlink_to(folder / "safe.json")
    os.mkfifo(folder / "pipe.json")
    data = dumps(dict(report, label="LabPC"))
    (folder / "control.json").write_bytes(data.replace(b"LabPC", rb"\u001b[31mLab\nPC"))
    (folder / "safe.json").write_bytes(data)
    answers(monkeypatch, ["2", "1"])
    assert reports.browse(False, cli.messages("en"), lambda k: None) == data
    out = capsys.readouterr().out
    assert "1  LabPC" in out and "2  " not in out and "\033" not in out


def test_termux_navigation(home, monkeypatch, capsys):
    monkeypatch.setattr(cli, "scan", forbid)
    answers(
        monkeypatch,
        ["1", "3", "2", "/q", "5", "2", "2", *FULL, "s", "Laptop", "4", "1", "6"],
    )
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert cli.main([], context=ANDROID) == 0
    out, err = capsys.readouterr()
    assert "Analyze this" not in out and "Salvar relatório de hardware" not in out
    assert "Laptop" in out and "Possibilidades de uso" in out
    assert cli.messages("en")["cancelled"] in err


def test_android_external_import(home, report, monkeypatch, capsys):
    monkeypatch.setattr(cli, "scan", forbid)
    path = home / "external.json"
    path.write_bytes(dumps(report))
    answers(monkeypatch, ["4", "i", str(path), "6"])
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert cli.main([], context=ANDROID) == 0
    out, err = capsys.readouterr()
    assert "Synthetic CPU" in out and not err
    assert not (home / "NMLB").exists()


def test_legacy_termux_no_local_inventory(home, monkeypatch, capsys):
    monkeypatch.setenv("TERMUX_VERSION", "simulation")
    monkeypatch.setattr(Context, "local", forbid)
    answers(monkeypatch, [""] * 14 + ["s", ""])
    assert cli.main(["manual", "-o", "-"]) == 0
    assert loads(capsys.readouterr().out.encode())["mode"] == "manual"


@pytest.mark.parametrize("cmd", ["scan", "check"])
def test_mobile_refuses_automatic(cmd, home, capsys, monkeypatch):
    monkeypatch.setenv("TERMUX_VERSION", "simulation")
    assert cli.main([cmd]) == 4
    assert "nmlb manual" in capsys.readouterr().err
    assert not list(home.iterdir())


def test_protect_manual_output(home, monkeypatch):
    path = home / "output.json"
    path.write_text("unrelated")
    for force in ([], ["--force"]):
        answers(monkeypatch, FULL + ["s", ""])
        assert cli.main(["manual", "-o", str(path), *force]) == 5
        assert path.read_text() == "unrelated"


def test_library_changed_after_display(home, report, monkeypatch):
    folder = reports.library(False, True)
    path = folder / "machine.json"
    path.write_bytes(dumps(report))

    def replace(prompt):
        path.rename(folder / "previous.json")
        path.write_bytes(dumps(dict(report, label="Other")))
        return "1"

    monkeypatch.setattr("builtins.input", replace)
    warnings = []
    assert reports.browse(False, cli.messages("en"), warnings.append) is None
    assert warnings == ["invalid"]
