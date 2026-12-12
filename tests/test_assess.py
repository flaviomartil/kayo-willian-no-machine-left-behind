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
    "arch,bits,expected,debian12",
    [
        ("arm", True, "not_recommended", "not_recommended"),
        ("riscv", None, "not_recommended", "not_recommended"),
        ("other", True, "not_recommended", "not_recommended"),
        ("x86", False, "not_recommended", "not_evaluable"),
        (None, False, "not_recommended", "not_evaluable"),
        ("x86", None, "not_evaluable", "not_evaluable"),
        (None, True, "not_evaluable", "not_evaluable"),
    ],
)
def test_architecture(machine, arch, bits, expected, debian12):
    machine["cpu"].update(architecture=manual(arch), cpu_64bit_capable=manual(bits))
    assert verdict(machine) == expected
    distributions = result(machine)["distributions"]
    assert [d["verdict"] for d in distributions[2:4]] == [debian12, debian12]
    assert all(d["verdict"] == "not_evaluable" for d in distributions[4:])


@pytest.mark.parametrize(
    "family,generation,i686,bits,debian12,reason",
    [
        (6, None, None, False, "not_evaluable", "inconclusive"),
        # Family and generation are informative only: without explicit
        # capability evidence they cannot make a 32-bit machine eligible.
        (6, "i686", None, None, "not_evaluable", "inconclusive"),
        (None, "i686", None, False, "not_evaluable", "inconclusive"),
        (None, None, True, False, "candidate", None),
        (6, "i686", True, False, "candidate", None),
        (5, None, None, False, "not_recommended", "debian12_cpu"),
        (None, "i586", None, False, "not_recommended", "debian12_cpu"),
        (None, "Pentium", None, False, "not_recommended", "debian12_cpu"),
        (None, "i486", None, False, "not_recommended", "debian12_cpu"),
        (None, None, False, False, "not_recommended", "debian12_cpu"),
        (None, "Pentium M", None, False, "not_evaluable", "inconclusive"),
        (None, "Pentium D", None, None, "not_evaluable", "inconclusive"),
        (None, "Athlon XP", None, False, "not_evaluable", "inconclusive"),
        (None, "MysteryCPU 3000", None, False, "not_evaluable", "inconclusive"),
        (None, None, None, False, "not_evaluable", "inconclusive"),
        (None, None, None, None, "not_evaluable", "inconclusive"),
    ],
)
def test_debian12_cpu_generation(
    machine, family, generation, i686, bits, debian12, reason
):
    machine["cpu"].update(cpu_64bit_capable=manual(bits))
    if family is not None:
        machine["cpu"]["cpu_family"] = manual(family)
    if generation is not None:
        machine["cpu"]["cpu_generation"] = manual(generation)
    if i686 is not None:
        machine["cpu"]["cpu_i686_capable"] = manual(i686)
    rows = {d["id"]: d for d in result(machine)["distributions"]}
    for mode in ("desktop", "no_desktop"):
        row = rows["debian12_" + mode]
        assert row["verdict"] == debian12
        if reason:
            assert row["message_key"] == reason
        if reason == "debian12_cpu":
            assert row["basis"]["reference_id"] == "D12-cpu"
        if debian12 == "not_evaluable":
            assert "cpu.cpu_generation" in row["missing_facts"]
    assert rows["debian13_desktop"]["verdict"] in ("not_recommended", "not_evaluable")
    if reason == "debian12_cpu":
        assessment = result(machine)
        for lang in ("en", "pt-BR"):
            text = render(
                assessment, messages(lang), load_rules()["references"]
            ).decode()
            assert messages(lang)["debian12_cpu"] in text


