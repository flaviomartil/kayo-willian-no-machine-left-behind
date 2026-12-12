"""Private report library. Never evaluate user-dirs.dirs as a shell script."""

import os
import re
import textwrap
from datetime import datetime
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


def library(create=False):
    home = Path.home()
    if not home.is_absolute():
        raise PermissionError
    base = documents(home)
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


def display_folder(folder):
    """Show a library path relative to home when possible, without the user name."""
    try:
        relative = folder.relative_to(Path.home())
    except ValueError:
        return clean(str(folder))
    path = "~" if str(relative) == "." else "~/" + relative.as_posix()
    return clean(path)


def readable_date(value):
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return " ".join(clean(str(value)).split())
    return parsed.strftime("%Y-%m-%d %H:%M UTC")


def _text(fact):
    return textwrap.shorten(
        " ".join(clean(str(fact.get("value") or "")).split()),
        width=64,
        placeholder="…",
    )


def entry_label(machine, msg):
    """Keep the user nickname separate from the detected manufacturer and model."""
    alias = " ".join(clean(machine.get("label", "")).split())
    identity = " ".join(
        filter(
            None,
            (
                _text(machine["machine"]["vendor"]),
                _text(machine["machine"]["model"]),
            ),
        )
    )
    if alias and identity:
        return f"{alias} - {identity}"
    return alias or identity or msg["unnamed"]


def store(data, stamp):
    folder = library(True)
    for i in range(1000):
        suffix = f"-{i}" if i else ""
        name = f"nmlb-report-{stamp}{suffix}.json"
        try:
            publish(folder / name, data)
            return name, display_folder(folder)
        except FileExistsError:
            continue
    raise FileExistsError


def saved(fd, name):
    if inspect(fd, name) is None:
        raise FileNotFoundError
    data, info = read_report(name, None, dir_fd=fd)
    return data, (info.st_dev, info.st_ino, info.st_ctime_ns)


def browse(msg, warn):
    while True:
        entries = []
        skipped = 0
        folder = None
        try:
            folder = library()
            print(msg["library_location"].format(folder=display_folder(folder)))
            with directory(folder) as fd:
                for name in sorted(os.listdir(fd), reverse=True):
                    if not name.endswith(".json") or name.startswith("."):
                        continue
                    try:
                        data, identity = saved(fd, name)
                        machine = loads(data)
                    except (OSError, ValueError, RecursionError, OverflowError):
                        skipped += 1
                        continue
                    entries.append((name, identity))
                    print(
                        f"{len(entries)}  {entry_label(machine, msg)} · "
                        f"{readable_date(machine['generated_at'])} · "
                        f"{msg['origin_' + machine['mode']]}"
                    )
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            warn("library_error")
        if not entries:
            print(msg["no_reports"])
            print(msg["no_reports_hint"])
        if skipped:
            print(msg["invalid_skipped"].format(count=skipped))
        while True:
            choice = input(msg["open_prompt"] + " ").strip().lower()
            if not choice or choice == "/q":
                return None
            if choice == "i":
                path = input(msg["path_prompt"] + " ").strip()
                if not path:
                    continue
                if path.casefold() == "/q":
                    return None
                if path == "-":
                    warn("invalid")
                    continue
                try:
                    data = read_report(path, None)[0]
                    loads(data)
                except (OSError, ValueError, RecursionError, OverflowError):
                    warn("invalid")
                    continue
                return data
            if (
                not choice.isascii()
                or not choice.isdecimal()
                or not 1 <= int(choice) <= len(entries)
            ):
                warn("bad_answer")
                continue
            name, identity = entries[int(choice) - 1]
            try:
                with directory(folder) as fd:
                    data, current = saved(fd, name)
                if current != identity:
                    raise ValueError
                loads(data)
            except (OSError, ValueError, RecursionError, OverflowError):
                warn("invalid")
                break
            return data
