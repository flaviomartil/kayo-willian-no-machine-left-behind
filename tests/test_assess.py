"""Synthetic boundary cases. No values in this file are measurements."""

import hashlib
import json
import socket
import subprocess
import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from nmlb.assessment import SCHEMA, assess, load_rules, validate_assessment
from nmlb.cli import main, messages
from nmlb.model import collector_status, detected, dumps, unknown
from nmlb.report_text import render
from nmlb.scan import scan

NOW = datetime(2026, 12, 11, 23, 59, tzinfo=timezone.utc)
G = 2**30
M = 2**20


def manual(value):
    return (
        {"source": "manual", "value": value}
        if value is not None
        else unknown("not_provided")
    )


def drive(size=10 * G, removable=False, name="disk0"):
    return dict(
        id=name,
        size_bytes=manual(size),
        removable=manual(removable),
        interface=manual("sata_or_ata"),
        model=unknown(),
        media=unknown(),
        health={
            key: unknown()
            for key in (
                "smart_overall",
                "pending_sectors",
                "reallocated_sectors",
                "emmc_pre_eol_raw",
                "emmc_life_a_raw",
                "emmc_life_b_raw",
            )
        },
    )


@pytest.fixture
def machine(context, tmp_path):
    report = scan(context, tmp_path, now=NOW)
    report.update(mode="manual", collection={"collectors": []})
    report["cpu"].update(architecture=manual("x86"), cpu_64bit_capable=manual(True))
    report["memory"]["usable_bytes"] = manual(2 * G)
    report["storage"].update(enumeration="complete", devices=[drive()])
    return report


def result(machine, now=NOW, rules=None):
    rules = rules or load_rules()
    r = assess(dumps(machine), now, rules)
    validate_assessment(r, rules)
    return r


def verdict(machine, index=0):
    r = result(machine)
    assert r["profiles"][index]["verdict"] == r["distributions"][index]["verdict"]
    return r["profiles"][index]["verdict"]


@pytest.mark.parametrize(
    "i,minimum,recommended,disk", [(0, G, 2 * G, 10 * G), (1, 512 * M, G, 4 * G)]
)
@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize(
    "field",
    ["minimum", "recommended", "disk", "installed_minimum", "installed_recommended"],
)
def test_thresholds(machine, i, minimum, recommended, disk, delta, field):
    expected = "candidate"
    if field == "disk":
        machine["storage"]["devices"] = [drive(disk + delta)]
        if delta < 0:
            expected = "limited"
    else:
        amount = (minimum if field.endswith("minimum") else recommended) + delta
        installed = field.startswith("installed")
        machine["memory"].update(
            usable_bytes=manual(None if installed else amount),
            installed_bytes=manual(amount if installed else None),
        )
        if amount < minimum and not installed:
            expected = "not_evaluable"
        elif amount < recommended:
            expected = "limited"
    assert verdict(machine, i) == expected


@pytest.mark.parametrize(
    "usable,installed,expected",
    [
        (None, None, "not_evaluable"),
        (G - 1, G - 1, "limited"),
        (G - 1, G, "not_evaluable"),
        (G - 1, 2 * G, "not_evaluable"),
        (G, 2 * G, "limited"),
        (2 * G, G, "not_evaluable"),
        (2 * G, 2 * G, "candidate"),
        (None, 2 * G, "candidate"),
    ],
)
def test_divergent(machine, usable, installed, expected):
    machine["memory"].update(
        usable_bytes=manual(usable), installed_bytes=manual(installed)
    )
    assert verdict(machine) == expected


@pytest.mark.parametrize(
    "arch,bits,expected",
    [
        ("arm", True, "not_recommended"),
        ("riscv", None, "not_recommended"),
        ("other", True, "not_recommended"),
        ("x86", False, "not_recommended"),
        (None, False, "not_recommended"),
        ("x86", None, "not_evaluable"),
        (None, True, "not_evaluable"),
    ],
)
def test_architecture(machine, arch, bits, expected):
    machine["cpu"].update(architecture=manual(arch), cpu_64bit_capable=manual(bits))
    assert verdict(machine) == expected
    assert all(
        d["verdict"] == "not_evaluable" for d in result(machine)["distributions"][2:]
    )


