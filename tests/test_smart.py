"""All smartctl responses are synthetic. No disk access or real smartctl calls."""

import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from nmlb.collectors import smart
from nmlb.collectors.reader import Reader
from nmlb.model import unknown
from nmlb.scan import Context


def response(passed=True, protocol="ATA"):
    return json.dumps(
        {
            "serial_number": "PRIVATE-CANARY",
            "device": {"protocol": protocol},
            "smart_status": {"passed": passed},
            "ata_smart_attributes": {
                "table": [
                    {"id": 5, "name": "Reallocated_Sector_Ct", "raw": {"value": 3}},
                    {"id": 197, "name": "Current_Pending_Sector", "raw": {"value": 0}},
                    {"id": 9, "name": "Power_On_Hours", "raw": {"value": 500}},
                ]
            },
        }
    ).encode()


@pytest.mark.parametrize(
    "code,passed,result",
    [
        (0, True, "passed"),
        (0, False, "failed"),
        (8, True, "failed"),
        (24, False, "failed"),
        (16, True, "passed"),
        (32, True, "passed"),
        (64, True, "passed"),
        (128, True, "passed"),
        (1, True, None),
        (2, True, None),
        (3, True, None),
        (4, True, None),
        (12, False, None),
        (-9, False, None),
    ],
)
def test_status(code, passed, result):
    values = smart.parse(code, response(passed))
    assert values["smart_overall"]["value"] == result
    assert "PRIVATE-CANARY" not in str(values)
    if result:
        assert values["reallocated_sectors"]["value"] == 3
        assert values["pending_sectors"]["value"] == 0
    else:
        assert all(f["value"] is None for f in values.values())


def test_nvme_fixture_only():
    data = response(protocol="NVMe")
    assert smart.parse(0, data)["smart_overall"] == unknown("unsupported")
    parsed = smart.parse(0, data, "NVMe")
    assert parsed["smart_overall"]["value"] == "passed"
    assert parsed["reallocated_sectors"] == unknown("not_applicable")


def test_attribute_semantics():
    doc = json.loads(response())
    rows = doc["ata_smart_attributes"]["table"]
    rows[0]["name"] = "Vendor_specific"
    rows[1]["raw"]["value"] = True
    result = smart.parse(8, json.dumps(doc).encode())
    assert result["smart_overall"]["value"] == "failed"
    assert result["pending_sectors"] == result["reallocated_sectors"] == unknown()


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"{}",
        b"invalid",
        response(1),
        response().replace(b"true", b"NaN"),
        b"[" * 1000 + b"]" * 1000,
    ],
)
def test_invalid_json(data):
    assert smart.parse(0, data)["smart_overall"] == unknown("parse_error")


@pytest.fixture
def reader(tmp_path):
    dev = tmp_path / "sys/block/sda"
    dev.mkdir(parents=True)
    (dev / "dev").write_text("8:0")
    return Reader(
        tmp_path, time.monotonic() + 25, context=Context("linux", False, 0, "3.11")
    )


def test_distribution_disabled(reader):
    reader.executor = lambda *a: pytest.fail("Active query")
    assert smart.ACTIVE_SMART is False
    # ACTIVE_SMART is an internal gate, not user authorization.
    assert "require explicit authorization via ACTIVE_SMART" not in (
        smart.__doc__ or ""
    )
    assert smart.query(reader, "sda", True)["smart_overall"] == unknown("unsupported")
    # Eligibility and device-name gates also hold in the shipped (disabled)
    # configuration, without ever invoking the executor.
    assert smart.query(reader, "sda", False)["smart_overall"] == unknown("unsupported")
    assert smart.query(reader, "nvme0n1", True)["smart_overall"] == unknown(
        "unsupported"
    )


def test_disabled_non_root_and_execute(reader, context, monkeypatch):
    reader.root = Path("/")
    reader.executor = lambda *a: pytest.fail("Active query while disabled")
    monkeypatch.setattr(
        smart, "_capture", lambda *a: pytest.fail("capture while disabled")
    )
    # Permission gate: a non-root context is denied before any query.
    reader.context = context
    assert smart.query(reader, "sda", True)["smart_overall"] == unknown(
        "permission_denied"
    )
    with pytest.raises(PermissionError):
        smart.execute(reader, "sda", "8:0")


