"""Synthetic Linux trees inspired by the maintainer's notes, never captures."""

import os
import socket
import subprocess
import time
from dataclasses import replace

import pytest
from jsonschema import Draft202012Validator

from nmlb.cli import main
from nmlb.collectors.reader import Reader
from nmlb.model import SCHEMA, detected, dumps, loads, unknown, validate
from nmlb.scan import scan


def put(path, **attributes):
    path.mkdir(parents=True, exist_ok=True)
    for name, value in attributes.items():
        (path / name).write_text(str(value) + "\n")
    return path


def link(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(os.path.relpath(target, path.parent))


def processor(tree, model, count):
    (tree / "proc/cpuinfo").write_text(
        "\n".join(
            f"processor: {i}\nmodel name: {model}\ncpu family: 6\nflags: lm vmx\n"
            for i in range(count)
        )
    )
    for i in range(count):
        put(
            tree / f"sys/devices/system/cpu/cpu{i}/topology",
            physical_package_id=0,
            core_id=i % 4,
        )


def device(tree, name, parent, sectors):
    path = put(
        tree / "sys/devices" / parent / "block" / name,
        size=sectors,
        removable=0,
        dev="8:0",
    )
    put(path / "queue", rotational=0, physical_block_size=4096)
    link(path / "device", path.parent.parent)
    link(tree / "sys/block" / name, path)
    return path.parent.parent


def pci(tree, address, code):
    path = put(
        tree / "sys/devices/pci0000:00" / address,
        vendor="0x1234",
        device="0xabcd",
        **{"class": code},
    )
    link(tree / "sys/bus/pci/devices" / address, path)
    return path


def net(tree, hardware, wifi):
    path = put(
        hardware / "net/private-name",
        operstate="unknown",
        type=1,
        speed=100,
        address="PRIVATE-CANARY",
    )
    link(path / "device", hardware)
    link(tree / "sys/class/net/private-name", path)
    if wifi:
        put(path / "wireless")


@pytest.fixture
def fedora(tree):
    processor(tree, "Intel Core i7-3770", 8)
    put(tree / "proc", meminfo="MemTotal: 15728640 kB\nSwapTotal: 8388608 kB")
    put(
        tree / "etc",
        **{"os-release": 'ID=fedora\nVERSION_ID="synthetic"\nNAME=$(PRIVATE-CANARY)'},
    )
    put(
        device(tree, "sda", "pci0000:00/ata1/host0/target0/0:0:0:0", 234461594),
        model="Synthetic SATA",
        serial="PRIVATE-CANARY",
    )
    for name in ("zram0", "md0", "sda1", "ram0", "dm-1", "loop0", "sr0"):
        put(tree / "sys/block" / name, size=1234)
    net(tree, pci(tree, "0000:00:02.0", "0x020000"), False)
    gpu = pci(tree, "0000:00:03.0", "0x030000")
    card = put(gpu / "drm/card0")
    link(card / "device", gpu)
    link(tree / "sys/class/drm/card0", card)
    link(gpu / "driver", put(tree / "sys/bus/pci/drivers/synthetic"))
    put(tree / "sys/class/power_supply/AC", type="Mains")
    return tree


@pytest.fixture
def motion(tree):
    processor(tree, "Intel Atom x5-Z8350", 4)
    put(tree / "proc", meminfo="MemTotal: 1887437 kB")
    put(tree / "usr/lib", **{"os-release": 'ID=debian\nVERSION_ID="13"'})
    link(tree / "etc/os-release", tree / "usr/lib/os-release")
    dmi = put(
        tree / "sys/devices/virtual/dmi/id",
        sys_vendor="Positivo",
        product_name="Motion",
        product_serial="PRIVATE-CANARY",
        product_uuid="PRIVATE-CANARY",
        bios_date="01/01/2020",
    )
    link(tree / "sys/class/dmi/id", dmi)
    card = device(tree, "mmcblk2", "platform/mmc_host/mmc2/mmc2:0001", 61027123)
    put(card, type="MMC", name="Synthetic", pre_eol_info="0x01", life_time="0x01 0x06")
    for suffix in ("boot0", "boot1", "rpmb", "gp0", "p1"):
        put(tree / "sys/block" / ("mmcblk2" + suffix), size=8192)
    put(tree / "sys/firmware/efi", fw_platform_size=64)
    put(tree / "sys/class/power_supply/portable", type="Battery", charge_full=10499216)
    wifi = put(
        tree / "sys/devices/platform/mmc_host/mmc1/mmc1:0001/mmc1:0001:1",
        vendor="0x1234",
        device="0xabcd",
    )
    net(tree, wifi, True)
    put(tree / "sys/bus/pci/devices")
    put(tree / "sys/class/drm")
    link(tree / "sys/class/net/virtual", put(tree / "sys/devices/virtual/net/virtual"))
    return tree


def check(report):
    Draft202012Validator(SCHEMA).validate(report)
    data = dumps(report)
    assert loads(data) == report
    for secret in (b"PRIVATE-CANARY", b"private-name", b"/sys/", b"mmcblk2"):
        assert secret not in data
    assert all(
        c.get("reason") != "internal_error" for c in report["collection"]["collectors"]
    )


def test_motion(motion, context, monkeypatch):
    def block(*args, **kwargs):
        pytest.fail("Network or command access")

    monkeypatch.setattr(socket, "socket", block)
    monkeypatch.setattr(subprocess, "Popen", block)
    before = {p: p.read_bytes() for p in motion.rglob("*") if p.is_file()}
    r = scan(context, motion)
    assert before == {p: p.read_bytes() for p in motion.rglob("*") if p.is_file()}
    check(r)
    assert r["machine"]["model"]["value"] == "Motion"
    assert r["machine"]["vendor"]["value"] == "Positivo"
    assert r["os"]["id"]["value"] == "debian"
    assert r["firmware"]["uefi_bitness"]["value"] == 64
    assert r["firmware"]["boot_mode"]["value"] == "uefi"
    assert (
        r["cpu"]["physical_cores"]["value"] == r["cpu"]["logical_cores"]["value"] == 4
    )
    (disk,) = r["storage"]["devices"]
    assert disk["interface"]["value"] == "mmc"
    assert round(disk["size_bytes"]["value"] / 2**30, 1) == 29.1
    for key, value in [("pre_eol", "0x01"), ("life_a", "0x01"), ("life_b", "0x06")]:
        assert disk["health"][f"emmc_{key}_raw"] == detected(value, "sysfs:mmc_" + key)
    (battery,) = r["battery"]["batteries"]
    assert battery["full_capacity"]["value"] == 10499216
    assert battery["capacity_unit"]["value"] == "uAh"
    assert battery["design_capacity"] == battery["retention_percent"] == unknown()
    (adapter,) = r["network"]["adapters"]
    assert adapter["bus"]["value"] == "sdio"
    assert adapter["operstate"]["value"] == "kernel_unknown"
    assert r["network"]["wifi_present"]["value"] is True
    assert r["network"]["ethernet_present"] == unknown()


def test_fedora(fedora, context):
    r = scan(context, fedora)
    check(r)
    assert r["cpu"]["physical_cores"]["value"] == 4
    assert r["cpu"]["logical_cores"]["value"] == 8
    assert r["os"]["id"]["value"] == "fedora"
    assert r["storage"]["enumeration"] == "complete"
    (disk,) = r["storage"]["devices"]
    assert disk["interface"]["value"] == "sata_or_ata"
    assert disk["media"]["value"] == "solid_state"
    assert disk["size_bytes"]["value"] == 234461594 * 512
    assert disk["health"]["smart_overall"] == unknown("permission_denied")
    assert r["firmware"]["efi_present"] == r["firmware"]["boot_mode"] == unknown()
    assert r["battery"]["present"]["value"] is False
    (adapter,) = r["network"]["adapters"]
    assert adapter["driver_bound"]["value"] is False
    assert adapter["kind"]["value"] == "ethernet"
    (gpu,) = r["graphics"]["adapters"]
    assert gpu["driver"]["value"] == "synthetic"
    assert gpu["vendor_id"]["value"] == "0x1234"


@pytest.mark.parametrize(
    "values,percent,unit",
    [
        (dict(charge_full=80, energy_full_design=100), None, "uAh"),
        (dict(energy_full=80, energy_full_design=0), None, "uWh"),
        (dict(energy_full=151, energy_full_design=100), None, "uWh"),
        (dict(energy_full=150, energy_full_design=100), 150, "uWh"),
        (dict(charge_full=0, charge_full_design=100), 0, "uAh"),
        (dict(charge_full=50, charge_full_design=100, energy_full=30), 50, "uAh"),
    ],
)
def test_capacity(tree, context, values, percent, unit):
    put(tree / "sys/class/power_supply/cell", type="Battery", cycle_count=0, **values)
    r = scan(context, tree)
    check(r)
    (item,) = r["battery"]["batteries"]
    assert item["capacity_unit"]["value"] == unit
    assert item["retention_percent"]["value"] == percent


def test_partial_and_pci_without_driver(tree, context):
    pci(tree, "0000:00:01.0", "0x028000")
    put(tree / "sys/class/power_supply/unknown")
    r = scan(context, tree)
    check(r)
    assert r["battery"]["enumeration"] == "partial"
    assert r["battery"]["present"] == unknown()
    assert r["network"]["enumeration"] == "partial"
    (item,) = r["network"]["adapters"]
    assert item["driver_bound"]["value"] is False
    assert item["kind"] == unknown()


def test_usb(tree, context):
    parent = put(tree / "sys/devices/usb1/1-1", idVendor="1234", idProduct="abcd")
    net(tree, put(parent / "1-1:1.0"), True)
    put(device(tree, "sdb", "usb1/1-2/ata2", 100), model="USB disk")
    r = scan(context, tree)
    check(r)
    assert r["storage"]["devices"][0]["interface"]["value"] == "usb"
    (adapter,) = r["network"]["adapters"]
    assert adapter["bus"]["value"] == "usb"
    assert adapter["vendor_id"]["value"] == "0x1234"


@pytest.mark.parametrize("kind,bus", [("SD", "sd"), ("unknown", None)])
def test_card_type(motion, context, kind, bus):
    put(motion / "sys/block/mmcblk2/device", type=kind)
    (disk,) = scan(context, motion)["storage"]["devices"]
    assert disk["interface"]["value"] == bus
    assert disk["health"]["emmc_life_a_raw"]["value"] is None


def test_malformed(motion, context):
    put(motion / "sys/block/mmcblk2/device", life_time="0x0B invalid")
    put(motion / "sys/firmware/efi", fw_platform_size="16")
    put(motion / "usr/lib", **{"os-release": "ID=$(PRIVATE-CANARY)"})
    r = scan(context, motion)
    check(r)
    health = r["storage"]["devices"][0]["health"]
    assert health["emmc_life_a_raw"]["value"] == "0x0B"
    assert health["emmc_life_b_raw"] == unknown("parse_error")
    assert r["os"]["id"] == r["firmware"]["uefi_bitness"] == unknown("parse_error")


@pytest.mark.parametrize(
    "destination", ["../../../outside", "/etc", "id", "../../../../sys"]
)
def test_escape(tmp_path, destination):
    put(tmp_path / "outside", product_name="PRIVATE-CANARY")
    put(tmp_path / "sys/class/dmi")
    (tmp_path / "sys/class/dmi/id").symlink_to(destination)
    reader = Reader(tmp_path, time.monotonic() + 2)
    with pytest.raises(PermissionError):
        reader.read("sys/class/dmi/id/product_name")


def test_leaf_symlink(tmp_path, context):
    dmi = put(tmp_path / "sys/class/dmi/id", product_serial="PRIVATE-CANARY")
    link(dmi / "product_name", dmi / "product_serial")
    assert scan(context, tmp_path)["machine"]["model"]["value"] is None


def test_no_os_credit(tmp_path, context, capsys):
    args = ["scan", "-o", "-"]
    context = replace(context, kernel_arch="x86_64", python_process_bits=32)
    put(tmp_path / "etc", **{"os-release": "ID=fedora"})
    assert main(args, root=tmp_path, context=context) == 6
    r = loads(capsys.readouterr().out.encode())
    assert r["os"]["python_process_bits"]["value"] == 32
    put(tmp_path / "sys/firmware/efi", fw_platform_size=32)
    assert main(args, root=tmp_path, context=context) == 0
    assert (
        loads(capsys.readouterr().out.encode())["firmware"]["uefi_bitness"]["value"]
        == 32
    )


def test_denied_inventory(motion, context):
    class Denied(Reader):
        def entries(self, path):
            if path == "sys/block":
                raise PermissionError
            return super().entries(path)

    r = scan(context, motion, reader_type=Denied)
    check(r)
    assert r["storage"]["enumeration"] == "unknown"
    assert (
        next(c for c in r["collection"]["collectors"] if c["id"] == "storage")["reason"]
        == "permission_denied"
    )


@pytest.mark.parametrize(
    "case",
    [
        "duplicate",
        "contradictory",
        "missing",
        "duplicate_item",
        "driver",
        "mmc",
        "boot",
        "absent",
    ],
)
def test_schema_semantics(motion, context, case):
    r = scan(context, motion)
    records = r["collection"]["collectors"]
    if case == "duplicate":
        records.append(dict(records[0], status="partial"))
    elif case == "contradictory":
        records[0]["reason"] = "timeout"
    elif case == "missing":
        records.pop()
    elif case == "duplicate_item":
        r["storage"]["devices"] *= 2
    elif case == "driver":
        r["network"]["adapters"][0]["driver"] = detected("driver", "sysfs:network")
    elif case == "mmc":
        r["storage"]["devices"][0]["interface"]["value"] = "sd"
    elif case == "boot":
        r["firmware"]["boot_mode"] = unknown()
    else:
        r["battery"]["present"]["value"] = False
    assert not Draft202012Validator(SCHEMA).is_valid(r)
    with pytest.raises(ValueError):
        validate(r)


@pytest.mark.parametrize("case", ["status", "duplicate_id", "cpu", "percentage"])
def test_cross_field_validation(motion, context, case):
    put(motion / "sys/class/power_supply/portable", charge_full_design=10499216)
    r = scan(context, motion)
    check(r)
    if case == "status":
        r["collection"]["collectors"][0]["status"] = "failed"
    elif case == "duplicate_id":
        disk = r["storage"]["devices"][0]
        r["storage"]["devices"].append(dict(disk, model=unknown()))
    elif case == "cpu":
        r["cpu"]["physical_cores"]["value"] = 5
    else:
        r["battery"]["batteries"][0]["retention_percent"]["value"] = 1
    with pytest.raises(ValueError):
        validate(r)


def test_smart_integration(fedora, context, monkeypatch):
    from nmlb.collectors import smart

    calls = []

    def respond(reader, name, device_id):
        calls.append((name, device_id))
        return 8, b'{"device":{"protocol":"ATA"},"smart_status":{"passed":false}}'

    root = replace(context, uid=0)
    result = scan(root, fedora, executor=respond)
    assert result["storage"]["devices"][0]["health"]["smart_overall"] == unknown(
        "unsupported"
    )
    assert calls == []
    monkeypatch.setattr(smart, "ACTIVE_SMART", True)
    put(device(fedora, "sdb", "usb1/1-2/ata2/host3", 1234), model="USB")
    put(device(fedora, "sdc", "ata3/host4", 1234) / "block/sdc/queue", rotational=1)
    device(fedora, "nvme0n1", "nvme/nvme0", 1234)
    result = scan(root, fedora, executor=respond)
    check(result)
    assert calls == [("sda", "8:0")]
    assert (
        next(
            d
            for d in result["storage"]["devices"]
            if d["interface"]["value"] == "sata_or_ata"
        )["health"]["smart_overall"]["value"]
        == "failed"
    )


def test_wrong_status_schema(motion, context):
    report = scan(context, motion)
    report["collection"]["collectors"][0]["status"] = "skipped"
    assert not Draft202012Validator(SCHEMA).is_valid(report)
    with pytest.raises(ValueError):
        validate(report)


def test_untrusted_attributes(motion, context, capsys):
    put(
        motion / "sys/class/dmi/id",
        sys_vendor="00:11:22:33:44:55",
        product_name="/home/PRIVATE-CANARY",
    )
    assert (
        main(["--lang", "pt-BR", "scan", "-o", "-"], root=motion, context=context) == 0
    )
    out, err = capsys.readouterr()
    assert "PRIVATE-CANARY" not in out + err
    assert "00:11:22:33:44:55" not in out + err
    assert "SMART" in err
    assert loads(out.encode())["machine"]["model"] == unknown("parse_error")


def test_source_bounds(tmp_path):
    put(tmp_path / "sys/kernel/debug", product_name="PRIVATE-CANARY")
    link(tmp_path / "sys/class/dmi/id", tmp_path / "sys/kernel/debug")
    with pytest.raises(PermissionError):
        Reader(tmp_path, time.monotonic() + 1).read("sys/class/dmi/id/product_name")


@pytest.mark.parametrize(
    "scenario,desktop,server",
    [("fedora", "candidate", "candidate"), ("motion", "limited", "candidate")],
)
def test_simulated_assessments(request, scenario, desktop, server, context):
    """Synthetic Fedora and Positivo Motion simulations, not hardware validations."""
    from datetime import datetime, timezone

    from nmlb.assessment import SCHEMA as assessment_schema
    from nmlb.assessment import assess, load_rules, validate_assessment
    from nmlb.cli import messages
    from nmlb.report_text import render

    root = request.getfixturevalue(scenario)
    from nmlb.summary import summary

    machine = scan(context, root)
    data = dumps(machine)
    rules = load_rules()
    r = assess(data, datetime(2026, 12, 11, tzinfo=timezone.utc), rules)
    validate_assessment(r, rules)
    Draft202012Validator(assessment_schema).validate(r)
    assert [p["verdict"] for p in r["profiles"]] == [desktop, server]
    assert [p["verdict"] for p in r["distributions"][:2]] == [desktop, server]
    assert [p["verdict"] for p in r["distributions"][2:4]] == [desktop, server]
    assert all(p["verdict"] == "not_evaluable" for p in r["distributions"][4:])
    for lang in ("en", "pt-BR"):
        msg = messages(lang)
        compact = summary(machine, r, msg, {}).decode()
        assert "Debian 13" in compact and "Debian 12 i386" in compact
        assert msg["short_candidate"] in compact
        assert msg["example_light_server"] in compact
        assert (
            "100 Mb/s" in compact
            and msg["threads"] in compact
            and msg["cores"] in compact
        )
        assert all(
            t not in compact
            for t in (
                "antiX",
                "Void",
                "MX Linux",
                "PRIVATE-CANARY",
                "SHA-256",
                "https:",
                "storage.devices",
            )
        )
        if scenario == "motion":
            assert (
                msg["short_limited"] in compact
                and msg["short_battery_missing"] in compact
            )
            assert "29" + msg["decimal"] + "1 GiB" in compact
            assert "Positivo Motion" in compact and "Wi-Fi" in compact
            assert "eMMC A" in compact and "0–10%" in compact
            assert "eMMC B" in compact and "50–60%" in compact
            assert "pre-EOL" in compact and "debian 13" in compact
            assert "Debian 13 amd64 · " + msg["restricted"] in compact
            assert msg["no_desktop"] in compact and msg["both_modes"] not in compact
        else:
            assert msg["both_modes"] in compact
            assert "driver synthetic" in compact and "fedora" in compact
            assert "SSD ATA/SATA" in compact and "Ethernet" in compact
        text = render(r, messages(lang), rules["references"]).decode()
        assert "PRIVATE-CANARY" not in text
        if scenario == "motion":
            assert "0–10%" in text and "50–60%" in text
            assert (
                "pre-EOL" in text
                and messages(lang)["battery_missing"].format(device="bat0") in text
            )
            assert "network_driver" in r["profiles"][1]["checks"]
        else:
            assert "boot" in r["profiles"][0]["checks"]


@pytest.mark.parametrize("present,expected", [(None, None), (1, True), (0, False)])
def test_presence_is_separate_from_enumeration(motion, context, present, expected):
    if present is not None:
        put(motion / "sys/class/power_supply/portable", present=present)
    r = scan(context, motion)
    check(r)
    assert r["battery"]["present"]["value"] is expected
    assert len(r["battery"]["batteries"]) == (0 if present == 0 else 1)


def test_network_name_is_not_evidence(tree, context):
    parent = put(tree / "sys/devices/usb1/1-1/1-1:1.0")
    interface = put(parent / "net/eth0", type=1)
    link(interface / "device", parent)
    link(tree / "sys/class/net/eth0", interface)
    r = scan(context, tree)
    check(r)
    assert r["network"]["ethernet_present"]["value"] is None


@pytest.mark.parametrize("name", ["wlan0", "wwan0", "wifi0", "x1wlan0", "x1wwan0"])
def test_misleading_network_name_is_not_wifi(tree, context, name):
    """User-controlled names (incl. WWAN, which is not Wi-Fi) are not evidence."""
    parent = put(tree / "sys/devices/usb1/1-1/1-1:1.0")
    interface = put(parent / f"net/{name}", type=1)
    link(interface / "device", parent)
    link(tree / f"sys/class/net/{name}", interface)
    r = scan(context, tree)
    check(r)
    (adapter,) = r["network"]["adapters"]
    assert adapter["kind"] == unknown()
    assert r["network"]["wifi_present"] == unknown()
    assert r["network"]["ethernet_present"] == unknown()


@pytest.mark.parametrize("marker", ["wireless", "phy80211"])
def test_wireless_marker_is_wifi_regardless_of_name(tree, context, marker):
    """Actual sysfs wireless markers classify as Wi-Fi even for an eth-like name."""
    parent = put(tree / "sys/devices/usb1/1-1/1-1:1.0")
    interface = put(parent / "net/eth0", type=1)
    put(interface / marker)
    link(interface / "device", parent)
    link(tree / "sys/class/net/eth0", interface)
    r = scan(context, tree)
    check(r)
    (adapter,) = r["network"]["adapters"]
    assert adapter["kind"] == detected("wifi", "sysfs:network")
    assert r["network"]["wifi_present"] == detected(True, "sysfs:network")


def test_virtual_topology(tree, context):
    device(tree, "nvme0n1", "virtual/nvme", 100000000)
    r = scan(context, tree)
    check(r)
    assert r["storage"]["devices"][0]["interface"] == unknown("unsupported")
