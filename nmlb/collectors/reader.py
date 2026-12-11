"""Read bounded Linux attributes relative to pinned directory descriptors."""

import os
import stat
import time
from collections import deque
from collections.abc import Callable
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Reader:
    root: Path
    deadline: float
    clock: Callable = time.monotonic
    context: object = None
    executor: Callable | None = None

    def check(self):
        if self.clock() >= self.deadline:
            raise TimeoutError

    @contextmanager
    def directory(self, path):
        self.check()
        parts = Path(path).parts
        if not parts or parts[0] not in ("sys", "proc", "etc", "usr") or ".." in parts:
            raise PermissionError
        flags = os.O_PATH | os.O_NOFOLLOW
        with ExitStack() as stack:
            root = os.open(self.root, flags | os.O_DIRECTORY)
            stack.callback(os.close, root)
            descriptors = [root]
            names = []
            pending = deque(parts)
            links = 0
            while pending:
                self.check()
                part = pending.popleft()
                if part == "..":
                    if len(names) <= 1:
                        raise PermissionError
                    names.pop()
                    descriptors.pop()
                    continue
                if names == ["sys"] and part not in {
                    "class",
                    "devices",
                    "block",
                    "firmware",
                    "bus",
                }:
                    raise PermissionError
                if len(names) >= 64:
                    raise PermissionError
                fd = os.open(part, flags, dir_fd=descriptors[-1])
                stack.callback(os.close, fd)
                mode = os.fstat(fd).st_mode
                if stat.S_ISLNK(mode):
                    links += 1
                    if not names or names[0] != "sys" or links > 32:
                        raise PermissionError
                    # Linux empty-path readlink reads the pinned symlink itself.
                    target = Path(os.readlink("", dir_fd=fd))
                    if target.is_absolute():
                        try:
                            target = target.relative_to(self.root / "sys")
                        except ValueError:
                            raise PermissionError from None
                        names = names[:1]
                        descriptors = descriptors[:2]
                    pending.extendleft(reversed(target.parts))
                elif stat.S_ISDIR(mode):
                    names.append(part)
                    descriptors.append(fd)
                else:
                    raise NotADirectoryError
            yield descriptors[-1], Path(*names)

    def resolve(self, path):
        with self.directory(path) as (_, resolved):
            return resolved

    def entries(self, path):
        with self.directory(path) as (fd, _):
            handle = os.open(".", os.O_RDONLY | os.O_DIRECTORY, dir_fd=fd)
            try:
                with os.scandir(handle) as entries:
                    names = []
                    for entry in entries:
                        self.check()
                        if len(names) >= 8192:
                            raise ValueError
                        names.append(entry.name)
                    return sorted(names)
            finally:
                os.close(handle)

    def read(self, path, limit=65536):
        file = Path(path)
        if file.name in ("", ".."):
            raise PermissionError
        with self.directory(file.parent) as (parent, _):
            fd = os.open(
                file.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent
            )
            with os.fdopen(fd, "rb") as stream:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    raise PermissionError
                data = stream.read(limit + 1)
        self.check()
        if len(data) > limit:
            raise ValueError
        return data.decode("utf-8")
