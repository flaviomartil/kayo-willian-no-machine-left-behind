"""Compact presentation of existing verdicts. No capacity thresholds live here."""

import os
import textwrap
from decimal import Decimal

from .collectors.common import description


def palette(stream, disabled=False):
    term = os.getenv("TERM", "").lower()
    if (
        disabled
        or "NO_COLOR" in os.environ
        or not stream.isatty()
        or term in ("", "dumb", "unknown", "mono")
        or "mono" in term
    ):
        return {}
    if os.getenv("COLORTERM", "").lower() in ("truecolor", "24bit") or "direct" in term:
        return {
            "title": "38;2;16;16;16;48;2;255;222;23",
            "warning": "38;2;255;255;255;48;2;217;35;15",
        }
    if (
        term.startswith(
            (
                "xterm",
                "screen",
                "tmux",
                "linux",
                "rxvt",
                "vt100-color",
                "ansi",
                "alacritty",
                "foot",
                "konsole",
            )
        )
        or "color" in term
    ):
        return {"title": "30;43", "warning": "1;37;41"}
    return {}


def style(text, colors, role="title"):
    return f"\033[{colors[role]}m{text}\033[0m" if colors else text


def size(amount, msg):
    if amount is None:
        return msg["unknown_fact"]
    number = Decimal(amount)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB"):
        if number < 1024:
            break
        number /= 1024
    if number >= 1024:
        return msg["unknown_fact"]
    readable = f"{number:.1f}".removesuffix(".0").replace(".", msg["decimal"])
    return f"{readable} {unit}"


def safe_name(value):
    try:
        return textwrap.shorten(description(value or ""), width=64, placeholder="…")
    except ValueError:
        return ""


def hardware(machine, msg):
    lines = [msg["origin_" + machine["mode"]]]

    def add(key, *parts):
        text = " ".join(filter(None, parts))
        if text:
            lines.append(f"{msg[key]} · {text}")

    identity = machine["machine"]
    alias = safe_name(machine.get("label"))
    if alias:
        add("nickname", alias)
    add(
        "computer",
        safe_name(identity["vendor"]["value"]),
        safe_name(identity["model"]["value"]),
    )
    cpu = machine["cpu"]
    name = (
        safe_name(cpu["model_name"]["value"])
        or cpu["architecture"]["value"]
        or msg["unknown_fact"]
    )
    for field, key in (("physical_cores", "cores"), ("logical_cores", "threads")):
        count = cpu[field]["value"]
        if count:
            name += f" · {count} {msg[key]}"
    add("processor", name)
    memory = machine["memory"]
    ram = memory["usable_bytes"]["value"]
    label = "usable"
    if ram is None and memory["installed_bytes"]["value"] is not None:
        label = "installed"
        ram = memory["installed_bytes"]["value"]
    disks = machine["storage"]["devices"]
    media = {
        "mmc": "eMMC",
        "nvme": "NVMe",
        "sd": "SD",
        "usb": "USB",
        "sata_or_ata": "ATA/SATA",
    }
    descriptions = []
    for disk in disks[:3]:
        bus = media.get(disk["interface"]["value"], "")
        capacity = size(disk["size_bytes"]["value"], msg)
        kind = (
            {"solid_state": "SSD", "rotational": "HDD"}.get(disk["media"]["value"], "")
            if bus not in ("eMMC", "SD")
            else ""
        )
        descriptions.append(" ".join(filter(None, (capacity, kind, bus))))
    if len(disks) > 3:
        descriptions.append(msg["more_disks"].format(count=len(disks) - 3))
    if label == "usable" and memory["installed_bytes"]["value"] is not None:
        add("installed", size(memory["installed_bytes"]["value"], msg))
    add(label, size(ram, msg))
    add("disks", ", ".join(descriptions) or msg["unknown_fact"])
    for adapter in machine["network"]["adapters"][:3]:
        kind = {"wifi": "Wi-Fi", "ethernet": "Ethernet"}.get(
            adapter["kind"]["value"], ""
        )
        speed = adapter["speed_mbps"]["value"]
        add("network_label", kind, f"{msg['link']} {speed} Mb/s" if speed else "")
    for adapter in machine["graphics"]["adapters"][:3]:
        driver = safe_name(adapter["driver"]["value"])
        add(
            "display_label",
            safe_name(adapter["model"]["value"]),
            f"driver {driver}" if driver else "",
        )
    system = machine["os"]
    add(
        "os_label",
        safe_name(system["id"]["value"]),
        safe_name(system["version_id"]["value"]),
    )
    return lines


def profile_line(item, msg):
    description = msg["short_" + item["verdict"]]
    reasons = []
    if item["verdict"] == "limited":
        params = item["params"]
        if params["ram"] in ("low", "below"):
            reasons.append(msg["short_ram_" + params["ram"]])
        if params["disk"] == "below":
            reasons.append(msg["short_disk_below"])
    if item["verdict"] == "not_recommended":
        reasons.append(msg["short_" + item["message_key"]])
    if reasons:
        description += " (" + ", ".join(reasons) + ")"
    return f"{msg[item['id']]} · {description}"


