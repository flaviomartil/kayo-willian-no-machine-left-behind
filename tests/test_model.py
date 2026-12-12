import json
from datetime import datetime
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from nmlb.model import LIMIT, SCHEMA, detected, dumps, loads, unknown, validate
from nmlb.scan import scan

validator = Draft202012Validator(SCHEMA)


def test_schema(report, context, tree):
    validator.check_schema(SCHEMA)
    assert SCHEMA == json.loads(Path("schemas/machine-0.1.schema.json").read_bytes())
    validator.validate(report)
    data = dumps(report)
    assert loads(data) == report
    assert data == dumps(
        scan(context, tree, now=datetime.fromisoformat(report["generated_at"]))
    )
    assert b"PRIVATE-CANARY" not in data


@pytest.mark.parametrize(
    "path,value",
    [
        ("schema_version", "0.2"),
        ("generated_at", "2026-02-29T00:00:00Z"),
        ("label", "a" * 81),
        ("label", "\x1b[31m"),
        ("extra", 0),
        ("mode", "manual"),
        ("privacy.excluded", []),
        ("collection.privilege", "admin"),
        ("cpu.logical_cores.value", True),
        ("cpu.logical_cores.value", 0),
        ("cpu.model_name.value", "a" * 257),
        ("cpu.model_name.note", "a" * 121),
        ("cpu.architecture.value", "amd64"),
        ("cpu.model_name.via", "arbitrary"),
        ("cpu.model_name.reason", "not_available"),
        ("cpu.model_name.value", None),
        ("cpu.model_name", {"source": "manual", "value": "X"}),
        ("cpu.model_name", {"source": "estimated", "value": "X"}),
        ("memory.installed_bytes.value", 1),
        ("memory.installed_bytes.reason", "error"),
        ("storage.enumeration", "none"),
        ("storage.devices", [{}] * 257),
        ("network.wifi_present", detected(True, "sysfs:network")),
        ("firmware.uefi_bitness", detected(32, "sysfs:efi")),
        ("firmware.boot_mode", detected("bios", "sysfs:efi")),
        ("battery.batteries", [{}]),
        ("graphics.adapters", [{}]),
        ("os.id", {"source": "manual", "value": "linux"}),
    ],
)
def test_invalid(report, path, value):
    parent = report
    *keys, field = path.split(".")
    for key in keys:
        parent = parent[key]
    parent[field] = value
    assert not validator.is_valid(report)
    with pytest.raises(ValueError):
        validate(report)


def test_manual_schema_only(context, tmp_path):
    report = scan(context, tmp_path)
    report.update(mode="manual", collection={"collectors": []})
    report["cpu"]["cpu_64bit_capable"] = {"source": "manual", "value": False}
    validator.validate(report)
    validate(report)
    report["cpu"]["model_name"] = detected("X", "proc:cpuinfo")
    assert not validator.is_valid(report)
    with pytest.raises(ValueError):
        validate(report)


def test_network(report):
    adapter = {
        k: unknown()
        for k in (
            "driver",
            "driver_bound",
            "vendor_id",
            "device_id",
            "bus",
            "operstate",
            "speed_mbps",
        )
    }
    adapter.update(id="net0", kind=detected("wifi", "sysfs:network"))
    report["network"].update(
        adapters=[adapter],
        enumeration="partial",
        wifi_present=detected(True, "sysfs:network"),
    )
    next(c for c in report["collection"]["collectors"] if c["id"] == "network")[
        "status"
    ] = "partial"
    validator.validate(report)
    validate(report)
    report["network"]["wifi_present"]["value"] = False
    assert not validator.is_valid(report)
    with pytest.raises(ValueError):
        validate(report)


@pytest.mark.parametrize(
    "data",
    [
        b'{"a":1,"a":2}',
        b"NaN",
        b"Infinity",
        b"1e999",
        b"[" * 40 + b"]" * 40,
        b"[" * 5000 + b"]" * 5000,
        b" " * (LIMIT + 1),
        b"\xff",
    ],
)
def test_strict_input(data):
    with pytest.raises(ValueError):
        loads(data)


