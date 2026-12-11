import re
import shlex

from ..model import detected, empty_section, unknown
from .common import attr, description
from .linux import failure

DMI = "sys/class/dmi/id/"


def machine(reader):
    return {
        "vendor": attr(reader, DMI + "sys_vendor", "sysfs:dmi"),
        "model": attr(reader, DMI + "product_name", "sysfs:dmi"),
    }


def firmware(reader):
    result = empty_section("firmware", "not_available")
    for key in ("bios_vendor", "bios_version", "bios_date"):
        result[key] = attr(
            reader, DMI + key, "sysfs:dmi", date if key == "bios_date" else description
        )
    result["secure_boot"] = unknown("unsupported")
    try:
        reader.resolve("sys/firmware/efi")
    except OSError as error:
        for key in ("efi_present", "boot_mode", "uefi_bitness"):
            result[key] = unknown(failure(error))
    else:
        result.update(
            efi_present=detected(True, "sysfs:efi"),
            boot_mode=detected("uefi", "sysfs:efi"),
            uefi_bitness=attr(
                reader,
                "sys/firmware/efi/fw_platform_size",
                "sysfs:efi",
                lambda s: {"32": 32, "64": 64}[s],
            ),
        )
    return result


def date(value):
    if not re.fullmatch(r"[0-9./-]{6,10}", value):
        raise ValueError
    return value


def operating_system(reader):
    result = empty_section("os", "not_available")
    ctx = reader.context
    for key in ("kernel_arch", "kernel_release", "python_process_bits"):
        value = getattr(ctx, key)
        if value is not None and re.fullmatch(r"[a-zA-Z0-9._+~-]{1,256}", str(value)):
            result[key] = detected(
                value, "python" if key == "python_process_bits" else "uname"
            )
    for path in ("etc/os-release", "usr/lib/os-release"):
        try:
            lines = reader.read(path).splitlines()
        except (OSError, ValueError) as error:
            result["id"] = unknown(failure(error))
            result["version_id"] = unknown(failure(error))
            continue
        result["id"] = unknown()
        result["version_id"] = unknown()
        for key in ("id", "version_id"):
            values = [
                line.partition("=")[2]
                for line in lines
                if line.startswith(key.upper() + "=")
            ]
            if not values:
                continue
            try:
                (value,) = shlex.split(values[0])
                if len(values) != 1 or not re.fullmatch("[a-z0-9._-]{1,256}", value):
                    raise ValueError
                result[key] = detected(value, "os_release")
            except ValueError:
                result[key] = unknown("parse_error")
        break
    return result
