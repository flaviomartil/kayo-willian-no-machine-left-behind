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


def _matches(x, rule, schema=SCHEMA):
    def match(value, child):
        return _matches(value, child, schema)

    if "$ref" in rule:
        return match(x, schema["$defs"][rule["$ref"].split("/")[-1]])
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
        if any(not match(x[k], props[k]) for k in x.keys() & props.keys()):
            return False
    elif isinstance(x, list):
        if not rule.get("minItems", 0) <= len(x) <= rule.get("maxItems", len(x)):
            return False
        if "items" in rule and not all(match(v, rule["items"]) for v in x):
            return False
        if rule.get("uniqueItems") and len(
            {json.dumps(v, sort_keys=True) for v in x}
        ) != len(x):
            return False
        if "contains" in rule:
            count = sum(match(v, rule["contains"]) for v in x)
            if not 1 <= count <= rule.get("maxContains", len(x)):
                return False
    elif isinstance(x, str):
        if not rule.get("minLength", 0) <= len(x) <= rule.get("maxLength", 256):
            return False
        if "pattern" in rule and not re.search(rule["pattern"], x):
            return False
    elif type(x) in (int, float):
        if not rule.get("minimum", x) <= x <= rule.get("maximum", x):
            return False
    if "not" in rule and match(x, rule["not"]):
        return False
    if "if" in rule and match(x, rule["if"]) and not match(x, rule["then"]):
        return False
    if "anyOf" in rule and not any(match(x, r) for r in rule["anyOf"]):
        return False
    if "oneOf" in rule and sum(match(x, r) for r in rule["oneOf"]) != 1:
        return False
    return all(match(x, r) for r in rule.get("allOf", ()))


def _limits(value, depth=1):
    if depth > 32 or (isinstance(value, float) and not math.isfinite(value)):
        raise ValueError("Invalid JSON value")
    if isinstance(value, (list, dict)):
        if isinstance(value, list) and len(value) > 256:
            raise ValueError("Too many items")
        for item in value.values() if isinstance(value, dict) else value:
            _limits(item, depth + 1)


def walk_facts(value):
    if isinstance(value, dict):
        if "source" in value:
            yield value
        else:
            for child in value.values():
                yield from walk_facts(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_facts(child)


def collector_status(name, section, reason=None):
    facts = list(walk_facts(section))
    missing = [
        f["reason"]
        for f in facts
        if f["source"] == "unknown" and f["reason"] != "not_applicable"
    ]
    enumeration = section.get("enumeration")
    evidence = any(f["source"] != "unknown" for f in facts) or enumeration in (
        "partial",
        "complete",
    )
    status = (
        "failed"
        if not evidence
        else "partial"
        if missing or enumeration in ("partial", "unknown")
        else "ok"
    )
    record = dict(id=name, status=status)
    if status != "ok":
        record["reason"] = reason or next(
            (r for r in missing if r != "not_available"), "not_available"
        )
    return record


def _semantics(report):
    for record in report["collection"]["collectors"]:
        name = record["id"]
        section = report[name]
        status = record["status"]
        if status == "skipped":
            if section.get("enumeration", "unknown") != "unknown" or any(
                f["source"] != "unknown" for f in walk_facts(section)
            ):
                raise ValueError("Skipped collector returned data")
        elif status != collector_status(name, section)["status"]:
            raise ValueError("Contradictory collector status")
    ids = set()
    for section, key in (
        ("network", "adapters"),
        ("graphics", "adapters"),
        ("storage", "devices"),
        ("battery", "batteries"),
    ):
        for item in report[section][key]:
            if item["id"] in ids:
                raise ValueError("Duplicate device identifier")
            ids.add(item["id"])
    physical = report["cpu"]["physical_cores"]["value"]
    logical = report["cpu"]["logical_cores"]["value"]
    if physical and logical and physical > logical:
        raise ValueError("Inconsistent processor counts")


def validate(report):
    _limits(report)
    if not _matches(report, SCHEMA):
        raise ValueError("Invalid MachineReport")
    _semantics(report)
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