@pytest.mark.parametrize(
    "width,expected", [(32, "not_evaluable"), (64, "candidate"), (None, "candidate")]
)
def test_firmware(machine, width, expected):
    machine["firmware"].update(
        boot_mode=manual("uefi"), uefi_bitness=manual(width), secure_boot=manual(True)
    )
    assert verdict(machine) == expected


@pytest.mark.parametrize(
    "enumeration,disks,expected",
    [
        ("complete", [], "limited"),
        ("partial", [], "not_evaluable"),
        ("unknown", [], "not_evaluable"),
        ("partial", [drive()], "candidate"),
        ("partial", [drive(9 * G)], "not_evaluable"),
        ("complete", [drive(6 * G), drive(6 * G, name="disk1")], "limited"),
        ("complete", [drive(10 * G, True)], "limited"),
        ("complete", [drive(10 * G, None)], "not_evaluable"),
        ("complete", [drive(9 * G, None)], "limited"),
        ("complete", [drive(None)], "not_evaluable"),
        ("complete", [drive(10 * G), drive(None, name="other")], "candidate"),
    ],
)
def test_disks(machine, enumeration, disks, expected):
    machine["storage"].update(devices=disks, enumeration=enumeration)
    assert verdict(machine) == expected


@pytest.mark.parametrize(
    "days,clock,expected",
    [
        (-1, "untrusted", "not_evaluable"),
        (0, "trusted_for_rules", "candidate"),
        (180, "trusted_for_rules", "candidate"),
        (181, "stale", "not_evaluable"),
    ],
)
def test_dates(machine, days, clock, expected):
    machine["generated_at"] = "2001-01-01T00:00:00Z"
    r = result(machine, NOW + timedelta(days=days))
    assert r["rules"]["clock_status"] == clock
    assert r["profiles"][0]["verdict"] == expected


def test_clocks_and_support(machine):
    rules = load_rules()
    entries = rules["distributions"]
    entries[0]["support_end"] = "2026-12-11"
    entries[1]["verified_at"] = "2026-12-12"
    r = result(machine, rules=rules)
    assert r["rules"]["clock_status"] == "untrusted"
    assert r["distributions"][0]["clock_status"] == "stale"
    assert r["profiles"][0]["verdict"] == "not_evaluable"
    entries[0]["support_end"] = None
    rules["updated_at"] = "2026-12-12"
    assert result(machine, rules=rules)["profiles"][1]["clock_status"] == "untrusted"


def test_inactive(machine):
    rules = load_rules()
    rules["distributions"][0]["active"] = False
    r = result(machine, rules=rules)
    assert all(p["verdict"] == "not_evaluable" for p in r["profiles"])
    assert all(p["missing_facts"][0].startswith("catalog.") for p in r["profiles"])


def test_deterministic(machine, monkeypatch):
    data = b"  " + dumps(machine) + b"\n"
    rules = load_rules()
    before = deepcopy(rules)

    def forbidden(*a, **kw):
        pytest.fail("Unexpected I/O")

    with monkeypatch.context() as m:
        m.setattr(subprocess, "Popen", forbidden)
        m.setattr(socket, "socket", forbidden)
        m.setattr(Path, "open", forbidden)
        first = assess(data, NOW, rules)
        assert json.dumps(first) == json.dumps(assess(data, NOW, rules))
    assert first["input"]["sha256"] == hashlib.sha256(data).hexdigest()
    assert before == rules
    Draft202012Validator.check_schema(SCHEMA)
    Draft202012Validator(SCHEMA).validate(first)
    assert SCHEMA == json.loads(Path("schemas/assessment-0.1.schema.json").read_bytes())


@pytest.mark.parametrize(
    "case", ["verdict", "sha", "evidence", "candidate", "research", "extra"]
)
def test_invalid_assessment(machine, case):
    r = result(machine)
    if case == "verdict":
        r["profiles"][0]["verdict"] = "tested"
    elif case == "sha":
        r["input"]["sha256"] = "xyz"
    elif case == "evidence":
        r["profiles"][1]["evidence"] = []
    elif case == "candidate":
        r["profiles"][0]["missing_facts"] = ["cpu.architecture"]
    elif case == "research":
        r["distributions"][-1]["verdict"] = "candidate"
    else:
        r["extra"] = True
    assert not Draft202012Validator(SCHEMA).is_valid(r)
    with pytest.raises(ValueError):
        validate_assessment(r, load_rules())


