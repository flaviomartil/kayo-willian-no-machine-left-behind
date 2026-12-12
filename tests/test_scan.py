import socket
import subprocess

import pytest

from nmlb.collectors.linux import Reader
from nmlb.model import detected, unknown
from nmlb.scan import Context, scan


def test_synthetic(report):
    assert report["cpu"] == {
        "architecture": detected("x86", "proc:cpuinfo"),
        "model_name": detected("Synthetic CPU", "proc:cpuinfo"),
        "cpu_64bit_capable": detected(True, "proc:cpuinfo"),
        "virtualization_flag": detected(True, "proc:cpuinfo"),
        "cpu_family": detected(6, "proc:cpuinfo"),
        "cpu_generation": detected("x86-64", "proc:cpuinfo"),
        "cpu_i686_capable": detected(True, "proc:cpuinfo"),
        "logical_cores": detected(2, "proc:cpuinfo"),
        "physical_cores": detected(1, "sysfs:topology"),
    }
    assert report["memory"] == {
        "installed_bytes": unknown(),
        "usable_bytes": detected(2097152, "proc:meminfo"),
        "swap_total_bytes": detected(0, "proc:meminfo"),
    }
    assert report["storage"] == {"enumeration": "unknown", "devices": []}
    assert report["collection"]["collectors"][0]["status"] == "failed"


def test_read_only_offline(context, tree, monkeypatch):
    def snapshot():
        return {p: p.read_bytes() for p in tree.rglob("*") if p.is_file()}

    before = snapshot()

    def blocked(*args, **kwargs):
        pytest.fail("Unexpected network or subprocess")

    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr(subprocess, "Popen", blocked)
    scan(context, tree)
    assert snapshot() == before


@pytest.mark.parametrize(
    "error,reason",
    [
        (PermissionError, "permission_denied"),
        (ValueError, "parse_error"),
        (TimeoutError, "timeout"),
        (FileNotFoundError, "not_available"),
        (RuntimeError, "internal_error"),
    ],
)
def test_failure(context, tree, error, reason):
    class Fault(Reader):
        def read(self, path, *args):
            if path == "proc/cpuinfo":
                raise error
            return super().read(path, *args)

    report = scan(context, tree, reader_type=Fault)
    assert report["cpu"]["model_name"] == unknown(reason)
    assert report["memory"]["usable_bytes"]["value"] == 2097152


def test_deadline(context, tree):
    ticks = iter([0, 26, 27])
    report = scan(context, tree, clock=lambda: next(ticks, 28))
    assert report["memory"]["usable_bytes"] == unknown("timeout")
    assert report["cpu"]["architecture"] == unknown("timeout")


def test_partial_topology(context, tree):
    (tree / "sys/devices/system/cpu/cpu1/topology/core_id").write_text("-1")
    report = scan(context, tree)
    assert report["cpu"]["physical_cores"] == unknown("parse_error")
    assert report["cpu"]["logical_cores"]["value"] == 2


def test_malformed(tree, context):
    (tree / "proc/meminfo").write_text("MemTotal: -2 kB\nSwapTotal: 7 MB\n")
    (tree / "proc/cpuinfo").write_text("bad")
    report = scan(context, tree)
    assert report["cpu"]["model_name"] == unknown("parse_error")
    assert report["memory"]["usable_bytes"] == unknown("parse_error")
    assert report["memory"]["swap_total_bytes"] == unknown("parse_error")


def test_arm_and_root(tree):
    (tree / "proc/cpuinfo").write_text("processor: 0\nCPU architecture: 8\n")
    report = scan(Context("linux", False, 0, "3.11.0"), tree)
    assert report["cpu"]["architecture"]["value"] == "arm"
    assert report["cpu"]["cpu_64bit_capable"] == unknown()
    assert report["collection"]["privilege"] == "root"


@pytest.mark.parametrize(
    "family,generation,i686",
    [
        (4, "i486", False),
        (5, "i586", False),
        (6, "i686", True),
        (15, "i686", True),
    ],
)
def test_cpu_generation(tree, context, family, generation, i686):
    (tree / "proc/cpuinfo").write_text(
        "\n".join(
            f"processor: {i}\ncpu family: {family}\nmodel name: Synthetic CPU\nflags: cx8 cmov\n"
            for i in range(2)
        )
    )
    report = scan(context, tree)
    assert report["cpu"]["cpu_family"] == detected(family, "proc:cpuinfo")
    assert report["cpu"]["cpu_generation"] == detected(generation, "proc:cpuinfo")
    assert report["cpu"]["cpu_i686_capable"] == detected(i686, "proc:cpuinfo")


def test_cpu_family_zero(tree, context):
    (tree / "proc/cpuinfo").write_text(
        "processor: 0\ncpu family: 0\nmodel name: Synthetic CPU\nflags: cx8 cmov\n"
    )
    report = scan(context, tree)
    # Family 0 is outside the schema's positive range; omit it, keep i386.
    assert report["cpu"].get("cpu_family", {}).get("value") is None
    assert report["cpu"]["cpu_generation"] == detected("i386", "proc:cpuinfo")
    assert report["cpu"]["cpu_i686_capable"] == detected(False, "proc:cpuinfo")


def test_cpu_missing_flags(tree, context):
    (tree / "proc/cpuinfo").write_text(
        "processor: 0\ncpu family: 6\nmodel name: Synthetic CPU\n"
    )
    report = scan(context, tree)
    # Family is observed, but without flags there is no capability evidence.
    assert report["cpu"]["cpu_family"] == detected(6, "proc:cpuinfo")
    assert report["cpu"]["cpu_generation"] == detected("i686", "proc:cpuinfo")
    assert "cpu_i686_capable" not in report["cpu"]


def test_cpu_cmov_absent(tree, context):
    (tree / "proc/cpuinfo").write_text(
        "processor: 0\ncpu family: 6\nmodel name: Synthetic CPU\nflags: cx8 fpu\n"
    )
    report = scan(context, tree)
    # i686-class family but CMOV missing: confirmed not i686 capable.
    assert report["cpu"]["cpu_family"] == detected(6, "proc:cpuinfo")
    assert report["cpu"]["cpu_generation"] == detected("i686", "proc:cpuinfo")
    assert report["cpu"]["cpu_i686_capable"] == detected(False, "proc:cpuinfo")


def test_linked_input(tree, context):
    (tree / "proc/cpuinfo").rename(tree / "outside")
    (tree / "proc/cpuinfo").symlink_to(tree / "outside")
    assert scan(context, tree)["cpu"]["model_name"]["source"] == "unknown"


def test_size(tree, context):
    (tree / "proc/meminfo").write_text("MemTotal: 10 kB\n" + " " * 65536)
    assert scan(context, tree)["memory"]["usable_bytes"] == unknown("parse_error")