def test_scope(reader, monkeypatch, context):
    monkeypatch.setattr(smart, "ACTIVE_SMART", True)
    reader.executor = lambda *a: pytest.fail("Unexpected query")
    for name in ["sda1", "../sda", "sda;echo", "nvme0n1", "/dev/sda"]:
        assert smart.query(reader, name, True)["smart_overall"] == unknown(
            "unsupported"
        )
    assert smart.query(reader, "sda", False)["smart_overall"] == unknown("unsupported")
    reader.context = context
    assert smart.query(reader, "sda", True)["smart_overall"] == unknown(
        "permission_denied"
    )


@pytest.mark.parametrize(
    "error,reason",
    [
        (FileNotFoundError, "tool_missing"),
        (PermissionError, "permission_denied"),
        (TimeoutError, "timeout"),
        (NotImplementedError, "unsupported"),
    ],
)
def test_error(reader, monkeypatch, error, reason):
    def fail(r, name, identity):
        assert (name, identity) == ("sda", "8:0")
        raise error

    monkeypatch.setattr(smart, "ACTIVE_SMART", True)
    reader.executor = fail
    assert smart.query(reader, "sda", True)["smart_overall"] == unknown(reason)


def test_fixed_command(reader, monkeypatch):
    commands = []

    def capture(r, argv):
        commands.append(argv)
        if "--help" in argv:
            return 0, b"--json --device --nocheck STATUS --health --attributes"
        return 0, response()

    reader.root = Path("/")
    monkeypatch.setattr(smart, "ACTIVE_SMART", True)
    monkeypatch.setattr(smart, "_capture", capture)
    info = SimpleNamespace(st_mode=stat.S_IFREG, st_rdev=os.makedev(8, 0))
    with monkeypatch.context() as m:
        m.setattr(
            smart,
            "os",
            SimpleNamespace(
                geteuid=lambda: 0,
                stat=lambda *a, **k: info,
                major=os.major,
                minor=os.minor,
            ),
        )
        with pytest.raises(PermissionError):
            smart.execute(reader, "sda", "8:0")
        info.st_mode = stat.S_IFBLK
        with pytest.raises(PermissionError):
            smart.execute(reader, "sda", "8:1")
        smart.execute(reader, "sda", "8:0")
    assert commands == [
        ["/usr/sbin/smartctl", "--help"],
        [
            "/usr/sbin/smartctl",
            "-j",
            "-d",
            "ata",
            "-n",
            "standby,3",
            "-H",
            "-A",
            "/dev/sda",
        ],
    ]


def substitute(monkeypatch, script):
    # Exercise real pipes, process cleanup and timers with a harmless Python child.
    original = subprocess.Popen
    children = []

    def launch(argv, **options):
        assert argv == [smart.TOOL, "--help"]
        assert options["stdin"] == subprocess.DEVNULL
        assert options["shell"] is False
        assert options["env"] == {
            "LC_ALL": "C",
            "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        }
        child = original([sys.executable, "-I", "-S", "-c", script], **options)
        children.append(child)
        return child

    monkeypatch.setattr(smart, "ACTIVE_SMART", True)
    monkeypatch.setattr(subprocess, "Popen", launch)
    return children


def test_output_budget(reader, monkeypatch):
    children = substitute(
        monkeypatch,
        "import os,time; os.write(1,b'x'*524288);os.write(2,b'y'*524289);time.sleep(30)",
    )
    with pytest.raises(ValueError):
        smart._capture(reader, [smart.TOOL, "--help"])
    assert children[0].poll() is not None


def test_shared_budget(reader, monkeypatch):
    children = substitute(monkeypatch, "import time; time.sleep(30)")
    start = time.monotonic()
    reader.deadline = start + 0.3
    with pytest.raises(TimeoutError):
        smart._capture(reader, [smart.TOOL, "--help"])
    assert time.monotonic() - start < 3
    assert children[0].poll() is not None


def test_call_budget(reader, monkeypatch):
    children = substitute(monkeypatch, "import time; time.sleep(30)")
    ticks = iter([0, 0, 10.1])
    reader.clock = lambda: next(ticks, 11)
    reader.deadline = 25
    with pytest.raises(TimeoutError):
        smart._capture(reader, [smart.TOOL, "--help"])
    assert children[0].poll() is not None


def test_allowlist_and_stderr(reader, monkeypatch):
    substitute(
        monkeypatch, "import sys; print('ok');print('PRIVATE-CANARY',file=sys.stderr)"
    )
    with pytest.raises(PermissionError):
        smart._capture(reader, ["ls"])
    assert smart._capture(reader, [smart.TOOL, "--help"]) == (0, b"ok\n")