@pytest.mark.parametrize(
    "bits,family,generation,i686",
    [
        (True, 5, None, None),
        (True, None, "i586", None),
        (True, None, None, False),
        (False, 6, "i586", None),
        (False, 5, "i686", None),
        (False, 6, None, False),
        (False, None, "i686", False),
        (False, None, "i586", True),
        (False, None, "x86-64", None),
    ],
)
def test_debian12_cpu_contradictory_evidence(machine, bits, family, generation, i686):
    # Conflicting signals prove neither eligibility nor exclusion.
    machine["cpu"].update(cpu_64bit_capable=manual(bits))
    if family is not None:
        machine["cpu"]["cpu_family"] = manual(family)
    if generation is not None:
        machine["cpu"]["cpu_generation"] = manual(generation)
    if i686 is not None:
        machine["cpu"]["cpu_i686_capable"] = manual(i686)
    rows = {d["id"]: d for d in result(machine)["distributions"]}
    for mode in ("desktop", "no_desktop"):
        row = rows["debian12_" + mode]
        assert row["verdict"] == "not_evaluable"
        assert row["message_key"] == "inconclusive"
        assert "cpu.cpu_generation" in row["missing_facts"]


@pytest.mark.parametrize(
    "field,value",
    [("cpu_family", 6), ("cpu_generation", "i686"), ("cpu_i686_capable", True)],
)
def test_debian12_cpu_estimated_evidence(machine, field, value):
    # Estimates cannot establish mandatory capacity (see value()).
    machine["cpu"].update(
        cpu_64bit_capable=manual(False),
        **{field: {"source": "estimated", "value": value, "basis": "input"}},
    )
    rows = {d["id"]: d for d in result(machine)["distributions"]}
    row = rows["debian12_desktop"]
    assert row["verdict"] == "not_evaluable"
    assert "cpu.cpu_generation" in row["missing_facts"]


def test_debian12_without_minimum_cpu(machine):
    # A catalog entry without an established minimum must not revive the
    # old any-x86 rule: unknown 32-bit eligibility stays inconclusive.
    rules = load_rules()
    for entry in rules["distributions"]:
        if entry["id"] == "debian12":
            for key in ("minimum_cpu", "minimum_cpu_family", "minimum_cpu_generation"):
                entry.pop(key, None)
    machine["cpu"].update(cpu_64bit_capable=manual(False), cpu_family=manual(6))
    rows = {d["id"]: d for d in result(machine, rules=rules)["distributions"]}
    assert rows["debian12_desktop"]["verdict"] == "not_evaluable"
    assert "cpu.cpu_generation" in rows["debian12_desktop"]["missing_facts"]
    machine["cpu"].update(cpu_64bit_capable=manual(True))
    rows = {d["id"]: d for d in result(machine, rules=rules)["distributions"]}
    assert rows["debian12_desktop"]["verdict"] == "candidate"


def test_debian13_fallback_without_catalog_entry(machine):
    # Missing Debian 13 entry: profiles stay inconclusive (catalog.*) even
    # when Debian 12 CPU evidence is present; Debian 12 rows still assess.
    rules = load_rules()
    rules["distributions"] = [
        e for e in rules["distributions"] if e["id"] != "debian13"
    ]
    machine["cpu"].update(
        cpu_64bit_capable=manual(False),
        cpu_family=manual(6),
        cpu_generation=manual("i686"),
        cpu_i686_capable=manual(True),
    )
    r = result(machine, rules=rules)
    assert all(p["verdict"] == "not_evaluable" for p in r["profiles"])
    assert all(
        ("catalog.debian13." + p["mode"]) in p["missing_facts"] for p in r["profiles"]
    )
    rows = {d["id"]: d for d in r["distributions"]}
    assert rows["debian12_desktop"]["verdict"] == "candidate"


def test_debian12_older_report_without_cpu_fields(machine):
    # Pre-change 0.1 reports lack cpu_family/cpu_generation/cpu_i686_capable.
    # Absent capability evidence must stay inconclusive, never silently eligible.
    machine["cpu"].update(cpu_64bit_capable=manual(False))
    for key in ("cpu_family", "cpu_generation", "cpu_i686_capable"):
        machine["cpu"].pop(key, None)
    rows = {d["id"]: d for d in result(machine)["distributions"]}
    for mode in ("desktop", "no_desktop"):
        row = rows["debian12_" + mode]
        assert row["verdict"] == "not_evaluable"
        assert row["message_key"] == "inconclusive"
        assert "cpu.cpu_generation" in row["missing_facts"]


