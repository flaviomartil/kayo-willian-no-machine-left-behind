"""Report library: default saving, reopening, collisions and import."""

import copy
import stat

import pytest
from jsonschema import Draft202012Validator

from nmlb import cli, reports
from nmlb.model import SCHEMA, collector_status, dumps, loads, unknown


@pytest.fixture
def home(private, monkeypatch):
    monkeypatch.setenv("HOME", str(private))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("NMLB_LANG", "en")
    return private


def answers(monkeypatch, values):
    remaining = iter(values)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(remaining))


def identified(report, **changes):
    result = copy.deepcopy(report)
    result["machine"]["vendor"] = {
        "source": "detected",
        "value": "ExampleMaker",
        "via": "sysfs:dmi",
    }
    result["machine"]["model"] = {
        "source": "detected",
        "value": "ExampleModel",
        "via": "sysfs:dmi",
    }
    result.update(changes)
    for index, record in enumerate(result["collection"]["collectors"]):
        if record["id"] == "machine":
            result["collection"]["collectors"][index] = collector_status(
                "machine", result["machine"]
            )
    return result


def unidentified(report, **changes):
    result = identified(report, **changes)
    result["machine"]["vendor"] = unknown()
    result["machine"]["model"] = unknown()
    for index, record in enumerate(result["collection"]["collectors"]):
        if record["id"] == "machine":
            result["collection"]["collectors"][index] = collector_status(
                "machine", result["machine"]
            )
    return result


def test_readable_date_and_display_folder(home):
    assert reports.readable_date("2026-12-11T09:05:03Z") == "2026-12-11 09:05 UTC"
    assert reports.readable_date("not a date") == "not a date"
    assert reports.display_folder(home / "Documents/NMLB/reports") == (
        "~/Documents/NMLB/reports"
    )
    assert reports.display_folder(home) == "~"
    assert str(home) not in reports.display_folder(home / "NMLB/reports")


def test_store_collisions_reopen_and_modes(home, report):
    stamp = "20260101T000000Z"
    first = identified(report, label="One")
    second = identified(report, label="Two")
    name, folder = reports.store(dumps(first), stamp)
    assert (name, folder) == (
        f"nmlb-report-{stamp}.json",
        "~/NMLB/reports",
    )
    other, _ = reports.store(dumps(second), stamp)
    assert other == f"nmlb-report-{stamp}-1.json"
    library = reports.library()
    assert stat.S_IMODE(library.stat().st_mode) == 0o700
    assert stat.S_IMODE(library.parent.stat().st_mode) == 0o700
    reopened = {loads(p.read_bytes())["label"] for p in library.iterdir()}
    assert reopened == {"One", "Two"}
    for path in library.iterdir():
        Draft202012Validator(SCHEMA).validate(loads(path.read_bytes()))
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert not list(library.glob(".nmlb-*"))


def test_default_save_message_and_browse_reopen(home, report, monkeypatch, capsys):
    saved = identified(report, label="Lab PC")
    monkeypatch.setattr(cli, "scan", lambda *args: saved)
    assert cli.main(["scan"]) == 0
    out, err = capsys.readouterr()
    msg = cli.messages("en")
    name = f"nmlb-report-{saved['generated_at'].replace('-', '').replace(':', '')}.json"
    assert msg["default_saved"].format(folder="~/NMLB/reports", name=name) in err
    assert str(home) not in err
    answers(monkeypatch, ["1"])
    assert reports.browse(msg, lambda key: None) == dumps(saved)
    out = capsys.readouterr().out
    assert "1  Lab PC - ExampleMaker ExampleModel · 2026-01-01 00:00 UTC" in out


def test_browse_separates_alias_identity_and_date(home, report, monkeypatch, capsys):
    aliased = identified(report, label="Lab PC", generated_at="2026-01-01T00:00:00Z")
    plain = identified(report, generated_at="2026-01-02T03:04:05Z")
    unnamed = unidentified(report, generated_at="2026-01-03T06:07:08Z")
    reports.store(dumps(aliased), "20260101T000000Z")
    reports.store(dumps(plain), "20260102T030405Z")
    reports.store(dumps(unnamed), "20260103T060708Z")
    answers(monkeypatch, [""])
    assert reports.browse(cli.messages("en"), lambda key: None) is None
    out = capsys.readouterr().out
    assert "Report library: ~/NMLB/reports" in out
    assert "1  Unnamed computer · 2026-01-03 06:07 UTC · Local scan" in out
    assert "2  ExampleMaker ExampleModel · 2026-01-02 03:04 UTC · Local scan" in out
    assert (
        "3  Lab PC - ExampleMaker ExampleModel · 2026-01-01 00:00 UTC · Local scan"
        in out
    )
    assert "2026-01-01T00:00:00Z" not in out


def test_browse_empty_library_then_import(home, report, monkeypatch, capsys):
    external = home / "external.json"
    external.write_bytes(dumps(report))
    answers(monkeypatch, ["i", str(external)])
    assert reports.browse(cli.messages("en"), lambda key: None) == dumps(report)
    out = capsys.readouterr().out
    msg = cli.messages("en")
    assert msg["library_location"].format(folder="~/NMLB/reports") in out
    assert msg["no_reports"] in out and msg["no_reports_hint"] in out
    assert not (home / "NMLB").exists()


def test_browse_empty_library_enter_returns(home, monkeypatch, capsys):
    answers(monkeypatch, [""])
    assert reports.browse(cli.messages("en"), lambda key: None) is None
    out = capsys.readouterr().out
    assert cli.messages("en")["no_reports_hint"] in out
    assert not (home / "NMLB").exists()


def test_browse_invalid_external_retries(home, report, monkeypatch):
    valid = home / "valid.json"
    valid.write_bytes(dumps(report))
    invalid = home / "invalid.json"
    invalid.write_bytes(b"{}")
    answers(
        monkeypatch,
        ["i", "-", "i", str(home / "missing.json"), "i", str(invalid), "i", str(valid)],
    )
    warnings = []
    assert reports.browse(cli.messages("en"), warnings.append) == dumps(report)
    assert warnings == ["invalid"] * 3


def test_browse_invalid_saved_counted_and_skipped(home, report, monkeypatch, capsys):
    folder = reports.library(True)
    (folder / "bad.json").write_bytes(b"{}")
    (folder / "good.json").write_bytes(dumps(report))
    answers(monkeypatch, ["1"])
    assert reports.browse(cli.messages("en"), lambda key: None) == dumps(report)
    out = capsys.readouterr().out
    msg = cli.messages("en")
    assert msg["library_location"].format(folder="~/NMLB/reports") in out
    assert msg["invalid_skipped"].format(count=1) in out
    assert "2026-01-01T00:00:00Z" not in out


def test_explicit_destination_collision_and_force(private, tree, context, capsys):
    path = private / "chosen.json"
    assert (
        cli.main(
            ["scan", "-o", str(path), "--label", "One"],
            root=tree,
            context=context,
        )
        == 0
    )
    data = path.read_bytes()
    Draft202012Validator(SCHEMA).validate(loads(data))
    assert loads(data)["label"] == "One"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    capsys.readouterr()
    assert (
        cli.main(
            ["scan", "-o", str(path), "--label", "Two"],
            root=tree,
            context=context,
        )
        == 5
    )
    assert path.read_bytes() == data
    assert (
        cli.main(
            ["scan", "-o", str(path), "--label", "Two", "--force"],
            root=tree,
            context=context,
        )
        == 0
    )
    assert loads(path.read_bytes())["label"] == "Two"
    assert not list(private.glob(".nmlb-*"))