def test_all_unknown(context, tmp_path):
    report = scan(context, tmp_path)
    r = result(report)
    assert all(
        row["verdict"] == "not_evaluable" for row in r["profiles"] + r["distributions"]
    )
    assert any(row["message_key"] == "collect" for row in r["findings"])
    for lang in ("en", "pt-BR"):
        assert (
            messages(lang)["collect"]
            in render(r, messages(lang), load_rules()["references"]).decode()
        )


@pytest.mark.parametrize(
    "data", [b"", b"{}", b'{"a":1,"a":2}', b"[" * 2000, b"NaN", b" " * 2097153, b"\xff"]
)
def test_invalid_import(data, tmp_path, capsys):
    path = tmp_path / "PRIVATE-CANARY"
    path.write_bytes(data)
    assert main(["assess", str(path)]) == 3
    out, err = capsys.readouterr()
    assert not out and "PRIVATE-CANARY" not in err


def test_pipe(machine):
    data = dumps(machine)
    run = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "nmlb",
            "assess",
            "-",
            "--format",
            "json",
        ],
        input=data,
        capture_output=True,
        timeout=10,
        check=True,
    )
    assert not run.stderr
    r = json.loads(run.stdout)
    Draft202012Validator(SCHEMA).validate(r)
    assert r["input"]["sha256"] == hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("fmt", ["text", "json"])
def test_publish(machine, private, fmt):
    source = private / "input"
    data = dumps(machine)
    source.write_bytes(data)
    dest = private / "assessment"
    args = ["assess", str(source), "--format", fmt, "-o"]
    assert main([*args, str(source), "--force"]) == 5
    alias = private / "alias"
    alias.hardlink_to(source)
    assert main([*args, str(alias), "--force"]) == 5
    assert main([*args, str(dest)]) == 0
    assert main([*args, str(dest)]) == 5
    assert main([*args, str(dest), "--force"]) == 0
    dest.write_bytes(b"arbitrary data")
    assert main([*args, str(dest), "--force"]) == 5
    assert dest.read_bytes() == b"arbitrary data"
    assert source.read_bytes() == data


def test_no_implicit_scan(machine, tmp_path, monkeypatch, capsys):
    def fail(*a, **kw):
        pytest.fail("Unexpected scan")

    monkeypatch.setattr("nmlb.cli.scan", fail)
    path = tmp_path / "input"
    path.write_bytes(dumps(machine))
    assert main(["--lang", "pt-BR", "assess", str(path)]) == 0
    assert "Avaliação de hardware" in capsys.readouterr().out
    assert main(["assess", "--help"]) == 0
    assert main(["assess", str(path), "--format", "html"]) == 2
    assert main(["assess", str(tmp_path / "missing")]) == 3


@pytest.fixture
def scanned(report):
    disk = drive()
    disk.update(
        removable=detected(False, "sysfs:block"),
        interface=detected("sata_or_ata", "sysfs:block"),
        size_bytes=detected(10 * G, "sysfs:block"),
    )
    report["storage"].update(devices=[disk], enumeration="complete")
    report["memory"]["usable_bytes"] = detected(2 * G, "proc:meminfo")
    report["collection"]["collectors"] = [
        collector_status(c["id"], report[c["id"]])
        for c in report["collection"]["collectors"]
    ]
    return report


@pytest.mark.parametrize(
    "model,bus",
    [
        ("Virtual disk", "sata_or_ata"),
        ("QEMU HARDDISK", "nvme"),
        ("Disk", None),
        ("Disk", "other"),
        ("Disk", "usb"),
    ],
)
def test_uncertain_origin(scanned, model, bus):
    disk = scanned["storage"]["devices"][0]
    disk["model"] = detected(model, "sysfs:block")
    disk["interface"] = detected(bus, "sysfs:block") if bus else unknown()
    assert verdict(scanned) == "not_evaluable"