def attention(report, msg):
    """Keep every warning, then group repeated checks across both profiles."""
    for item in report["findings"]:
        key = item["message_key"]
        if item["severity"] == "info":
            if key == "battery_missing":
                yield "", msg["short_battery_missing"]
            continue
        params = dict(item["params"], component=msg.get(item["category"], ""))
        if "indicator" in params:
            params["indicator"] = {"life_a": "A", "life_b": "B", "pre_eol": "pre-EOL"}[
                params["indicator"]
            ]
        label = msg[
            "critical" if item["severity"] == "critical" else "severity_warning"
        ]
        yield label, msg.get("short_" + key, msg[key]).format(**params)
    profiles = report["profiles"]
    clock = profiles[0]["clock_status"]
    if clock != "trusted_for_rules":
        yield "", msg["short_" + clock]
    missing = {k.split(".")[0] for p in profiles for k in p["missing_facts"]}
    checks = {k for p in profiles for k in p["checks"]}
    if {"cpu", "memory", "storage"} <= missing:
        yield "", msg["short_collect"]
        return
    if "cpu" in missing:
        yield "", msg["verify_cpu"]
    if "memory" in missing:
        yield (
            "",
            msg[
                "ram_inconsistent"
                if any(p["params"]["ram"] == "inconsistent" for p in profiles)
                else "verify_ram"
            ],
        )
    elif "usable_ram" in checks:
        yield "", msg["usable_ram"]
    if "storage" in missing:
        yield "", msg["verify_disk"]
    elif "health" in checks:
        yield "", msg["verify_health"]
    if "boot" in checks:
        yield "", msg["verify_boot"]
    if "network_driver" in checks:
        yield "", msg["verify_network"]


def recommendations(machine, report, msg):
    """Select operational checks from the facts that raised them.

    General guidance lives in the detailed report and docs; the compact view
    only repeats a check when this machine's facts make it relevant.
    """
    profiles = report["profiles"]
    params = [profile["params"] for profile in profiles]
    ram = {item.get("ram") for item in params}
    disk = {item.get("disk") for item in params}
    missing = {key.split(".")[0] for p in profiles for key in p["missing_facts"]}
    adapters = machine["network"]["adapters"]
    keys = []
    if "memory" in missing or ram & {"low", "below", "uncertain", "inconsistent"}:
        keys.append("swap")
    if "enough" in disk:
        keys.append("free_space")
    if adapters:
        keys.append("connectivity")
    if any(a["driver"]["value"] is None for a in adapters) or any(
        a["driver"]["value"] is None for a in machine["graphics"]["adapters"]
    ):
        keys.append("drivers")
    return [msg[key] for key in keys if key in msg]


def summary(machine, report, msg, colors, width=80):
    lines = []

    def line(text, indent="  ", role=None):
        wrapped = textwrap.wrap(
            text, width=max(12, width - len(indent)), break_on_hyphens=False
        )
        for index, part in enumerate(wrapped):
            prefix = indent if not index else " " * len(indent)
            lines.append(prefix + (style(part, colors, role) if role else part))

    def section(key):
        lines.append("")
        line(msg[key], "", "title")

    line("NMLB · " + msg["title"], "", "title")
    section("hardware")
    for text in hardware(machine, msg):
        line(text)
    for item in report["findings"]:
        key = item["message_key"]
        if (
            key in ("wear", "normal", "uninterpreted")
            and item["evidence"][0]["fact"]["value"] is not None
        ):
            params = dict(item["params"])
            params["indicator"] = {"life_a": "A", "life_b": "B", "pre_eol": "pre-EOL"}[
                params["indicator"]
            ]
            line(msg.get("short_" + key, msg[key]).format(**params))
    section("uses")
    for profile in report["profiles"]:
        line(profile_line(profile, msg))
        if profile["verdict"] == "candidate":
            line(msg["example_" + profile["id"]], "    ")
    for text in recommendations(machine, report, msg):
        line(text, "- ")
    section("choices")
    choices = {}
    for item in report["distributions"]:
        if item["active"] and item["verdict"] in ("candidate", "limited"):
            choices.setdefault(
                item["name"]
                + " "
                + item["image"]
                + (" · " + msg["restricted"] if item["verdict"] == "limited" else ""),
                [],
            ).append(msg[item["mode"]])
    for name, modes in choices.items():
        line(name + " · " + (msg["both_modes"] if len(modes) == 2 else modes[0]))
    if not choices:
        line(msg["no_choice"])
    section("attention")
    for label, text in dict.fromkeys(attention(report, msg)):
        line(f"{label} · {text}" if label else text, "- ", "warning" if label else None)
    if machine["mode"] == "manual":
        line(msg["declared_warning"], "- ")
    line(msg["short_limits"], "- ")
    lines.append("")
    line(msg["short_more"], "")
    return ("\n".join(lines) + "\n").encode()