def test_debian12_collected_cpu_missing_flags(context, tmp_path):
    # End-to-end: /proc/cpuinfo with family 6 but no flags yields an i686
    # generation observation and no capability field. With otherwise
    # sufficient hardware, the inferred generation must stay inconclusive.
    proc = tmp_path / "proc"
    proc.mkdir()
    (proc / "cpuinfo").write_text(
        "processor: 0\ncpu family: 6\nmodel name: Synthetic CPU\n"
    )
    (proc / "meminfo").write_text("MemTotal: 2097152 kB\nSwapTotal: 0 kB\n")
    report = scan(context, tmp_path, now=NOW)
    for item in report["collection"]["collectors"]:
        if item["id"] == "storage":
            item["status"] = "partial"
            item["reason"] = "not_available"
    disk = drive()
    for key in ("size_bytes", "removable", "interface"):
        disk[key] = detected(disk[key]["value"], "sysfs:block")
    report["storage"].update(enumeration="complete", devices=[disk])
    assert report["memory"]["usable_bytes"] == detected(2 * G, "proc:meminfo")
    assert report["cpu"]["cpu_family"] == detected(6, "proc:cpuinfo")
    assert report["cpu"]["cpu_generation"] == detected("i686", "proc:cpuinfo")
    assert "cpu_i686_capable" not in report["cpu"]
    rows = {d["id"]: d for d in result(report)["distributions"]}
    for mode in ("desktop", "no_desktop"):
        row = rows["debian12_" + mode]
        assert row["verdict"] == "not_evaluable"
        assert row["message_key"] == "inconclusive"
        assert "cpu.cpu_generation" in row["missing_facts"]


@pytest.mark.parametrize(
    "boot,width,expected",
    [
        ("uefi", 32, "not_evaluable"),
        ("uefi", 64, "candidate"),
        ("bios", None, "candidate"),
    ],
)
def test_debian12_boot_media(machine, boot, width, expected):
    # Bookworm table assumes swap and a non-Live image; 32-bit UEFI still
    # needs a verified boot medium for either Debian 12 mode.
    machine["cpu"].update(
        cpu_64bit_capable=manual(False),
        cpu_family=manual(6),
        cpu_generation=manual("i686"),
        cpu_i686_capable=manual(True),
    )
    machine["firmware"].update(boot_mode=manual(boot), uefi_bitness=manual(width))
    rows = {d["id"]: d for d in result(machine)["distributions"]}
    row = rows["debian12_desktop"]
    assert row["verdict"] == expected
    assert {"swap", "non_live"} <= set(row["checks"])
    if width == 32:
        assert "firmware.uefi32_media" in row["missing_facts"]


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


def test_debian12_thresholds(machine):
    # Bookworm i386 table: desktop 1 GB/2 GB/10 GB, no desktop 256 MB/512 MB/4 GB.
    machine["cpu"].update(
        cpu_64bit_capable=manual(False),
        cpu_family=manual(6),
        cpu_generation=manual("i686"),
        cpu_i686_capable=manual(True),
    )
    cases = [
        (2 * G, 10 * G, "candidate", "candidate"),
        (512 * M, 4 * G, "limited", "candidate"),
        (256 * M, 4 * G, "limited", "limited"),
        (2 * G, 4 * G - 1, "limited", "limited"),
    ]
    for ram, disk, desktop, no_desktop in cases:
        machine["memory"].update(usable_bytes=manual(ram), installed_bytes=manual(ram))
        machine["storage"]["devices"] = [drive(disk)]
        rows = {d["id"]: d for d in result(machine)["distributions"]}
        assert rows["debian13_desktop"]["verdict"] == "not_recommended"
        assert rows["debian12_desktop"]["verdict"] == desktop
        assert rows["debian12_no_desktop"]["verdict"] == no_desktop
        assert "cpu.arch_exclusion" not in rows["debian12_desktop"]["finding_ids"]
        assert "cpu.arch_exclusion" in rows["debian13_desktop"]["finding_ids"]


