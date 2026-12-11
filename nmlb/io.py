"""Atomic publication inside a trusted Linux directory."""

import hashlib
import os
import secrets
import stat
import sys
from contextlib import contextmanager
from pathlib import Path

from .model import LIMIT, loads


@contextmanager
def directory(parent):
    uid = os.geteuid()
    parts = parent.absolute().parts
    if (
        parts[0] != "/"
        or ".." in parts
        or parts[1:2] in (("proc",), ("sys",), ("dev",), ("run",))
    ):
        raise PermissionError
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    # Android may deny directory reads above the app sandbox. Anchor only
    # at the standard private Termux app directory, never at arbitrary HOME.
    anchor = Path("/data/data/com.termux")
    app_home = (
        sys.platform == "android"
        or hasattr(sys, "getandroidapilevel")
        or (
            os.environ.get("PREFIX") == str(anchor / "files/usr")
            and Path("/system/bin/app_process").exists()
        )
    ) and parent.absolute().is_relative_to(anchor / "files/home")
    if app_home:
        components = parts[len(anchor.parts) :]
        fd = os.open(anchor, flags)
    else:
        components = parts[1:]
        fd = os.open("/", flags)
    try:
        if app_home and (os.fstat(fd).st_uid != uid or os.fstat(fd).st_mode & 0o022):
            raise PermissionError
        for part in components:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            if info.st_uid not in (0, uid) or info.st_mode & 0o022:
                raise PermissionError
        info = os.fstat(fd)
        if info.st_uid != uid or (uid == 0 and info.st_mode & 0o077):
            raise PermissionError
        yield fd
    finally:
        os.close(fd)


def inspect(fd, name):
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return None
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_nlink != 1
        or info.st_mode & 0o022
    ):
        raise PermissionError
    return info


# Keep the existing edit check without printing a digest in the compact report.
SUMMARY_DIGEST = "user.nmlb.summary.sha256"


def previous(fd, name, validate, source, text_report):
    info = inspect(fd, name)
    if info is None:
        return None
    if source is not None and os.path.samestat(info, source):
        raise PermissionError
    handle = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd)
    with os.fdopen(handle, "rb") as stream:
        if not os.path.samestat(info, os.fstat(handle)):
            raise PermissionError
        data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError
        if text_report and data.startswith("NMLB · ".encode()):
            if (
                not hasattr(os, "getxattr")
                or os.getxattr(handle, SUMMARY_DIGEST) != hashlib.sha256(data).digest()
            ):
                raise ValueError("Edited assessment")
        else:
            validate(data)
    return info


def publish(
    path,
    data,
    force=False,
    *,
    validate=loads,
    source=None,
    text_report=False,
    compact=False,
):
    target = Path(path)
    if not target.name or target.name == ".." or str(path).endswith(("/", "/.")):
        raise PermissionError
    with directory(target.parent) as fd:
        name = target.name
        old = previous(fd, name, validate, source, text_report) if force else None
        temp = ".nmlb-" + secrets.token_hex(16)
        handle = os.open(
            temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            with os.fdopen(handle, "wb") as stream:
                stream.write(data)
                stream.flush()
                if compact:
                    try:
                        os.setxattr(
                            handle, SUMMARY_DIGEST, hashlib.sha256(data).digest()
                        )
                    except (OSError, AttributeError):
                        # Saving still works. Future replacement fails closed without the attribute.
                        pass
                os.fsync(stream.fileno())
            with directory(target.parent) as check:
                if not os.path.samestat(os.fstat(fd), os.fstat(check)):
                    raise PermissionError
            if old is None:
                os.link(temp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
            else:
                current = inspect(fd, name)
                if (
                    current is None
                    or not os.path.samestat(old, current)
                    or old.st_ctime_ns != current.st_ctime_ns
                ):
                    raise PermissionError
                os.replace(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
                return
        finally:
            try:
                os.unlink(temp, dir_fd=fd)
            except FileNotFoundError:
                pass


def read_report(path, stdin, *, dir_fd=None):
    if path == "-":
        try:
            info = os.fstat(stdin.fileno())
        except (OSError, AttributeError):
            info = None
        return stdin.read(LIMIT + 1), info
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
    info = os.stat(path, dir_fd=dir_fd, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
        raise ValueError
    with os.fdopen(os.open(path, flags, dir_fd=dir_fd), "rb") as stream:
        current = os.fstat(stream.fileno())
        if not stat.S_ISREG(current.st_mode) or not os.path.samestat(info, current):
            raise ValueError
        return stream.read(LIMIT + 1), current