@pytest.mark.parametrize("partial", [True, False])
def test_smart_precedence(scanned, partial):
    disk = scanned["storage"]["devices"][0]
    disk["health"]["smart_overall"] = detected("failed", "smartctl")
    disk["health"]["pending_sectors"] = detected(1, "smartctl")
    disk["health"]["reallocated_sectors"] = detected(2, "smartctl")
    scanned["storage"]["devices"].insert(
        0, dict(drive_copy := deepcopy(disk), id="disk1")
    )
    drive_copy["health"]["smart_overall"] = unknown()
    if partial:
        scanned["cpu"]["architecture"] = unknown()
        scanned["collection"]["collectors"][1] = collector_status("cpu", scanned["cpu"])
    r = result(scanned, NOW + timedelta(days=181 if partial else 0))
    assert r["findings"][0]["severity"] == "critical"
    assert r["profiles"][0]["params"]["device"] == "disk0"
    assert r["profiles"][0]["verdict"] == "not_recommended"
    assert r["findings"][0]["id"] in r["profiles"][0]["finding_ids"]
    scanned["storage"]["devices"][0]["size_bytes"]["value"] += 1
    r = result(scanned)
    assert r["profiles"][0]["verdict"] == ("not_evaluable" if partial else "candidate")
    assert r["findings"][0]["severity"] == "critical"


@pytest.mark.parametrize("indicator", ["life_a", "life_b", "pre_eol"])
@pytest.mark.parametrize("code", [*range(13), 255])
def test_indicators(scanned, indicator, code):
    disk = scanned["storage"]["devices"][0]
    disk["interface"]["value"] = "mmc"
    key = f"emmc_{indicator}_raw"
    disk["health"][key] = detected(f"0x{code:02X}", "sysfs:mmc_" + indicator)
    r = result(scanned)
    found = {
        f["params"]["indicator"]: f for f in r["findings"] if "indicator" in f["params"]
    }
    assert set(found) == {"life_a", "life_b", "pre_eol"}
    item = found[indicator]
    assert item["basis"]["reference_id"] == "mmc-utils"
    assert item["evidence"][0]["path"] == f"storage.devices[disk0].health.{key}"
    if indicator == "pre_eol" and 1 <= code <= 3:
        assert item["message_key"] == ("normal", "warning", "urgent")[code - 1]
        assert item["severity"] == ("info" if code == 1 else "warning")
    elif indicator != "pre_eol" and 1 <= code <= 10:
        assert item["params"]["low"] == 10 * (code - 1)
        assert item["params"]["high"] == 10 * code
        assert item["severity"] == "info"
    elif indicator != "pre_eol" and code == 11:
        assert item["message_key"] == "exceeded" and item["severity"] == "warning"
    else:
        assert item["status"] == "not_evaluable" and "low" not in item["params"]
    for lang in ("en", "pt-BR"):
        text = render(r, messages(lang), load_rules()["references"]).decode()
        if item["severity"] == "warning":
            assert ("back up" if lang == "en" else "backup") in text.lower()


def test_bad_provenance(scanned):
    disk = scanned["storage"]["devices"][0]
    disk["health"]["smart_overall"] = detected("failed", "proc:cpuinfo")
    assert not any(f["severity"] == "critical" for f in result(scanned)["findings"])


def test_retention_and_process(scanned):
    scanned["os"]["python_process_bits"] = detected(32, "python")
    scanned["battery"].update(
        present=unknown(),
        enumeration="complete",
        batteries=[
            dict(
                id="bat0",
                full_capacity=detected(30, "sysfs:power_supply"),
                design_capacity=detected(100, "sysfs:power_supply"),
                capacity_unit=detected("uWh", "sysfs:power_supply"),
                retention_percent=dict(
                    source="estimated", value=30, basis="full/design*100"
                ),
                cycle_count=unknown(),
            )
        ],
    )
    scanned["collection"]["collectors"] = [
        collector_status(c["id"], scanned[c["id"]])
        for c in scanned["collection"]["collectors"]
    ]
    r = result(scanned)
    assert {f["message_key"] for f in r["findings"]} >= {"process32", "retention"}
    assert not any(f["severity"] == "critical" for f in r["findings"])
    assert r["profiles"][0]["verdict"] == "candidate"


def test_catalog_missing(machine):
    rules = load_rules()
    rules["distributions"] = []
    r = result(machine, rules=rules)
    assert not r["distributions"]
    assert all(
        p["verdict"] == "not_evaluable"
        and any(k.startswith("catalog.") for k in p["missing_facts"])
        for p in r["profiles"]
    )


def test_references_and_messages(scanned):
    rules = load_rules()
    disk = scanned["storage"]["devices"][0]
    disk["health"]["smart_overall"] = detected("failed", "smartctl")
    r = result(scanned)
    for group in ("profiles", "distributions", "findings"):
        for item in r[group]:
            assert item["evidence"]
            b = item["basis"]
            assert b["url"] == rules["references"][b["reference_id"]]
    for lang in ("en", "pt-BR"):
        msg = messages(lang)
        text = render(r, msg, rules["references"]).decode()
        assert msg["critical"] in text
        assert msg["disk_failure"].format(device="disk0") in text
    r["profiles"][0]["basis"]["url"] = "https://invalid.example/"
    with pytest.raises(ValueError):
        validate_assessment(r, rules)