def test_research_entries_inconclusive(machine):
    rules = load_rules()
    r = result(machine)
    rows = {d["id"]: d for d in r["distributions"]}
    assert rows["debian12_desktop"]["verdict"] == "candidate"
    for key in ("antix26", "void", "mx25"):
        row = rows[key]
        assert row["active"] is False
        assert row["verdict"] == "not_evaluable"
        assert row["message_key"] == key
        assert row["missing_facts"] == ["catalog." + key + ".requirements"]
        assert row["basis"]["url"] == rules["references"][row["basis"]["reference_id"]]
        assert row["evidence"][0]["path"] == "cpu.architecture"
    stale = result(machine, NOW + timedelta(days=181))
    assert all(d["verdict"] == "not_evaluable" for d in stale["distributions"])
    assert stale["distributions"][2]["clock_status"] == "stale"
    assert "catalog.stale" in stale["distributions"][2]["missing_facts"]
    for lang in ("en", "pt-BR"):
        text = render(r, messages(lang), rules["references"]).decode()
        assert messages(lang)["void"] in text
        assert messages(lang)["mx25"] in text
        assert "Debian 12 i386" in text


def test_catalog_integrity():
    from datetime import date

    rules = load_rules()
    entries = rules["distributions"]
    by_id = {e["id"]: e for e in entries}
    assert set(by_id) == {"debian13", "debian12", "antix26", "void", "mx25"}
    assert {e["id"] for e in entries if e["active"]} == {"debian13", "debian12"}
    for entry in entries:
        assert entry["reference"] in rules["references"]
        if entry.get("architecture_reference"):
            assert entry["architecture_reference"] in rules["references"]
        if entry.get("cpu_reference"):
            assert entry["cpu_reference"] in rules["references"]
        date.fromisoformat(entry["verified_at"])
        if entry["support_end"]:
            assert date.fromisoformat(entry["support_end"]) > date.fromisoformat(
                entry["verified_at"]
            )
    for url in rules["references"].values():
        assert url.startswith("https://") and len(url) <= 256

    def amount(text):
        number, unit = text.split()
        return int(number) * {"MB": M, "GB": G}[unit]

    for entry in entries:
        if not entry["active"]:
            assert entry["requirements"] is None
            continue
        assert set(entry["requirements"]) == {"desktop", "no_desktop"}
        for limits in entry["requirements"].values():
            assert amount(limits["minimum"]) <= amount(limits["recommended"])
            assert amount(limits["disk"]) > 0
    assert by_id["debian13"]["requires_64bit"] is True
    assert by_id["debian12"]["requires_64bit"] is False
    assert by_id["debian12"]["minimum_cpu"] == {
        "architecture": "x86",
        "family": 6,
        "generation": "i686",
    }
    assert by_id["debian12"]["minimum_cpu_family"] == 6
    assert by_id["debian12"]["minimum_cpu_generation"] == "i686"
    assert by_id["debian12"]["cpu_reference"] in rules["references"]
    assert by_id["debian12"]["boot_media"] == {
        "live": False,
        "swap": True,
        "installer": {"desktop": "graphical", "no_desktop": "text"},
    }
    assert by_id["debian12"]["support_end"] == "2028-06-30"
    assert by_id["debian12"]["requirements"] == {
        "desktop": {"minimum": "1 GB", "recommended": "2 GB", "disk": "10 GB"},
        "no_desktop": {
            "minimum": "256 MB",
            "recommended": "512 MB",
            "disk": "4 GB",
            "installer": "text",
        },
    }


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
