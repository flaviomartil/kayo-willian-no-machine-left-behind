"""Offline assessment. All machine facts, rules, timestamps and metadata are inputs."""

import re
from datetime import date, timezone

from .findings import basis, evidence, findings


def clock_status(today, updated, entry):
    verified = date.fromisoformat(entry["verified_at"])
    if today < updated or today < verified:
        return "untrusted"
    end = entry.get("support_end")
    if (today - verified).days > 180 or (end and today >= date.fromisoformat(end)):
        return "stale"
    return "trusted_for_rules"


def byte_count(amount):
    number, unit = amount.split()
    return int(number) * {"MB": 2**20, "GB": 2**30}[unit]


def value(fact):
    # Estimates cannot establish mandatory capacity.
    return fact["value"] if fact["source"] in ("detected", "manual") else None


def ram_result(memory, minimum, recommended):
    usable = value(memory["usable_bytes"])
    installed = value(memory["installed_bytes"])
    if usable is None and installed is None:
        return "unknown", ["memory.usable_bytes", "memory.installed_bytes"]
    if usable is not None:
        if installed is not None and usable > installed:
            return "inconsistent", ["memory.consistency"]
        if usable < minimum and (installed is None or installed >= minimum):
            return "uncertain", [
                "memory.installed_bytes" if installed is None else "memory.usable_bytes"
            ]
    amount = installed if usable is None else usable
    if amount < minimum:
        return "below", []
    return ("low" if amount < recommended else "enough"), []


def physical(disk):
    bus = disk["interface"]
    if re.search(
        r"virtual|virtio|vmware|qemu|vbox|xen|hyper-v",
        disk["model"]["value"] or "",
        re.I,
    ):
        return False
    if value(bus) not in ("mmc", "sd", "nvme", "sata_or_ata"):
        return False
    if disk["removable"]["source"] == "manual":
        return bus["source"] == "manual"
    return bus.get("via") in (
        "sysfs:block",
        "lsblk",
    )


def select_disk(storage, minimum):
    choices = []
    uncertain = []
    if storage["enumeration"] != "complete":
        uncertain.append("storage.enumeration")
    for disk in sorted(storage["devices"], key=lambda item: item["id"]):
        size = value(disk["size_bytes"])
        fixed = value(disk["removable"])
        if fixed is True:
            continue
        path = f"storage.devices[{disk['id']}]"
        eligible = physical(disk)
        if fixed is False and eligible and size is not None:
            choices.append(disk)
        elif size is None or size >= minimum:
            if size is None:
                uncertain.append(path + ".size_bytes")
            if fixed is None:
                uncertain.append(path + ".removable")
            if not eligible:
                uncertain.append(path + ".physical_origin")
    # Stable sort by ID above breaks size ties in ascending order.
    target = max(choices, key=lambda d: value(d["size_bytes"]), default=None)
    if target and value(target["size_bytes"]) >= minimum:
        return target, "enough", []
    if uncertain:
        return target, "unknown", uncertain
    return target, "below", []


def decide(report, entry, mode, clock, alerts):
    cpu = report["cpu"]
    memory = report["memory"]
    firmware = report["firmware"]
    arch = value(cpu["architecture"])
    capable = value(cpu["cpu_64bit_capable"])
    requires_64bit = bool(entry.get("requires_64bit"))
    blocked = arch not in (None, "x86") or (requires_64bit and capable is False)
    missing = []
    checks = [
        "free_space",
        *entry.get("conditions", []),
        "drivers",
        "connectivity",
        "workload",
    ]
    proof = []
    for group, fields in (
        ("cpu", ("architecture", "cpu_64bit_capable")),
        ("memory", ("installed_bytes", "usable_bytes")),
        ("firmware", ("boot_mode", "uefi_bitness")),
    ):
        for field in fields:
            proof.append(evidence(group + "." + field, report[group][field]))
    if arch is None:
        missing.append("cpu.architecture")
    if capable is None and requires_64bit:
        missing.append("cpu.cpu_64bit_capable")
    width = firmware["uefi_bitness"]["value"]
    if width == 32:
        missing.append("firmware.uefi32_media")
    if width is None or firmware["boot_mode"]["value"] is None:
        checks.append("boot")
    if clock != "trusted_for_rules":
        missing.append("catalog." + clock)
    requirements = entry.get("requirements") or {}
    limits = requirements.get(mode)
    if not limits or not {"minimum", "recommended", "disk"} <= limits.keys():
        limits = None
    if not entry["active"] or not limits:
        missing.append("catalog." + entry.get("id", "debian13") + "." + mode)
    ram = disk_state = "unknown"
    if limits:
        ram, pending = ram_result(
            memory, byte_count(limits["minimum"]), byte_count(limits["recommended"])
        )
        missing.extend(pending)
        target, disk_state, pending = select_disk(
            report["storage"], byte_count(limits["disk"])
        )
        missing.extend(pending)
    else:
        target, _, _ = select_disk(report["storage"], 0)
    if (
        value(memory["usable_bytes"]) is None
        and value(memory["installed_bytes"]) is not None
    ):
        checks.append("usable_ram")
    if report["storage"]["enumeration"] != "complete":
        checks.append("inventory")
    selected = target["id"] if target else None
    if target:
        for field in ("size_bytes", "removable", "interface"):
            proof.append(
                evidence(f"storage.devices[{selected}].{field}", target[field])
            )
        proof.append(
            evidence(
                f"storage.devices[{selected}].health.smart_overall",
                target["health"]["smart_overall"],
            )
        )
    if not target or target["health"]["smart_overall"].get("via") != "smartctl":
        checks.append("health")
    # Explain why an apparently large disk did not qualify. Never echo its model.
    if disk_state != "enough":
        for other in sorted(report["storage"]["devices"], key=lambda d: d["id"]):
            if other["id"] != selected:
                for field in ("size_bytes", "removable", "interface"):
                    proof.append(
                        evidence(
                            f"storage.devices[{other['id']}].{field}", other[field]
                        )
                    )
    critical = selected is not None and any(
        f["severity"] == "critical" and f["params"].get("device") == selected
        for f in alerts
    )
    if critical or blocked:
        verdict = "not_recommended"
        key = "disk_failure" if critical else "architecture"
    elif missing:
        verdict = "not_evaluable"
        key = "inconclusive"
    elif ram in ("below", "low") or disk_state == "below":
        verdict = "limited"
        key = "limited"
    else:
        verdict = "candidate"
        key = "candidate"
    return dict(
        mode=mode,
        verdict=verdict,
        evidence=proof,
        basis=basis(entry["reference"]),
        missing_facts=missing,
        checks=checks,
        finding_ids=[
            f["id"]
            for f in alerts
            if f["category"]
            in ("cpu", "firmware", "memory", "storage", "catalog", "general")
            and not (f["message_key"] == "arch_exclusion" and not requires_64bit)
        ],
        message_key=key,
        params=dict(
            device=selected,
            ram=ram,
            disk=disk_state,
            enumeration=report["storage"]["enumeration"],
            local_mb_bytes=2**20,
            local_gb_bytes=2**30,
            **{
                ("disk_requirement" if k == "disk" else k): v
                for k, v in (limits or {}).items()
            },
        ),
        clock_status=clock,
    )


