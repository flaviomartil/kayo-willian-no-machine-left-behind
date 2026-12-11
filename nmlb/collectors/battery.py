from ..model import detected, unknown
from .common import Inventory, attr, number, positive

SOURCE = "sysfs:power_supply"


def capacity(reader, path):
    candidates = []
    for family, unit in (("energy", "uWh"), ("charge", "uAh")):
        full = attr(reader, path + family + "_full", SOURCE, number)
        design = attr(reader, path + family + "_full_design", SOURCE, positive)
        candidates.append((full, design, unit))

    def priority(pair):
        full, design, _ = pair
        return (
            full["value"] is not None,
            design["value"] is not None,
            full.get("reason") != "not_available",
        )

    full, design, unit = max(candidates, key=priority)
    current, total = full["value"], design["value"]
    retention = unknown(full.get("reason", design.get("reason", "not_available")))
    if current is not None and total is not None:
        if current * 2 <= total * 3:
            retention = {
                "source": "estimated",
                "basis": "full/design*100",
                "value": current / total * 100,
            }
        else:
            retention = unknown("implausible_value")
    return dict(
        full_capacity=full,
        design_capacity=design,
        capacity_unit=detected(unit, SOURCE)
        if current is not None or total is not None
        else unknown(),
        retention_percent=retention,
        cycle_count=attr(reader, path + "cycle_count", SOURCE, number),
    )


def battery(reader):
    inv = Inventory(reader)
    items = []
    confirmed = False
    uncertain = None
    for name in inv.entries("sys/class/power_supply"):
        path = f"sys/class/power_supply/{name}/"
        kind = attr(reader, path + "type", SOURCE)
        if kind["value"] is None:
            inv.missing(kind["reason"])
        elif kind["value"] == "Battery":
            present = attr(
                reader, path + "present", SOURCE, lambda s: {"0": False, "1": True}[s]
            )
            if present["value"] is False:
                continue
            if present["value"] is True:
                confirmed = True
            else:
                uncertain = present["reason"]
            items.append(dict(id=f"bat{len(items)}", **capacity(reader, path)))
        if len(items) > 256 or inv.reason == "timeout":
            break
    present = (
        detected(confirmed, SOURCE)
        if confirmed or not (uncertain or inv.reason)
        else unknown(uncertain or inv.reason)
    )
    return inv.result(items, "batteries", present=present)
