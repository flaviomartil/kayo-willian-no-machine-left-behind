"""MachineReport 0.1. Only interpret the keywords in the bundled schema."""

import json
import math
import re
from importlib.resources import files
from typing import NotRequired, TypedDict

LIMIT = 2 * 1024 * 1024
SCHEMA = json.loads(files("nmlb").joinpath("machine-0.1.schema.json").read_bytes())
FIELDS = SCHEMA["properties"]


class Fact(TypedDict):
    source: str
    value: str | int | float | bool | None
    reason: NotRequired[str]
    via: NotRequired[str]
    basis: NotRequired[str]
    note: NotRequired[str]


def unknown(reason: str = "not_available") -> Fact:
    return {"source": "unknown", "value": None, "reason": reason}


def detected(value, via: str) -> Fact:
    return {"source": "detected", "value": value, "via": via}


def empty_section(name, reason="unsupported"):
    schema = FIELDS[name]
    result = {}
    for field in schema["required"]:
        if field == "enumeration":
            result[field] = "unknown"
        elif schema["properties"][field].get("type") == "array":
            result[field] = []
        else:
            result[field] = unknown(reason)
    return result


def _equal(a, b):
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def _matches(x, rule):
    if "$ref" in rule:
        return _matches(x, SCHEMA["$defs"][rule["$ref"].split("/")[-1]])
    kind = rule.get("type")
    if kind == "integer":
        if type(x) is not int and not (type(x) is float and x.is_integer()):
            return False
    elif (
        kind
        and type(x)
        not in {
            "string": (str,),
            "number": (int, float),
            "boolean": (bool,),
            "array": (list,),
            "object": (dict,),
        }[kind]
    ):
        return False
    if "const" in rule and not _equal(x, rule["const"]):
        return False
    if "enum" in rule and not any(_equal(x, v) for v in rule["enum"]):
        return False
    if isinstance(x, dict):
        props = rule.get("properties", {})
        if not x.keys() >= set(rule.get("required", ())):
            return False
        if rule.get("additionalProperties") is False and x.keys() - props.keys():
            return False
        if any(not _matches(x[k], props[k]) for k in x.keys() & props.keys()):
            return False
    elif isinstance(x, list):
        if len(x) > rule.get("maxItems", 256):
            return False
        if "items" in rule and not all(_matches(v, rule["items"]) for v in x):
            return False
        if "contains" in rule and not any(_matches(v, rule["contains"]) for v in x):
            return False
    elif isinstance(x, str):
        if not rule.get("minLength", 0) <= len(x) <= rule.get("maxLength", 256):
            return False
        if "pattern" in rule and not re.search(rule["pattern"], x):
            return False
    elif type(x) in (int, float):
        if not rule.get("minimum", x) <= x <= rule.get("maximum", x):
            return False
    if "not" in rule and _matches(x, rule["not"]):
        return False
    if "if" in rule and _matches(x, rule["if"]) and not _matches(x, rule["then"]):
        return False
    if "anyOf" in rule and not any(_matches(x, r) for r in rule["anyOf"]):
        return False
    if "oneOf" in rule and sum(_matches(x, r) for r in rule["oneOf"]) != 1:
        return False
    return all(_matches(x, r) for r in rule.get("allOf", ()))


def _limits(value, depth=1):
    if depth > 32 or (isinstance(value, float) and not math.isfinite(value)):
        raise ValueError("Invalid JSON value")
    if isinstance(value, (list, dict)):
        if isinstance(value, list) and len(value) > 256:
            raise ValueError("Too many items")
        for item in value.values() if isinstance(value, dict) else value:
            _limits(item, depth + 1)


def validate(report):
    _limits(report)
    if not _matches(report, SCHEMA):
        raise ValueError("Invalid MachineReport")
    for item in report["battery"]["batteries"]:
        percent = item["retention_percent"]["value"]
        if percent is not None:
            full = item["full_capacity"]["value"]
            design = item["design_capacity"]["value"]
            if full * 2 > design * 3 or not math.isclose(percent, full / design * 100):
                raise ValueError("Invalid retention")


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate keys")
    return result


def _check_depth(data):
    # Bound nesting before json.loads allocates nested containers.
    quoted = escaped = False
    depth = 0
    for byte in data:
        if escaped:
            escaped = False
        elif quoted and byte == 92:
            escaped = True
        elif byte == 34:
            quoted = not quoted
        elif not quoted:
            if byte in b"[{":
                depth += 1
                if depth > 32:
                    raise ValueError("Excessive nesting")
            elif byte in b"]}":
                depth -= 1


def loads(data: bytes):
    if len(data) > LIMIT:
        raise ValueError("Report too large")
    _check_depth(data)
    try:
        report = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        validate(report)
    except RecursionError:
        raise ValueError("Excessive nesting") from None
    return report


def dumps(report):
    validate(report)
    data = (
        json.dumps(
            report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False
        )
        + "\n"
    ).encode()
    if len(data) > LIMIT:
        raise ValueError("Report too large")
    return data