@pytest.mark.parametrize("lang", ["en", "pt-BR"])
def test_compact_warnings(scanned, lang):
    from nmlb.summary import summary

    msg = messages(lang)
    disk = scanned["storage"]["devices"][0]
    disk["health"]["smart_overall"] = detected("failed", "smartctl")
    text = summary(scanned, result(scanned), msg, {}, width=40).decode()
    assert max(map(len, text.splitlines())) <= 40
    assert msg["critical"] in text and msg["no_choice"] in text
    assert msg["short_smart_failed"].format(device="disk0") in " ".join(text.split())
    for days, key in [(181, "stale"), (-1, "untrusted")]:
        r = result(scanned, NOW + timedelta(days=days))
        assert msg["short_" + key] in summary(scanned, r, msg, {}).decode()


REUSE_KEYS = (
    "reuse_workloads",
    "reuse_limits",
    "reuse_outcomes",
    "reuse_documented",
    "reuse_heuristic",
    "reuse_physical",
)


def compact_text(source, lang="en"):
    from nmlb.summary import summary

    msg = messages(lang)
    text = " ".join(summary(source, result(source), msg, {}).decode().split())
    return msg, text


def network_adapter(bound=None, driver=None):
    return dict(
        id="net0",
        kind=manual("ethernet"),
        bus=unknown(),
        operstate=unknown(),
        speed_mbps=unknown(),
        driver_bound=manual(bound),
        driver=manual(driver) if driver is not None else unknown(),
        vendor_id=unknown(),
        device_id=unknown(),
    )


@pytest.mark.parametrize("lang", ["en", "pt-BR"])
def test_compact_drops_unconditional_reuse_guidance(scanned, lang):
    msg, text = compact_text(scanned, lang)
    for key in REUSE_KEYS:
        assert msg[key] not in text
    verbose = render(result(scanned), msg, load_rules()["references"]).decode()
    for key in REUSE_KEYS:
        assert msg[key] in verbose


@pytest.mark.parametrize("lang", ["en", "pt-BR"])
def test_compact_recommendations_follow_hardware(machine, lang):
    msg, text = compact_text(machine, lang)
    assert msg["free_space"] in text
    for key in ("swap", "connectivity", "drivers", "non_live", "workload"):
        assert msg[key] not in text, key


def test_compact_recommends_swap_for_low_memory(machine):
    msg = messages("en")
    machine["memory"]["usable_bytes"] = manual(512 * M)
    _, text = compact_text(machine)
    assert msg["swap"] in text


def test_compact_recommends_swap_for_unknown_memory(machine):
    msg = messages("en")
    machine["memory"].update(usable_bytes=unknown(), installed_bytes=unknown())
    _, text = compact_text(machine)
    assert msg["swap"] in text


def test_compact_omits_free_space_without_eligible_disk(machine):
    msg = messages("en")
    machine["storage"]["devices"][0]["size_bytes"] = unknown()
    _, text = compact_text(machine)
    assert msg["free_space"] not in text


def test_compact_recommends_network_checks_from_adapters(machine):
    msg = messages("en")
    machine["network"].update(
        enumeration="partial",
        adapters=[network_adapter(bound=True, driver="e1000e")],
    )
    _, text = compact_text(machine)
    assert msg["connectivity"] in text
    assert msg["drivers"] not in text

    machine["network"]["adapters"] = [network_adapter()]
    _, text = compact_text(machine)
    assert msg["drivers"] in text


def test_compact_recommends_drivers_for_unknown_graphics_driver(machine):
    msg = messages("en")
    machine["graphics"].update(
        enumeration="partial",
        adapters=[
            dict(
                id="gpu0",
                model=unknown(),
                driver_bound=unknown(),
                driver=unknown(),
                vendor_id=unknown(),
                device_id=unknown(),
            )
        ],
    )
    _, text = compact_text(machine)
    assert msg["drivers"] in text


def test_compact_keeps_unknown_fact_warnings(machine):
    msg, text = compact_text(machine)
    assert msg["verify_boot"] in text
    assert msg["verify_health"] in text
