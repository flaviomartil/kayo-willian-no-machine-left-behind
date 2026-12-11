"""Private report library. Never evaluate user-dirs.dirs as a shell script."""

import os
import re
from pathlib import Path

from .io import directory, inspect, publish, read_report
from .model import loads
from .render import clean


def documents(home):
    config = Path(os.getenv("XDG_CONFIG_HOME") or home / ".config")
    if not config.is_absolute():
        config = home / ".config"
    try:
        with directory(config) as fd:
            name = "user-dirs.dirs"
            if inspect(fd, name) is None:
                raise FileNotFoundError
            with os.fdopen(
                os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd),
                "rb",
            ) as f:
                raw = f.read(65537)
            if len(raw) > 65536:
                return home
        for line in raw.decode().splitlines():
            match = re.fullmatch(
                r'\s*XDG_DOCUMENTS_DIR\s*=\s*"([^"]+)"\s*(?:#.*)?', line
            )
            if match:
                path = match[1]
                if path.startswith("$HOME/"):
                    path = str(home) + path[5:]
                if path.startswith("/") and not any(c in path for c in "$`\\\x00"):
                    return Path(path)
    except FileNotFoundError:
        for folder in ("Documents", "Documentos"):
            if (home / folder).is_dir():
                return home / folder
    except (ValueError, OSError):
        pass
    return home


def library(mobile, create=False):
    home = Path.home()
    if not home.is_absolute():
        raise PermissionError
    base = home if mobile else documents(home)
    if base != home:
        try:
            with directory(base) as fd:
                if not os.access(".", os.W_OK | os.X_OK, dir_fd=fd):
                    raise PermissionError
        except (OSError, ValueError):
            base = home
    folder = base / "NMLB" / "reports"
    if create:
        for parent, child in ((base, "NMLB"), (folder.parent, "reports")):
            with directory(parent) as fd:
                try:
                    os.mkdir(child, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
    return folder


def store(data, stamp, mobile):
    folder = library(mobile, True)
    for i in range(1000):
        suffix = f"-{i}" if i else ""
        name = f"nmlb-report-{stamp}{suffix}.json"
        try:
            publish(folder / name, data)
            return name, folder.parent.parent != Path.home()
        except FileExistsError:
            continue
    raise FileExistsError


def saved(fd, name):
    if inspect(fd, name) is None:
        raise FileNotFoundError
    data, info = read_report(name, None, dir_fd=fd)
    return data, (info.st_dev, info.st_ino, info.st_ctime_ns)


def browse(mobile, msg, warn):
    entries = []
    try:
        folder = library(mobile)
        with directory(folder) as fd:
            for name in sorted(os.listdir(fd), reverse=True):
                if not name.endswith(".json") or name.startswith("."):
                    continue
                try:
                    data, identity = saved(fd, name)
                    machine = loads(data)
                except (OSError, ValueError, RecursionError, OverflowError):
                    continue
                entries.append((name, identity))
                label = (
                    " ".join(clean(machine.get("label", "")).split()) or msg["unnamed"]
                )
                print(
                    f"{len(entries)}  {label} · {machine['generated_at']} · {msg['origin_' + machine['mode']]}"
                )
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        warn("library_error")
    if not entries:
        print(msg["no_reports"])
    while True:
        choice = input(msg["open_prompt"] + " ").strip().lower()
        if not choice:
            return None
        try:
            if choice == "i":
                path = input(msg["path_prompt"] + " ").strip()
                if not path:
                    return None
                if path == "-":
                    raise ValueError
                return read_report(path, None)[0]
            if (
                not choice.isascii()
                or not choice.isdecimal()
                or not 1 <= int(choice) <= len(entries)
            ):
                warn("bad_answer")
                continue
            name, identity = entries[int(choice) - 1]
            with directory(folder) as fd:
                data, current = saved(fd, name)
            if current != identity:
                raise ValueError
            return data
        except (ValueError, OSError):
            warn("invalid")
            return None
