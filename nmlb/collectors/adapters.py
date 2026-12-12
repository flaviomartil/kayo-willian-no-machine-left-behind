"""Join PCI functions and physical class devices by their resolved paths."""

import re

from ..model import detected, unknown
from .common import Inventory, attr, description, positive
from .linux import failure

PCI = "sys/bus/pci/devices"
ADDRESS = r"[0-9a-fA-F]{4,8}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]"


def identifier(value):
    if not re.fullmatch("(?:0x)?[a-fA-F0-9]{4}", value):
        raise ValueError
    return "0x" + value.lower().removeprefix("0x")


def binding(reader, path, via):
    try:
        driver = reader.resolve(path / "driver")
    except FileNotFoundError:
        # Only a readable directory without a driver entry confirms absence.
        try:
            if "driver" not in reader.entries(path):
                return detected(False, via), unknown("not_applicable")
        except (OSError, ValueError) as error:
            return unknown(failure(error)), unknown(failure(error))
        return unknown(), unknown()
    except OSError as error:
        return unknown(failure(error)), unknown(failure(error))
    name = driver.name
    if not re.fullmatch("[A-Za-z0-9_.+-]{1,80}", name):
        return detected(True, via), unknown("parse_error")
    return detected(True, via), detected(name, via)


def hardware(reader, path, via):
    bound, driver = binding(reader, path, via)
    bus = unknown()
    base = path
    vendor, device = "vendor", "device"
    if any(re.fullmatch(r"usb\d+", p) for p in path.parts):
        bus = detected("usb", via)
        base = path.parent if ":" in path.name else path
        vendor, device = "idVendor", "idProduct"
    elif re.fullmatch(r"mmc\d+:[a-fA-F0-9]{4}:\d+", path.name):
        bus = detected("sdio", via)
    elif re.fullmatch(ADDRESS, path.name):
        bus = detected("pci", via)
    return bus, dict(
        driver_bound=bound,
        driver=driver,
        vendor_id=attr(reader, base / vendor, via, identifier),
        device_id=attr(reader, base / device, via, identifier),
    )


def pci_devices(inv, network):
    records = {}
    for name in inv.entries(PCI):
        if not re.fullmatch(ADDRESS, name):
            inv.missing("parse_error")
            continue
        try:
            path = inv.reader.resolve(f"{PCI}/{name}")
            code = inv.reader.read(path / "class").strip().lower()
            if not re.fullmatch("0x[0-9a-f]{6}", code):
                raise ValueError
            if code.startswith("0x02" if network else "0x03"):
                records[path] = (code, None)
        except (OSError, ValueError) as error:
            inv.missing(failure(error))
            if isinstance(error, TimeoutError):
                break
    return records


def physical_devices(inv, network):
    records = pci_devices(inv, network)
    folder = "sys/class/net" if network else "sys/class/drm"
    for name in inv.entries(folder):
        if not network and not re.fullmatch("card[0-9]+", name):
            continue
        try:
            interface = inv.reader.resolve(f"{folder}/{name}")
            if interface.parts[:3] == ("sys", "devices", "virtual") or (
                network and name == "lo"
            ):
                continue
            device = inv.reader.resolve(interface / "device")
            key = device
            if re.fullmatch(r"virtio\d+", device.name) and device.parent in records:
                key = device.parent
            code, existing = records.get(key, ("", None))
            if existing is None:
                records[key] = (code, interface)
        except OSError as error:
            inv.missing(failure(error))
            if isinstance(error, TimeoutError):
                break
    return records


def link(reader, interface, code):
    via = "sysfs:network"
    kind = detected("ethernet", via) if code.startswith("0x0200") else unknown()
    state = speed = unknown()
    if interface:
        states = "up down dormant lowerlayerdown notpresent testing unknown".split()
        state = attr(
            reader,
            interface / "operstate",
            via,
            lambda s: {k: ("kernel_unknown" if k == "unknown" else k) for k in states}[
                s
            ],
        )
        speed = attr(reader, interface / "speed", via, positive)
        try:
            entries = reader.entries(interface)
            if "wireless" in entries or "phy80211" in entries:
                kind = detected("wifi", via)
            # Also check interface name for wireless patterns
            elif (
                re.fullmatch(r"[a-z]\d+wlan\d+", interface.name)
                or re.fullmatch(r"[a-z]\d+wwan\d+", interface.name)
                or "wifi" in interface.name.lower()
            ):
                kind = detected("wifi", via)
            # ARPHRD_ETHER is also used by wireless devices. Names are user-controlled.
        except (OSError, ValueError) as error:
            if not kind["value"]:
                kind = unknown(failure(error))
    return dict(kind=kind, operstate=state, speed_mbps=speed)


def adapters(reader, network):
    inv = Inventory(reader)
    via = "sysfs:network" if network else "sysfs:graphics"
    records = physical_devices(inv, network)
    items = []
    for path, (code, interface) in sorted(records.items()):
        if len(items) == 256:
            inv.missing("unsupported")
            break
        try:
            reader.check()
        except TimeoutError:
            inv.missing("timeout")
            break
        bus, item = hardware(reader, path, via)
        if network:
            item.update(id=f"net{len(items)}", bus=bus, **link(reader, interface, code))
        else:
            item.update(
                id=f"gpu{len(items)}",
                model=attr(reader, path / "product_name", via, description),
            )
        items.append(item)
    flags = {}
    if network:
        for kind in ("wifi", "ethernet"):
            found = any(item["kind"]["value"] == kind for item in items)
            flags[kind + "_present"] = (
                detected(True, via) if found else unknown(inv.reason or "not_available")
            )
    return inv.result(items, "adapters", **flags)


def network(reader):
    return adapters(reader, True)


def graphics(reader):
    return adapters(reader, False)
