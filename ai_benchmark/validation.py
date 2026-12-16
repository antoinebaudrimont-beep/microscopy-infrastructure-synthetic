"""Validate the fixed response contract without extracting values from the input."""

import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, NoReturn

MAX_DIAGNOSTIC = 512
MAX_FIELD = 65536

COMPONENTS = {
    "illumination": {
        "Multichannel LED",
        "Fixed laser",
        "Depletion laser",
        "Tunable pulsed laser",
        "White LED",
    },
    "camera": {"sCMOS", "CMOS"},
    "other_detector": {
        "PMT",
        "Hybrid detector",
        "Non-descanned PMT",
        "Electron imaging sensor",
        "Secondary electron detector",
    },
}
FIELDS = {"wavelengths", "objectives", *COMPONENTS}
STATUSES = {"Reported", "Not reported", "Not applicable", "Explicitly no"}
BANDS = {"excitation_nm", "excitation_ranges_nm", "sted_depletion_nm"}
# Recognize statement headings only. Never decode their contents.
LABEL = re.compile(
    r"\b(?:Illumination|Wavelengths|Optical\s+camera|Other\s+detectors|Objectives)\b"
    r"|\b(?i:illumination|wavelengths|(?:optical\s+)?camera|other\s+detectors?|objectives)"
    r"(?=\s*[:=—–-])"
)


@dataclass(frozen=True)
class Outcome:
    model: str
    validator: str
    diagnostic: str
    fields: tuple[dict[str, str], ...] = ()


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def invalid_number(_: str) -> NoReturn:
    raise ValueError("nonfinite number")


def serialize(value: Any) -> str:
    """Preserve decimal precision for Stage 5, which parses numbers as Decimal."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list):
        return "[" + ",".join(map(serialize, value)) + "]"
    if isinstance(value, dict):
        return (
            "{"
            + ",".join(json.dumps(k) + ":" + serialize(v) for k, v in value.items())
            + "}"
        )
    return json.dumps(value)


def positive(value: Any, *, integer: bool = False) -> bool:
    return (
        type(value) is int or (not integer and isinstance(value, Decimal))
    ) and value > 0


def array(value: Any) -> list[Any]:
    require(isinstance(value, list), "expected array")
    require(len(value) <= 1024, "oversized array")
    for i, member in enumerate(value):
        require(member not in value[:i], "duplicate array member")
    return value


def reported(field: str, value: Any) -> None:
    require(bool(value), "empty reported value")
    if field == "wavelengths":
        require(isinstance(value, dict) and value.keys() == BANDS, "wavelength bands")
        for band, items in value.items():
            for item in array(items):
                if band == "excitation_ranges_nm":
                    require(
                        isinstance(item, list)
                        and len(item) == 2
                        and all(positive(n) for n in item)
                        and item[0] < item[1],
                        "invalid interval",
                    )
                else:
                    require(
                        positive(item, integer=True), "expected positive integer nm"
                    )
        require(any(value.values()), "empty wavelengths")
        return
    for item in array(value):
        if field == "objectives":
            require(
                isinstance(item, dict)
                and item.keys()
                == {"magnification", "numerical_aperture", "immersion_medium"}
                and positive(item["magnification"], integer=True)
                and positive(item["numerical_aperture"])
                and item["immersion_medium"]
                in ("air", "water", "oil", "glycerol", "silicone"),
                "invalid objective",
            )
        else:
            require(
                isinstance(item, str) and item in COMPONENTS[field], "unknown component"
            )


def accepted(fields: Any, text: str) -> tuple[dict[str, str], ...]:
    require(
        isinstance(fields, list) and len(fields) == len(FIELDS), "expected five fields"
    )
    pending = FIELDS.copy()
    rows = []
    for entry in fields:
        require(
            isinstance(entry, dict)
            and entry.keys() == {"field", "status", "value", "evidence"},
            "field keys",
        )
        field, status = entry["field"], entry["status"]
        require(
            isinstance(field, str) and field in pending, "unknown or duplicate field"
        )
        pending.remove(field)
        require(isinstance(status, str) and status in STATUSES, "unknown status")
        evidence, value = entry["evidence"], entry["value"]
        require(
            isinstance(evidence, str)
            and evidence in text
            and (
                evidence == "" if status == "Not reported" else bool(evidence.strip())
            ),
            "invalid evidence",
        )
        if status == "Reported":
            reported(field, value)
        else:
            require(value is None, "non-Reported value must be null")
        rows.append(
            {
                "field": field,
                "status": status,
                "value_json": "" if value is None else serialize(value),
                "evidence_text": evidence,
            }
        )
    require(all(len(r["value_json"]) <= MAX_FIELD for r in rows), "oversized field")
    return tuple(rows)


def validate(raw: str, text: str) -> Outcome:
    try:
        obj = json.loads(
            raw,
            object_pairs_hook=unique_keys,
            parse_float=Decimal,
            parse_constant=invalid_number,
        )
    except (ValueError, RecursionError, InvalidOperation):
        return Outcome("unknown", "invalid_json", "invalid JSON or duplicate key")
    if not isinstance(obj, dict):
        return Outcome("unknown", "schema_error", "expected JSON object")
    model = obj.get("disposition")
    if model not in ("accepted", "review", "rejected"):
        model = "unknown"
    try:
        require(obj.keys() == {"disposition", "reason", "fields"}, "response keys")
        reason = obj["reason"]
        if model == "review":
            require(
                isinstance(reason, str)
                and bool(reason.strip())
                and obj["fields"] == [],
                "invalid review",
            )
            if len(reason) > MAX_DIAGNOSTIC:
                return Outcome(model, "schema_error", "oversized review reason")
            require("\r" not in reason, "invalid review reason")
            reason.encode("utf-8")
            return Outcome(model, "review", reason)
        require(model == "accepted" and reason == "", "invalid disposition or reason")
        rows = accepted(obj["fields"], text)
    except (ValueError, RecursionError) as exc:
        return Outcome(model, "schema_error", str(exc)[:MAX_DIAGNOSTIC])
    labels = [
        " ".join(s.lower().split()).removeprefix("optical ").removesuffix("s")
        for s in LABEL.findall(text)
    ]
    if len(labels) != len(set(labels)):
        return Outcome(model, "ambiguous", "repeated statement label requires review")
    return Outcome(model, "accepted", "", rows)
