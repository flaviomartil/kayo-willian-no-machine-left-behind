"""Build a MachineReport exclusively from answers about the target computer."""

import platform
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal

from .collectors.common import description
from .model import FIELDS, empty_section, unknown
from .scan import COLLECTORS, VERSION

_BARE_NUMBER = re.compile(r"[0-9]{1,12}(?:[.,][0-9]{1,9})?")


class Cancelled(Exception):
    pass


def fact(value):
    return (
        unknown("not_provided")
        if value is None
        else {"source": "manual", "value": value}
    )


def item(section, key, identifier):
    required = FIELDS[section]["properties"][key]["items"]["required"]
    return {**{k: fact(None) for k in required}, "id": identifier}


def capacity(text):
    match = re.fullmatch(r"([0-9]{1,12}(?:[.,][0-9]{1,9})?)\s*([mgt]i?b)", text.lower())
    if not match:
        raise ValueError
    unit = match[2]
    scale = (1024 if "i" in unit else 1000) ** ("mgt".index(unit[0]) + 2)
    amount = Decimal(match[1].replace(",", ".")) * scale
    if not 1 <= amount < 2**64:
        raise ValueError
    return int(amount)


def count(text):
    if not re.fullmatch("[0-9]{1,3}", text) or int(text) > 256:
        raise ValueError
    return int(text)


def prompt(text):
    print(text, end=" ", file=sys.stderr, flush=True)
    value = input("").strip()
    if value.casefold() == "/q":
        raise Cancelled
    return value


def label(text):
    name = description(text)
    if len(name) > 80:
        raise ValueError
    return name


def ask_label(msg):
    while True:
        text = prompt(msg["label_prompt"])
        if not text:
            return None
        try:
            return label(text)
        except ValueError:
            print(msg["bad_answer"], file=sys.stderr)


