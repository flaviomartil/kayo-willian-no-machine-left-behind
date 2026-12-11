import os
import stat
from concurrent.futures import ThreadPoolExecutor

import pytest

from nmlb.cli import main
from nmlb.io import publish
from nmlb.model import dumps, loads


def test_force(private, report):
    path = private / "report"
    data = dumps(report)
    publish(path, data, True)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    with pytest.raises(FileExistsError):
        publish(path, data)
    report["label"] = "replacement"
    publish(path, dumps(report), True)
    assert loads(path.read_bytes())["label"] == "replacement"


def test_concurrent(private, report):
    path = private / "report"

    def attempt(i):
        try:
            publish(path, dumps(dict(report, label=str(i))))
            return str(i)
        except FileExistsError:
            return None

    with ThreadPoolExecutor(max_workers=4) as pool:
        winners = list(filter(None, pool.map(attempt, range(8))))
    assert winners == [loads(path.read_bytes())["label"]]
    assert list(private.iterdir()) == [path]


@pytest.mark.parametrize(
    "kind", ["symlink", "hardlink", "fifo", "invalid", "directory", "parent"]
)
def test_reject(private, kind, report):
    data = dumps(report)
    original = private / "original"
    original.write_bytes(data)
    path = private / "out"
    if kind == "symlink":
        path.symlink_to(original)
    elif kind == "hardlink":
        os.link(original, path)
    elif kind == "fifo":
        os.mkfifo(path)
    elif kind == "invalid":
        path.write_bytes(b"{}")
    elif kind == "directory":
        path.mkdir()
    else:
        path.symlink_to(private, target_is_directory=True)
        path = path / "target"
    with pytest.raises((ValueError, OSError)):
        publish(path, data, True)
    assert original.read_bytes() == data
    assert not list(private.glob(".nmlb-*"))


@pytest.mark.parametrize(
    "operation,error,code",
    [("link", OSError, 5), ("fsync", KeyboardInterrupt, 130), ("fsync", OSError, 5)],
)
def test_cleanup(private, tree, context, monkeypatch, operation, error, code, capsys):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(os, operation, fail)
    assert (
        main(
            ["--lang", "en", "scan", "-o", str(private / "report")],
            context=context,
            root=tree,
        )
        == code
    )
    assert not list(private.iterdir())
    if code == 5:
        assert "-o -" in capsys.readouterr().err


def test_directory_swap(private, report, monkeypatch):
    folder = private / "out"
    folder.mkdir()

    def swap(fd):
        folder.rename(private / "moved")
        folder.mkdir()

    monkeypatch.setattr(os, "fsync", swap)
    with pytest.raises(PermissionError):
        publish(folder / "report", dumps(report))
    assert not list(folder.iterdir())
    assert not list((private / "moved").iterdir())


def test_force_swap(private, report, monkeypatch):
    path = private / "report"
    publish(path, dumps(report))

    def swap(fd):
        path.rename(private / "original")
        path.write_bytes(b"unrelated")

    monkeypatch.setattr(os, "fsync", swap)
    with pytest.raises(PermissionError):
        publish(path, dumps(report), True)
    assert path.read_bytes() == b"unrelated"
    assert not list(private.glob(".nmlb-*"))
