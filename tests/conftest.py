import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from nmlb.scan import Context, scan


@pytest.fixture
def context():
    return Context("linux", False, 1000, "3.11.0")


@pytest.fixture
def tree(tmp_path):
    proc = tmp_path / "proc"
    proc.mkdir()
    (proc / "cpuinfo").write_text(
        "\n".join(
            f"processor: {i}\ncpu family: 6\nmodel name: Synthetic CPU\nflags: lm vmx\nSerial: PRIVATE-CANARY\n"
            for i in range(2)
        )
    )
    (proc / "meminfo").write_text("MemTotal: 2048 kB\nSwapTotal: 0 kB\n")
    for i in range(2):
        topology = tmp_path / f"sys/devices/system/cpu/cpu{i}/topology"
        topology.mkdir(parents=True)
        (topology / "physical_package_id").write_text("0")
        (topology / "core_id").write_text("1")
    return tmp_path


@pytest.fixture
def report(context, tree):
    return scan(context, tree, datetime(2026, 1, 1, tzinfo=timezone.utc))


@pytest.fixture
def private():
    # /tmp is deliberately rejected by the writer.
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as path:
        yield Path(path)