class Form:
    def __init__(self, msg):
        self.msg = msg
        self.answers = {}
        self.rows = []

    def _select_unit(self, index=None):
        title = self.msg["q_unit"]
        parts = title.split("|")
        header = parts[0].split(" · ")[0]
        options = parts[1:]
        prompt_text = header
        if index is not None:
            prompt_text = (
                self.msg["disk_number"].format(number=index + 1) + " · " + prompt_text
            )
        for i, unit in enumerate(options, 1):
            prompt_text += f"  {i}) {unit}"
        while True:
            raw = prompt(prompt_text)
            if raw.isascii() and raw.isdecimal() and 1 <= int(raw) <= len(options):
                return options[int(raw) - 1]
            print(self.msg["bad_answer"], file=sys.stderr)

    def ask(self, key, parse=description, *, index=None):
        field = (key, index)
        title, *options = self.msg["q_" + key].split("|")
        question = title.split(" · ")[0]
        if index is not None:
            prefix = self.msg["disk_number"].format(number=index + 1)
            question = f"{prefix} · {question}"
            title = f"{prefix} · {title}"
        if options:
            title += "  " + "  ".join(f"{i}) {v}" for i, v in enumerate(options, 1))
        if field not in self.answers:
            while True:
                raw = prompt(title)
                try:
                    if raw.casefold() in (
                        "",
                        "?",
                        "não sei",
                        "nao sei",
                        "unknown",
                        "i don't know",
                    ):
                        value = None
                    elif isinstance(parse, tuple):
                        value = {str(i): v for i, v in enumerate(parse, 1)}[raw]
                    elif parse is capacity and _BARE_NUMBER.fullmatch(raw):
                        unit = self._select_unit(index)
                        raw = f"{raw}{unit}"
                        value = capacity(raw)
                    else:
                        value = parse(raw)
                    self.answers[field] = (value, raw)
                    break
                except (ValueError, KeyError):
                    print(self.msg["bad_answer"], file=sys.stderr)
        value, raw = self.answers[field]
        display = (
            self.msg["unknown_fact"]
            if value is None
            else value
            if isinstance(value, str)
            else raw
        )
        if isinstance(parse, tuple) and value is not None:
            display = options[int(raw) - 1]
        self.rows.append((field, question, display))
        return value

    def storage(self):
        total = self.ask("count", count)
        devices = []
        if total is None:
            return {"enumeration": "unknown", "devices": []}
        for i in range(total):
            disk = item("storage", "devices", f"disk{i}")
            disk["size_bytes"] = fact(self.ask("size", capacity, index=i))
            disk["media"] = fact(
                self.ask("media", ("solid_state", "rotational", "other"), index=i)
            )
            bus = self.ask(
                "interface",
                ("sata_or_ata", "nvme", "mmc", "sd", "usb", "other"),
                index=i,
            )
            disk["interface"] = fact(bus)
            disk["removable"] = fact(self.ask("location", (False, True), index=i))
            health = FIELDS["storage"]["properties"]["devices"]["items"]["properties"][
                "health"
            ]
            disk["health"] = {
                k: unknown(
                    "not_applicable"
                    if bus
                    and (
                        (bus in ("mmc", "sd") and not k.startswith("emmc"))
                        or (bus != "mmc" and k.startswith("emmc"))
                    )
                    else "not_provided"
                )
                for k in health["required"]
            }
            devices.append(disk)
        complete = self.ask("complete", (True, False))
        return {
            "enumeration": "complete" if complete else "partial",
            "devices": devices,
        }

    def build(self):
        self.rows = []
        r = {key: empty_section(key, "not_provided") for key in COLLECTORS}
        yes_no = (True, False)
        for key in ("vendor", "model"):
            r["machine"][key] = fact(self.ask(key))
        r["cpu"].update(
            model_name=fact(self.ask("cpu")),
            architecture=fact(self.ask("arch", ("x86", "arm", "riscv", "other"))),
            cpu_64bit_capable=fact(self.ask("bits", yes_no)),
        )
        r["memory"]["installed_bytes"] = fact(self.ask("installed", capacity))
        r["memory"]["usable_bytes"] = fact(self.ask("usable", capacity))
        r["storage"] = self.storage()
        boot = self.ask("boot", ("uefi", "bios"))
        r["firmware"]["boot_mode"] = fact(boot)
        if boot == "uefi":
            r["firmware"]["uefi_bitness"] = fact(self.ask("uefi", (32, 64)))
        battery = self.ask("battery", yes_no)
        r["battery"].update(
            present=fact(battery),
            enumeration="complete"
            if battery is False
            else "partial"
            if battery
            else "unknown",
        )
        for kind in ("ethernet", "wifi"):
            answer = self.ask(kind, yes_no)
            net = r["network"]
            net[kind + "_present"] = fact(answer)
            if answer is not None:
                net["enumeration"] = "partial"
            if answer:
                adapter = item("network", "adapters", f"net{len(net['adapters'])}")
                adapter["kind"] = fact(kind)
                net["adapters"].append(adapter)
        video = self.ask("video")
        if video:
            adapter = item("graphics", "adapters", "gpu0")
            adapter["model"] = fact(video)
            r["graphics"].update(enumeration="partial", adapters=[adapter])
        r["os"]["id"] = fact(self.ask("os"))
        return r

    def review(self):
        print(self.msg["intro"], file=sys.stderr)
        while True:
            sections = self.build()
            print(self.msg["review"], file=sys.stderr)
            for i, (_, question, answer) in enumerate(self.rows, 1):
                print(f"{i}. {question} — {answer}", file=sys.stderr)
            choice = prompt(self.msg["confirm"]).lower()
            if choice in ("s", "a"):
                return sections, choice == "a"
            if (
                choice.isascii()
                and choice.isdecimal()
                and len(choice) <= 4
                and 1 <= int(choice) <= len(self.rows)
            ):
                field = self.rows[int(choice) - 1][0]
                del self.answers[field]
                if field[0] == "boot":
                    self.answers.pop(("uefi", None), None)
                if field[0] == "count":
                    self.answers = {
                        k: v
                        for k, v in self.answers.items()
                        if k[1] is None and k[0] != "complete"
                    }
            else:
                print(self.msg["bad_answer"], file=sys.stderr)


def questionnaire(msg, name, form=None, *, ask_name=True):
    sections, evaluate = (form or Form(msg)).review()
    report = dict(
        sections,
        schema_version="0.1",
        mode="manual",
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        tool=dict(
            name="nmlb", version=VERSION, python_version=platform.python_version()
        ),
        collection={"collectors": []},
        privacy={
            "profile": "default",
            "excluded": FIELDS["privacy"]["properties"]["excluded"]["const"].copy(),
        },
    )
    if ask_name:
        name = name or ask_label(msg)
    if name:
        report["label"] = name
    return report, evaluate
