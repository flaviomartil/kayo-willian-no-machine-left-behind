import re

from ..model import detected, unknown
from ..render import clean
from .linux import failure


def description(text):
    value = clean(text)
    if (
        not value
        or len(value) > 256
        or value.lower()
        in ("none", "unknown", "default string", "to be filled by o.e.m.")
    ):
        raise ValueError
    if re.search(
        r"/|(?:[0-9a-f]{2}[:-]){5}|[0-9a-f]{8}-[0-9a-f]{4}-|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b(?:serial|wwn|uuid|ssid|mac)\b",
        value,
        re.I,
    ):
        raise ValueError
    return value


def number(text):
    if not re.fullmatch("[0-9]{1,20}", text):
        raise ValueError
    return int(text)


def positive(text):
    value = number(text)
    if not value:
        raise ValueError
    return value


def attr(reader, path, via, parse=description):
    try:
        value = parse(reader.read(path).strip())
        return detected(value, via)
    except (OSError, ValueError, KeyError) as error:
        return unknown("parse_error" if isinstance(error, KeyError) else failure(error))


class Inventory:
    """Keep enumeration failures separate from missing optional attributes."""

    def __init__(self, reader):
        self.reader = reader
        self.sources = 0
        self.reason = None

    def missing(self, reason):
        if not self.reason or reason == "timeout":
            self.reason = reason

    def entries(self, path):
        try:
            entries = self.reader.entries(path)
            self.sources += 1
            return entries
        except (OSError, ValueError) as error:
            self.missing(failure(error))
            return []

    def result(self, items, key, **extra):
        if len(items) > 256:
            self.missing("unsupported")
        state = (
            "complete" if not self.reason else "partial" if self.sources else "unknown"
        )
        return {"enumeration": state, key: items[:256], **extra}, self.reason
