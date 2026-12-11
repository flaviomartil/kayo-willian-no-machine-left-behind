"""Interpret observations without collecting data or rendering messages."""


def evidence(path, fact):
    # Do not copy arbitrary free text from imported notes or calculation descriptions.
    fields = {
        k: v for k, v in fact.items() if k in ("value", "source", "reason", "via")
    }
    if fact["source"] == "estimated":
        fields["basis"] = (
            "full/design*100" if path.endswith(".retention_percent") else "input"
        )
    return {"path": path, "fact": fields}


def basis(reference=None):
    if not reference:
        return {"type": "heuristic"}
    kind = "tool_semantics" if reference in ("smartctl", "mmc-utils") else "documented"
    return {"type": kind, "reference_id": reference}


def emmc(field, raw):
    code = int(raw, 16) if raw else 0
    if field == "pre_eol":
        if code in (1, 2, 3):
            return (
                ("normal", "warning", "urgent")[code - 1],
                "info" if code == 1 else "warning",
                {},
            )
    elif 1 <= code <= 10:
        return "wear", "info", {"low": 10 * (code - 1), "high": 10 * code}
    elif code == 11:
        return "exceeded", "warning", {}
    return "uninterpreted", "info", {}


def findings(report):
    items = []

    def add(
        key,
        category,
        proof,
        severity="info",
        reference=None,
        status="triggered",
        **params,
    ):
        identity = ".".join(
            [
                category,
                key,
                *(params[k] for k in ("device", "indicator") if k in params),
            ]
        )
        items.append(
            dict(
                id=identity,
                category=category,
                severity=severity,
                status=status,
                evidence=proof,
                basis=basis(reference),
                message_key=key,
                params=params,
            )
        )

    def simple(section, key):
        return evidence(section + "." + key, report[section][key])

    cpu = report["cpu"]
    bits = cpu["cpu_64bit_capable"]["value"]
    arch = cpu["architecture"]["value"]
    if cpu["architecture"]["source"] == "estimated":
        arch = None
    if cpu["cpu_64bit_capable"]["source"] == "estimated":
        bits = None
    if arch not in (None, "x86") or bits is False:
        add(
            "arch_exclusion",
            "cpu",
            [simple("cpu", "architecture"), simple("cpu", "cpu_64bit_capable")],
            reference="D13-arch",
        )
    if bits is True and report["os"]["python_process_bits"]["value"] == 32:
        add(
            "process32",
            "cpu",
            [simple("cpu", "cpu_64bit_capable"), simple("os", "python_process_bits")],
        )
    if report["firmware"]["uefi_bitness"]["value"] == 32:
        add("uefi32", "firmware", [simple("firmware", "uefi_bitness")], "warning")
    if report["firmware"]["secure_boot"]["value"] is not None:
        add("secure_boot", "firmware", [simple("firmware", "secure_boot")])
    for d in sorted(report["storage"]["devices"], key=lambda d: d["id"]):
        device = d["id"]
        prefix = f"storage.devices[{device}]."
        bus = d["interface"]["value"]
        health = d["health"]
        if d["media"]["value"] == "rotational":
            add(
                "rotational",
                "storage",
                [evidence(prefix + "media", d["media"])],
                device=device,
            )
        if bus == "mmc":
            for indicator in ("life_a", "life_b", "pre_eol"):
                field = "emmc_" + indicator + "_raw"
                fact = health[field]
                key, severity, params = emmc(indicator, fact["value"])
                add(
                    key,
                    "storage",
                    [evidence(prefix + "health." + field, fact)],
                    severity,
                    "mmc-utils",
                    "not_evaluable" if key == "uninterpreted" else "triggered",
                    device=device,
                    indicator=indicator,
                    **params,
                )
        smart = health["smart_overall"]
        if (
            smart["value"] == "failed"
            and smart.get("via") == "smartctl"
            and smart["source"] == "detected"
            and bus not in ("mmc", "sd")
        ):
            add(
                "smart_failed",
                "storage",
                [evidence(prefix + "health.smart_overall", smart)],
                "critical",
                "smartctl",
                device=device,
            )
        for key in ("pending_sectors", "reallocated_sectors"):
            fact = health[key]
            if bus == "sata_or_ata" and fact.get("via") == "smartctl" and fact["value"]:
                add(
                    key,
                    "storage",
                    [evidence(prefix + "health." + key, fact)],
                    "warning",
                    "smartctl",
                    device=device,
                    count=fact["value"],
                )
    for b in sorted(report["battery"]["batteries"], key=lambda b: b["id"]):
        percent = b["retention_percent"]["value"]
        proof = [
            evidence(f"battery.batteries[{b['id']}].{k}", b[k])
            for k in (
                "full_capacity",
                "design_capacity",
                "capacity_unit",
                "retention_percent",
            )
        ]
        if percent is None:
            add(
                "battery_missing",
                "battery",
                proof,
                status="not_evaluable",
                device=b["id"],
            )
        else:
            add(
                "retention", "battery", proof, device=b["id"], percent=round(percent, 2)
            )
    for group in ("network", "graphics"):
        for a in sorted(report[group]["adapters"], key=lambda a: a["id"]):
            if a["driver_bound"]["value"] is False:
                add(
                    "unbound",
                    group,
                    [
                        evidence(
                            f"{group}.adapters[{a['id']}].driver_bound",
                            a["driver_bound"],
                        )
                    ],
                    "warning",
                    device=a["id"],
                )
    if (
        arch is None
        or bits is None
        or all(
            f["value"] is None
            for k, f in report["memory"].items()
            if k != "swap_total_bytes"
        )
        or not report["storage"]["devices"]
    ):
        add(
            "collect",
            "general",
            [
                simple("cpu", "architecture"),
                simple("cpu", "cpu_64bit_capable"),
                simple("memory", "usable_bytes"),
                simple("memory", "installed_bytes"),
            ],
            status="not_evaluable",
        )
    return sorted(
        items,
        key=lambda f: (("critical", "warning", "info").index(f["severity"]), f["id"]),
    )
