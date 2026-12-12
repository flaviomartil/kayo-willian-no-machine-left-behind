"""Bilingual rendering. Only catalog strings are used as format templates."""

import hashlib

from .render import clean

HEADER = "NMLB AssessmentReport 0.1"


def show(item, msg):
    fact = item["fact"]
    value = fact["value"]
    if value is None:
        value = msg["unknown_fact"]
    elif type(value) is bool:
        value = msg["yes" if value else "no"]
    source = fact["source"]
    detail = fact.get("via", fact.get("basis", fact.get("reason", "")))
    if source == "unknown":
        detail = msg["reason_" + detail]
    origin = msg[source] if source != "unknown" else ""
    return f"{item['path']} = {value} ({' · '.join(filter(None, [origin, detail]))})"


def render(report, msg, references, hardware=()):
    rules = report["rules"]
    lines = [
        HEADER,
        msg["title"],
        *hardware,
        msg["rules"].format(**rules, time=report["generated_at"]),
        msg[rules["clock_status"]],
        "SHA-256 " + report["input"]["sha256"],
        msg["limits"],
        msg["units"],
        msg["reuse_workloads"],
        msg["reuse_limits"],
        msg["reuse_outcomes"],
        msg["reuse_documented"],
        msg["reuse_heuristic"],
        msg["reuse_physical"],
    ]
    for group in ("findings", "profiles", "distributions"):
        lines.extend(["", msg[group].upper()])
        for item in report[group]:
            params = dict(item["params"])
            if "indicator" in params:
                params["indicator"] = {
                    "life_a": "A",
                    "life_b": "B",
                    "pre_eol": "pre-EOL",
                }[params["indicator"]]
            sentence = msg[item["message_key"]].format(**params)
            if group == "findings":
                severity = item["severity"]
                label = msg["severity_warning" if severity == "warning" else severity]
                lines.append(f"[{label}] {sentence}")
            else:
                if group == "profiles":
                    title = msg[item["id"]]
                else:
                    title = item["name"] + " " + item["image"]
                    if "mode" in item:
                        title += " · " + msg[item["mode"]]
                lines.append(title + " — " + msg[item["verdict"]])
                if "verified_at" in item:
                    lines.append("  " + msg["checked"].format(date=item["verified_at"]))
                    if item["clock_status"] != "trusted_for_rules":
                        lines.append("  " + msg[item["clock_status"]])
                if sentence != msg[item["verdict"]]:
                    lines.append("  " + sentence)
                if "minimum" in params:
                    lines.append("  " + msg["requirements"].format(**params))
                    lines.append(
                        "  "
                        + msg["ram_" + params["ram"]]
                        + " "
                        + msg["disk_" + params["disk"]]
                    )
                    if params["device"]:
                        lines.append("  " + msg["target"].format(**params))
                if item["missing_facts"]:
                    lines.append(
                        "  " + msg["pending"] + " · " + ", ".join(item["missing_facts"])
                    )
                if group == "profiles":
                    lines.extend("  " + msg[k] for k in item["checks"] if k in msg)
            basis = item["basis"]
            lines.append(
                "  " + msg[basis["type"]] + " " + basis.get("reference_id", "")
            )
            if group != "distributions":
                lines.extend("  " + show(e, msg) for e in item["evidence"])
    lines.extend(["", msg["references"].upper()])
    lines.extend(f"{key}  {url}" for key, url in sorted(references.items()))
    body = (
        "\n".join(
            clean(line) if not line.startswith("  ") else "  " + clean(line)
            for line in lines
        )
        + "\n"
    ).encode()
    return body + b"NMLB SHA-256 " + hashlib.sha256(body).hexdigest().encode() + b"\n"


def validate_text(data):
    body, _, checksum = data.rpartition(b"NMLB SHA-256 ")
    if (
        not body.startswith((HEADER + "\n").encode())
        or checksum != hashlib.sha256(body).hexdigest().encode() + b"\n"
    ):
        raise ValueError("Invalid text assessment")
    body.decode()
