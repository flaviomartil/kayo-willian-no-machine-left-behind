import os
import platform
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .collectors import linux
from .model import FIELDS, empty_section

VERSION = "0.1.0"
COLLECTORS = {"cpu": linux.cpu, "memory": linux.memory}
SECTIONS = (
    "machine",
    "cpu",
    "memory",
    "storage",
    "firmware",
    "battery",
    "network",
    "graphics",
    "os",
)


@dataclass(frozen=True)
class Context:
    system: str
    android: bool
    uid: int
    python: str

    @classmethod
    def local(cls, root, env):
        android = any(
            env.get(k) for k in ("TERMUX_VERSION", "ANDROID_ROOT", "ANDROID_DATA")
        )
        android |= "termux" in env.get("PREFIX", "").lower()
        android |= any(
            (root / path).exists()
            for path in ("system/build.prop", "system/bin/app_process")
        )
        return cls(
            sys.platform,
            android,
            getattr(os, "geteuid", lambda: -1)(),
            platform.python_version(),
        )


def collect(name, reader):
    try:
        facts = COLLECTORS[name](reader)
    except Exception as error:
        facts = empty_section(name, linux.failure(error))
    reasons = [f["reason"] for f in facts.values() if f["source"] == "unknown"]
    status = {"id": name, "status": "ok"}
    if reasons:
        status["status"] = "failed" if len(reasons) == len(facts) else "partial"
        status["reason"] = next(
            (r for r in reasons if r != "not_available"), reasons[0]
        )
    return facts, status


def scan(
    context, root=Path("/"), now=None, clock=time.monotonic, reader_type=linux.Reader
):
    if context.system != "linux" or context.android:
        raise NotImplementedError
    reader = reader_type(root, clock() + 25, clock)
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
    for name in SECTIONS:
        if name in COLLECTORS:
            report[name], status = collect(name, reader)
        else:
            report[name] = empty_section(name)
            status = {"id": name, "status": "skipped", "reason": "unsupported"}
        statuses.append(status)
    return report
