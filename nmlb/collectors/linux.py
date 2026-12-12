"""Read only fixed procfs and CPU topology attributes."""

import re

from ..model import detected, empty_section, unknown
from ..render import clean
from .reader import Reader as Reader


def failure(error):
    for kind, reason in [
        (TimeoutError, "timeout"),
        (PermissionError, "permission_denied"),
        (OSError, "not_available"),
        (ValueError, "parse_error"),
    ]:
        if isinstance(error, kind):
            return reason
    return "internal_error"


def memory(reader):
    result = empty_section("memory", "not_available")
    lines = reader.read("proc/meminfo").splitlines()
    for key, field in [("MemTotal", "usable_bytes"), ("SwapTotal", "swap_total_bytes")]:
        entries = [line for line in lines if line.startswith(key + ":")]
        if not entries:
            continue
        match = re.fullmatch(key + r":\s*([0-9]{1,20})\s+kB\s*", entries[0])
        if not match or len(entries) != 1:
            result[field] = unknown("parse_error")
        elif key == "MemTotal" and int(match[1]) == 0:
            result[field] = unknown("implausible_value")
        else:
            result[field] = detected(int(match[1]) * 1024, "proc:meminfo")
    return result


def physical(reader, ids):
    pairs = set()
    try:
        for index in ids:
            pair = []
            for key in ("physical_package_id", "core_id"):
                path = f"sys/devices/system/cpu/cpu{index}/topology/{key}"
                value = reader.read(path).strip()
                if not re.fullmatch("[0-9]{1,10}", value):
                    raise ValueError
                pair.append(int(value))
            pairs.add(tuple(pair))
    except (OSError, ValueError) as error:
        return unknown(failure(error))
    return detected(len(pairs), "sysfs:topology")


def cpu(reader):
    # Allow up to 4 MiB for repeated per-processor records and flag lists.
    data = reader.read("proc/cpuinfo", 4 * 1024 * 1024)
    records = []
    keys = {"processor", "model name", "cpu family", "flags", "CPU architecture", "isa"}
    for block in re.split(r"\n\s*\n", data):
        record = {}
        for line in block.splitlines():
            key, sep, value = line.partition(":")
            key = key.strip()
            if sep and key in keys:
                if key in record:
                    raise ValueError
                record[key] = value.strip()
        if record:
            records.append(record)
    if not records:
        raise ValueError
    result = empty_section("cpu", "not_available")

    def put(key, value):
        result[key] = detected(value, "proc:cpuinfo")

    ids = [r.get("processor", "") for r in records]
    if len(set(ids)) == len(ids) and all(
        re.fullmatch(r"0|[1-9][0-9]{0,8}", i) for i in ids
    ):
        put("logical_cores", len(ids))
        result["physical_cores"] = physical(reader, ids)
    else:
        result["logical_cores"] = unknown("parse_error")
    names = {clean(r.get("model name", "")) for r in records}
    if len(names) == 1:
        name = names.pop()
        if name and len(name) <= 256:
            put("model_name", name)
    else:
        result["model_name"] = unknown("parse_error")
    if all(re.fullmatch("[0-9]+", r.get("cpu family", "")) for r in records):
        put("architecture", "x86")
        flags = [set(r.get("flags", "").split()) for r in records]
        families = {int(r["cpu family"]) for r in records}
        if len(families) == 1:
            family = families.pop()
            # The schema requires a positive family; 0 means undefined there.
            if family >= 1:
                put("cpu_family", family)
            long_mode = all("lm" in f for f in flags)
            generation = (
                "x86-64"
                if long_mode
                else "i686"
                if family >= 6
                else {5: "i586", 4: "i486"}.get(family, "i386")
            )
            put("cpu_generation", generation)
            # cpu_i686_capable needs affirmative feature evidence: an x86-64 CPU
            # implies i686 capability, and an i686-class CPU needs the CMOV
            # flag. Family and generation are observations, not capability
            # proof; missing or incomplete flags stay inconclusive (omitted).
            cmov = all("cmov" in f for f in flags)
            have_flags = any(flags)
            if generation == "x86-64":
                put("cpu_i686_capable", True)
            elif generation == "i686" and cmov:
                put("cpu_i686_capable", True)
            elif have_flags:
                put("cpu_i686_capable", False)
        if all("lm" in f for f in flags):
            put("cpu_64bit_capable", True)
        if all(f & {"vmx", "svm"} for f in flags):
            put("virtualization_flag", True)
    elif all(r.get("CPU architecture", "").isdigit() for r in records):
        put("architecture", "arm")
    elif all(re.match(r"rv(32|64)", r.get("isa", "")) for r in records):
        put("architecture", "riscv")
        if all(r["isa"].startswith("rv64") for r in records):
            put("cpu_64bit_capable", True)
    return result
