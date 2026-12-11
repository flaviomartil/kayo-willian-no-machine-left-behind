import os
import platform
import struct
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .collectors import adapters, battery, linux, storage, system
from .model import FIELDS, collector_status, empty_section

VERSION = "0.1.0"
COLLECTORS = {
    "machine": system.machine,
    "cpu": linux.cpu,
    "memory": linux.memory,
    "storage": storage.storage,
    "firmware": system.firmware,
    "battery": battery.battery,
    "network": adapters.network,
    "graphics": adapters.graphics,
    "os": system.operating_system,
}


@dataclass(frozen=True)
class Context:
    system: str
    android: bool
    uid: int
    python: str
    kernel_release: str | None = None
    kernel_arch: str | None = None
    python_process_bits: int | None = None

    @property
    def mobile(self):
        return self.system == "android" or self.android

    @staticmethod
    def mobile_environment(root, env):
        if sys.platform == "android" or hasattr(sys, "getandroidapilevel"):
            return True
        android = any(
            env.get(k) for k in ("TERMUX_VERSION", "ANDROID_ROOT", "ANDROID_DATA")
        )
        android |= "termux" in env.get("PREFIX", "").lower()
        android |= any(
            (root / path).exists()
            for path in ("system/build.prop", "system/bin/app_process")
        )
        return android

    @classmethod
    def local(cls, root, env):
        android = cls.mobile_environment(root, env)
        kernel = os.uname() if hasattr(os, "uname") else None
        return cls(
            sys.platform,
            android,
            getattr(os, "geteuid", lambda: -1)(),
            platform.python_version(),
            kernel.release if kernel else None,
            kernel.machine if kernel else None,
            struct.calcsize("P") * 8,
        )


def collect(name, reader):
    reason = None
    try:
        facts = COLLECTORS[name](reader)
        if isinstance(facts, tuple):
            facts, reason = facts
    except Exception as error:
        reason = linux.failure(error)
        facts = empty_section(name, reason)
    return facts, collector_status(name, facts, reason)


def scan(
    context,
    root=Path("/"),
    now=None,
    clock=time.monotonic,
    reader_type=linux.Reader,
    executor=None,
):
    if context.system != "linux" or context.android:
        raise NotImplementedError
    reader = reader_type(root, clock() + 25, clock)
    reader.context = context
    reader.executor = executor
    timestamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    statuses = []
    report = {
        "schema_version": "0.1",
        "generated_at": timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "scan",
        "tool": {"name": "nmlb", "version": VERSION, "python_version": context.python},
        "privacy": {
            "profile": "default",
            "excluded": FIELDS["privacy"]["properties"]["excluded"]["const"].copy(),
        },
        "collection": {
            "privilege": "root" if context.uid == 0 else "user",
            "collectors": statuses,
        },
    }
    for name in COLLECTORS:
        report[name], status = collect(name, reader)
        statuses.append(status)
    return report
