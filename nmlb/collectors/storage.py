import re

from ..model import detected, unknown
from . import smart
from .common import Inventory, attr, positive
from .linux import failure

SOURCE = "sysfs:block"
DISK = re.compile(r"(?:[shv]d[a-z]+|xvd[a-z]+|nvme\d+n\d+|mmcblk\d+|pmem\d+)")
EMMC = ("emmc_pre_eol_raw", "emmc_life_a_raw", "emmc_life_b_raw")


def emmc(reader, path):
    result = {}
    for filename, fields in (("pre_eol_info", EMMC[:1]), ("life_time", EMMC[1:])):
        try:
            values = reader.read(path + "device/" + filename).split()
            if len(values) != len(fields):
                raise ValueError
        except (OSError, ValueError) as error:
            result.update({key: unknown(failure(error)) for key in fields})
            continue
        for key, value in zip(fields, values):
            via = "sysfs:" + key.removeprefix("e").removesuffix("_raw")
            result[key] = (
                detected(value, via)
                if re.fullmatch("0x[0-9a-fA-F]{2}", value)
                else unknown("parse_error")
            )
    return result


def interface(reader, path, name, parts):
    if any(
        part == "virtual" or part.startswith("virtio") for part in parts
    ) or name.startswith(("vd", "xvd")):
        return unknown("unsupported")
    if name.startswith("mmcblk"):
        return attr(
            reader,
            path + "device/type",
            SOURCE,
            lambda s: {"MMC": "mmc", "SD": "sd"}[s],
        )
    if any(re.fullmatch("usb[0-9]+", part) for part in parts):
        return detected("usb", SOURCE)
    if name.startswith("nvme"):
        return detected("nvme", SOURCE)
    if any(re.fullmatch("ata[0-9]+", part) for part in parts):
        return detected("sata_or_ata", SOURCE)
    return unknown()


def disk(reader, name, index):
    path = f"sys/block/{name}/"
    parts = reader.resolve(path).parts
    bus = interface(reader, path, name, parts)
    kind = bus["value"]
    media = attr(
        reader,
        path + "queue/rotational",
        SOURCE,
        lambda s: {"0": "solid_state", "1": "rotational"}[s],
    )
    removable = attr(
        reader, path + "removable", SOURCE, lambda s: {"0": False, "1": True}[s]
    )
    model = attr(
        reader,
        path + ("device/name" if name.startswith("mmcblk") else "device/model"),
        SOURCE,
    )
    if kind == "mmc":
        health = emmc(reader, path)
    else:
        health = {
            key: unknown("not_applicable" if kind else "not_available") for key in EMMC
        }
    if kind in ("mmc", "sd"):
        health.update(smart.unavailable("not_applicable"))
    else:
        eligible = (
            kind == "sata_or_ata"
            and media["value"] == "solid_state"
            and removable["value"] is False
            and any(re.fullmatch("host[0-9]+", part) for part in parts)
            and not any(re.search("raid|bridge|sas|usb", part, re.I) for part in parts)
        )
        health.update(smart.query(reader, name, eligible))
    return dict(
        id=f"disk{index}",
        size_bytes=attr(reader, path + "size", SOURCE, lambda s: positive(s) * 512),
        media=media,
        interface=bus,
        removable=removable,
        model=model,
        health=health,
    )


def storage(reader):
    inv = Inventory(reader)
    devices = []
    for name in inv.entries("sys/block"):
        if not DISK.fullmatch(name):
            if not re.fullmatch(
                r"(?:loop|ram|zram|dm-|md|sr|fd|nbd|rbd|zd)\d+|mmcblk\d+(?:boot\d+|rpmb|gp\d+|p\d+)|(?:[shv]d[a-z]+|xvd[a-z]+)\d+|nvme\d+n\d+p\d+",
                name,
            ):
                inv.missing("unsupported")
            continue
        if len(devices) == 256:
            inv.missing("unsupported")
            break
        try:
            devices.append(disk(reader, name, len(devices)))
        except OSError as error:
            inv.missing(failure(error))
            if isinstance(error, TimeoutError):
                break
    return inv.result(devices, "devices")
