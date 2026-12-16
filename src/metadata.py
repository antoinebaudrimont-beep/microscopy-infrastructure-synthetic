"""Decode complete visible statements. Unsupported wording is an error."""

import json
import re
from decimal import Decimal

from .acquisition import Row

REPORTED, ABSENT, MISSING, INAPPLICABLE = (
    "Reported",
    "Explicitly no",
    "Not reported",
    "Not applicable",
)
LABELS = {
    "Illumination": "illumination",
    "Wavelengths": "wavelengths",
    "Optical camera": "camera",
    "Other detectors": "other_detector",
    "Objectives": "objectives",
}
PROSE = {
    "Light is supplied by": "illumination",
    "The wavelength settings are": "wavelengths",
    "The optical camera uses": "camera",
    "Additional detection uses": "other_detector",
    "The objective selection includes": "objectives",
}
NEGATIVES = {
    "No discrete or tunable fluorescence excitation or STED depletion wavelengths": "wavelengths",
    "No optical camera installed": "camera",
    "No additional detectors": "other_detector",
}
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
BANDS = {
    "Discrete excitation": "excitation_nm",
    "Continuous excitation tuning": "excitation_ranges_nm",
    "STED depletion": "sted_depletion_nm",
}
NUMBER = r"\d+(?:\.\d+)?"
UNIT = r"(?:nm|µm|μm)"


def encode(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def nm(value: str, unit: str) -> int:
    result = Decimal(value) * (1 if unit == "nm" else 1000)
    if result <= 0 or result != result.to_integral_value():
        raise ValueError(f"expected positive whole nanometres: {value} {unit}")
    return int(result)


def wavelengths(value: str) -> dict[str, list]:
    bands: dict[str, list] = {key: [] for key in BANDS.values()}
    for part in re.split(r"\s*[·;]\s*", value):
        match = re.fullmatch(r"(.+?)\s*[:=]\s*(.+)", part)
        if not match or match[1] not in BANDS:
            raise ValueError(f"unknown wavelength statement: {part}")
        key = BANDS[match[1]]
        for token in re.split(r"\s*[,/]\s*", match[2]):
            if key == "excitation_ranges_nm":
                interval = re.fullmatch(
                    rf"({NUMBER})\s*({UNIT})?\s*[-–]\s*({NUMBER})\s*({UNIT})", token
                )
                if not interval:
                    raise ValueError(f"invalid interval: {token}")
                lo = nm(interval[1], interval[2] or interval[4])
                hi = nm(interval[3], interval[4])
                if lo >= hi:
                    raise ValueError(f"invalid interval: {token}")
                bands[key].append([lo, hi])
            else:
                line = re.fullmatch(rf"({NUMBER})\s*({UNIT})", token)
                if not line:
                    raise ValueError(f"invalid wavelength: {token}")
                bands[key].append(nm(line[1], line[2]))
    return bands


def objective(token: str) -> dict:
    prefix = r"(\d+)\s*[x×]\s*"
    standard = re.fullmatch(prefix + rf"([a-z]+)\s*\(NA\s*=?\s*({NUMBER})\)", token)
    alternate = re.fullmatch(
        prefix + rf"[,/]\s*NA\s*=?\s*({NUMBER})\s*[,/]\s*([a-z]+)", token
    )
    if standard:
        mag, medium, na = standard.groups()
    elif alternate:
        mag, na, medium = alternate.groups()
    else:
        raise ValueError(f"invalid objective: {token}")
    if (
        medium not in {"air", "water", "oil", "glycerol", "silicone"}
        or int(mag) <= 0
        or float(na) <= 0
    ):
        raise ValueError(f"unsupported objective: {token}")
    return {
        "magnification": int(mag),
        "numerical_aperture": float(na),
        "immersion_medium": medium,
    }


def decode(field: str, value: str) -> tuple[str, str]:
    if NEGATIVES.get(value) == field:
        return ABSENT, ""
    if value == "Not applicable to electron microscopy" and field != "other_detector":
        return INAPPLICABLE, ""
    if field == "wavelengths":
        return REPORTED, encode(wavelengths(value))
    if field == "objectives":
        return REPORTED, encode([objective(t) for t in re.split(r"\s*\+\s*", value)])
    items = re.split(r"\s*[,/]\s*", value)
    items = ["sCMOS" if item == "s-CMOS" else item for item in items]
    if unknown := set(items) - COMPONENTS[field]:
        raise ValueError(f"unsupported {field}: {sorted(unknown)}")
    return REPORTED, encode(items)


def statements(content: str) -> list[tuple[str, str, str]]:
    if not content:
        return []
    # Labels and values are adjacent text nodes in definition lists and tables.
    # Prose sentences have full stops, including after explicit negatives.
    result = []
    prose = content.startswith(tuple(PROSE) + tuple(NEGATIVES))
    if prose:
        spans = re.split(r"(?<=\.)\s+", content)
    else:
        labels = "|".join(LABELS)
        spans = re.split(rf"\s+(?=(?:{labels})\b)", content)
    for span in spans:
        clean = " ".join(span.removesuffix(".").split())
        if prose and clean in NEGATIVES:
            result.append((NEGATIVES[clean], clean, span))
            continue
        for label, field in (PROSE if prose else LABELS).items():
            if match := re.fullmatch(
                re.escape(label) + r"(?:\s*[:—]\s*|\s+)(.+)", clean
            ):
                result.append((field, match[1], span))
                break
        else:
            raise ValueError(f"unknown statement: {span!r}")
    return result


def extract(row: Row, fields: list[str]) -> list[Row]:
    observed = {}
    try:
        for field, value, span in statements(row["technical_text_raw"]):
            if field in observed:
                raise ValueError(f"repeated field {field}")
            status, payload = decode(field, value)
            observed[field] = (status, payload, span)
    except ValueError as exc:
        raise ValueError(f"{row['raw_id']}: {exc}") from exc
    rows = []
    for field in fields:
        status, payload, span = observed.get(field, (MISSING, "", ""))
        rows.append(
            {
                "raw_id": row["raw_id"],
                "field": field,
                "status": status,
                "value_json": payload,
                "evidence_text": span,
            }
        )
    return rows


def merge(equipment_id: str, field: str, rows: list[Row]) -> Row:
    evidence = [r for r in rows if r["status"] != MISSING]
    ids = sorted(r["raw_id"] for r in evidence)
    outcomes = {(r["status"], r["value_json"]) for r in evidence}
    if len(outcomes) > 1:
        raise ValueError(
            f"{equipment_id}: conflicting {field} for {ids}: {sorted(outcomes)}"
        )
    status, value = next(iter(outcomes), (MISSING, ""))
    return {
        "equipment_id": equipment_id,
        "field": field,
        "status": status,
        "value_json": value,
        "evidence_raw_ids": encode(ids),
    }
