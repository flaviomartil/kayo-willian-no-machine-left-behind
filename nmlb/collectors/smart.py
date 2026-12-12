"""Read-only ATA SMART infrastructure.

Physical acceptance AC-29 is still pending: the intended query has not
been validated on an eligible physical SATA SSD, so active SMART stays
disabled. ACTIVE_SMART=False is the shipped default. The flag is an
internal safety gate, not a user authorization mechanism; there is no
user-facing opt-in, and flipping it in code would not by itself
constitute explicit user authorization.
"""

import json
import os
import re
import selectors
import signal
import stat
import subprocess
from pathlib import Path

from ..model import _check_depth, _unique, detected, unknown
from .linux import failure

ACTIVE_SMART = False
TOOL = "/usr/sbin/smartctl"
OPTIONS = ["-j", "-d", "ata", "-n", "standby,3", "-H", "-A"]
LIMIT = 1024 * 1024
FIELDS = ("smart_overall", "reallocated_sectors", "pending_sectors")


def unavailable(reason):
    return {key: unknown(reason) for key in FIELDS}


def _capture(reader, argv):
    if not ACTIVE_SMART or (
        argv != [TOOL, "--help"]
        and (
            argv[:-1] != [TOOL, *OPTIONS] or not re.fullmatch("/dev/sd[a-z]+", argv[-1])
        )
    ):
        raise PermissionError
    deadline = min(reader.deadline, reader.clock() + 10)

    def remaining():
        seconds = deadline - reader.clock()
        if seconds <= 0:
            raise TimeoutError
        return seconds

    remaining()
    output = bytearray()
    budget = LIMIT
    with (
        selectors.DefaultSelector() as poll,
        subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            start_new_session=True,
            cwd="/",
            env={"LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"},
        ) as process,
    ):
        try:
            poll.register(process.stdout, selectors.EVENT_READ)
            poll.register(process.stderr, selectors.EVENT_READ)
            while poll.get_map():
                events = poll.select(remaining())
                if not events:
                    raise TimeoutError
                for key, _ in events:
                    chunk = os.read(key.fd, min(budget + 1, 65536))
                    if not chunk:
                        poll.unregister(key.fd)
                        continue
                    budget -= len(chunk)
                    if budget < 0:
                        raise ValueError
                    if key.fileobj is process.stdout:
                        output.extend(chunk)
            code = process.wait(timeout=remaining())
            remaining()
            return code, bytes(output)
        except BaseException as error:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if isinstance(error, subprocess.TimeoutExpired):
                raise TimeoutError from None
            raise


def execute(reader, name, device_id):
    if not ACTIVE_SMART or reader.root != Path("/") or os.geteuid() != 0:
        raise PermissionError
    if not re.fullmatch("sd[a-z]+", name):
        raise ValueError
    path = "/dev/" + name
    info = os.stat(path, follow_symlinks=False)
    if (
        not stat.S_ISBLK(info.st_mode)
        or device_id != f"{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}"
    ):
        raise PermissionError
    code, help_text = _capture(reader, [TOOL, "--help"])
    if code or not all(
        token in help_text
        for token in (
            b"--json",
            b"--device",
            b"--nocheck",
            b"STATUS",
            b"--health",
            b"--attributes",
        )
    ):
        raise NotImplementedError
    return _capture(reader, [TOOL, *OPTIONS, path])


def _reject_constant(value):
    raise ValueError("Invalid JSON number")


def parse(code, data, protocol="ATA"):
    if not 0 <= code <= 255 or code & 7:
        return unavailable("not_available")
    try:
        if len(data) > LIMIT:
            raise ValueError
        _check_depth(data)
        doc = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_reject_constant,
        )
        if protocol not in ("ATA", "NVMe") or doc["device"]["protocol"] != protocol:
            return unavailable("unsupported")
        status = doc.get("smartctl", {}).get("exit_status", code)
        if type(status) is not int or status != code:
            raise ValueError
        passed = doc["smart_status"]["passed"]
        if type(passed) is not bool:
            raise ValueError
    except (KeyError, AttributeError, TypeError, ValueError, RecursionError):
        return unavailable("parse_error")
    result = unavailable("not_available" if protocol == "ATA" else "not_applicable")
    failed = not passed or (protocol == "ATA" and code & 8)
    result["smart_overall"] = detected("failed" if failed else "passed", "smartctl")
    table = doc.get("ata_smart_attributes")
    if (
        protocol == "ATA"
        and isinstance(table, dict)
        and isinstance(table.get("table"), list)
    ):
        for index, label, field in (
            (5, "Reallocated_Sector_Ct", "reallocated_sectors"),
            (197, "Current_Pending_Sector", "pending_sectors"),
        ):
            rows = [
                row
                for row in table["table"]
                if isinstance(row, dict) and row.get("id") == index
            ]
            if len(rows) != 1 or rows[0].get("name") != label:
                continue
            raw = rows[0].get("raw")
            if (
                isinstance(raw, dict)
                and type(raw.get("value")) is int
                and 0 <= raw["value"] < 2**64
            ):
                result[field] = detected(raw["value"], "smartctl")
    return result


def query(reader, name, eligible):
    if not eligible:
        return unavailable("unsupported")
    if reader.context.uid != 0:
        return unavailable("permission_denied")
    if not ACTIVE_SMART:
        return unavailable("unsupported")
    if not re.fullmatch("sd[a-z]+", name):
        return unavailable("unsupported")
    try:
        device_id = reader.read(f"sys/block/{name}/dev").strip()
    except (ValueError, OSError) as error:
        return unavailable(failure(error))
    try:
        return parse(*(reader.executor or execute)(reader, name, device_id))
    except FileNotFoundError:
        return unavailable("tool_missing")
    except NotImplementedError:
        return unavailable("unsupported")
    except (OSError, ValueError) as error:
        return unavailable(failure(error))
