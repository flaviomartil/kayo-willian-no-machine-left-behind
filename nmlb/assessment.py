"""Boundary between untrusted machine reports, packaged data and the pure engine."""

import hashlib
import json
import math
import platform
from datetime import date
from importlib.resources import files

from .assess import evaluate
from .model import _check_depth, _matches, _unique, loads
from .scan import VERSION

SCHEMA = json.loads(files("nmlb").joinpath("assessment-0.1.schema.json").read_bytes())


def load_rules():
    folder = files("nmlb").joinpath("rules")

    def read(name):
        return json.loads(
            folder.joinpath(name + ".json").read_bytes(), object_pairs_hook=_unique
        )

    try:
        catalog = read("distributions")
    except FileNotFoundError:
        catalog = []
    return dict(
        **read("profiles"),
        distributions=catalog,
        references=read("references"),
    )


def assess(data, now, rules):
    return assess_with_machine(data, now, rules)[1]


def assess_with_machine(data, now, rules):
    machine = loads(data)
    return machine, evaluate(
        machine,
        sha256=hashlib.sha256(data).hexdigest(),
        now=now,
        tool=dict(
            name="nmlb", version=VERSION, python_version=platform.python_version()
        ),
        rules=rules,
    )


def validate_assessment(report, rules):
    if not _matches(report, SCHEMA, SCHEMA):
        raise ValueError("Invalid assessment")
    date.fromisoformat(report["rules"]["updated_at"])
    ids = {f["id"] for f in report["findings"]}
    if len(ids) != len(report["findings"]):
        raise ValueError("Repeated finding")
    for group in ("findings", "profiles", "distributions"):
        for row in report[group]:
            if (
                row["basis"].get("type") != "heuristic"
                and rules["references"].get(row["basis"]["reference_id"])
                != row["basis"]["url"]
            ):
                raise ValueError("Unknown reference")
            for evidence in row["evidence"]:
                value = evidence["fact"]["value"]
                if type(value) is float and not math.isfinite(value):
                    raise ValueError("Non-finite evidence")
            if not ids.issuperset(row.get("finding_ids", [])):
                raise ValueError("Unknown finding")
    distributions = report["distributions"]
    if len({d["id"] for d in distributions}) != len(distributions):
        raise ValueError("Repeated distribution")
    for d in distributions:
        date.fromisoformat(d["verified_at"])
        if d["support_end"]:
            date.fromisoformat(d["support_end"])
    if {p["id"] for p in report["profiles"]} != set(rules["profiles"]):
        raise ValueError("Invalid profile set")


def validate_previous(data, rules):
    _check_depth(data)
    try:
        report = json.loads(data.decode(), object_pairs_hook=_unique)
        validate_assessment(report, rules)
    except (RecursionError, OverflowError, TypeError, KeyError):
        raise ValueError("Invalid assessment") from None