def test_retention_requires_evidence(report):
    item = dict(
        id="bat0",
        full_capacity=detected(50, "sysfs:power_supply"),
        design_capacity=detected(100, "sysfs:power_supply"),
        capacity_unit=detected("uWh", "sysfs:power_supply"),
        retention_percent=dict(value=50, source="estimated", basis="full/design*100"),
        cycle_count=unknown(),
    )
    report["battery"].update(
        enumeration="partial",
        batteries=[item],
        present=detected(True, "sysfs:power_supply"),
    )
    next(c for c in report["collection"]["collectors"] if c["id"] == "battery")[
        "status"
    ] = "partial"
    validator.validate(report)
    validate(report)
    item["design_capacity"] = unknown()
    assert not validator.is_valid(report)
    with pytest.raises(ValueError):
        validate(report)


def test_quoted_brackets(report):
    report["label"] = '"' + "[" * 45
    assert loads(dumps(report)) == report


def test_duplicate_key_in_valid_report(report):
    with pytest.raises(ValueError, match="Duplicate"):
        loads(b'{"mode":"scan",' + dumps(report)[1:])


def test_cpu_model_name_multiple_different(context, tree):
    """Differing model names in separated records are exactly unknown parse_error."""
    (tree / "proc" / "cpuinfo").write_text(
        "processor: 0\nmodel name: Intel Core i7\ncpu family: 6\nflags: lm vmx\n"
        "\n"
        "processor: 1\nmodel name: AMD Ryzen 5\ncpu family: 6\nflags: lm vmx\n"
    )
    report = scan(context, tree)
    assert report["cpu"]["model_name"] == unknown("parse_error")
    assert report["cpu"]["architecture"] == detected("x86", "proc:cpuinfo")
    validate(report)


def test_cpu_model_name_incomplete_record(context, tree):
    """A separated record missing model name makes model_name exactly unknown."""
    (tree / "proc" / "cpuinfo").write_text(
        "processor: 0\nmodel name: Synthetic CPU\ncpu family: 6\nflags: lm vmx\n"
        "\n"
        "processor: 1\ncpu family: 6\nflags: lm vmx\n"
    )
    report = scan(context, tree)
    assert report["cpu"]["model_name"] == unknown("parse_error")
    assert report["cpu"]["architecture"] == detected("x86", "proc:cpuinfo")
    validate(report)


def test_cpu_architecture_partial_family_remains_unknown(context, tree):
    """Only one record with cpu family is not evidence for an architecture."""
    (tree / "proc" / "cpuinfo").write_text(
        "processor: 0\ncpu family: 6\nmodel name: Synthetic CPU\nflags: lm vmx\n"
        "\n"
        "processor: 1\nmodel name: Synthetic CPU\nflags: lm vmx\n"
    )
    report = scan(context, tree)
    assert report["cpu"]["model_name"] == detected("Synthetic CPU", "proc:cpuinfo")
    assert report["cpu"]["architecture"] == unknown()
    assert report["cpu"]["cpu_64bit_capable"] == unknown()
    validate(report)


def test_cpu_architecture_mixed_records_remain_unknown(context, tree):
    """Mixed x86/ARM markers across separated records remain unknown, not 'other'."""
    (tree / "proc" / "cpuinfo").write_text(
        "processor: 0\ncpu family: 6\nmodel name: Synthetic CPU\nflags: lm vmx\n"
        "\n"
        "processor: 1\nCPU architecture: 8\nmodel name: Synthetic CPU\n"
    )
    report = scan(context, tree)
    assert report["cpu"]["model_name"] == detected("Synthetic CPU", "proc:cpuinfo")
    assert report["cpu"]["architecture"] == unknown()
    validate(report)