def evaluate(report, *, sha256, now, tool, rules):
    if now.utcoffset() is None:
        raise ValueError("A timezone-aware assessment clock is required")
    instant = now.astimezone(timezone.utc)
    today = instant.date()
    updated = date.fromisoformat(rules["updated_at"])
    entries = rules.get("distributions", [])
    clocks = {e["id"]: clock_status(today, updated, e) for e in entries}
    overall = max(
        clocks.values(),
        key=("trusted_for_rules", "stale", "untrusted").index,
        default="untrusted",
    )
    alerts = findings(report)
    profiles = []
    if not any(entry["id"] == "debian13" for entry in entries):
        absent = dict(active=False, reference=None, requirements=None)
        for profile, mode in rules["profiles"].items():
            profiles.append(
                dict(id=profile, **decide(report, absent, mode, overall, alerts))
            )
    distributions = []
    for entry in entries:
        key = entry["id"]
        clock = clocks[key]
        info = {
            k: entry[k]
            for k in ("name", "image", "verified_at", "support_end", "active")
        }
        if not entry.get("requirements"):
            distributions.append(
                dict(
                    id=key,
                    **info,
                    clock_status=clock,
                    verdict="not_evaluable",
                    evidence=[
                        evidence("cpu.architecture", report["cpu"]["architecture"])
                    ],
                    basis=basis(entry["reference"]),
                    missing_facts=["catalog." + key + ".requirements"],
                    checks=[],
                    finding_ids=[],
                    message_key=key,
                    params={},
                )
            )
            continue
        for profile, mode in rules["profiles"].items():
            decision = decide(report, entry, mode, clock, alerts)
            distributions.append(dict(id=key + "_" + mode, **info, **decision))
            if key != "debian13":
                continue
            result = dict(id=profile, **decision)
            if profile == "light_server":
                adapters = report["network"]["adapters"]
                result["evidence"] = [
                    *decision["evidence"],
                    *(
                        evidence(
                            f"network.adapters[{a['id']}].driver_bound",
                            a["driver_bound"],
                        )
                        for a in sorted(adapters, key=lambda a: a["id"])
                    ),
                ]
                if not any(value(a["driver_bound"]) is True for a in adapters):
                    result["checks"] = [*result["checks"], "network_driver"]
                result["finding_ids"] = [
                    *decision["finding_ids"],
                    *(f["id"] for f in alerts if f["category"] == "network"),
                ]
            profiles.append(result)
    for item in [*alerts, *profiles, *distributions]:
        source = item["basis"]
        if "reference_id" in source:
            source["url"] = rules["references"][source["reference_id"]]
    return dict(
        schema_version="0.1",
        generated_at=instant.strftime("%Y-%m-%dT%H:%M:%SZ"),
        tool=tool,
        input=dict(schema_version=report["schema_version"], sha256=sha256),
        rules=dict(
            version=rules["version"],
            updated_at=rules["updated_at"],
            clock_status=overall,
        ),
        findings=alerts,
        profiles=profiles,
        distributions=distributions,
    )
