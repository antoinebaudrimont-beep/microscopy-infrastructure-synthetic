"""Fixed Stage 1 contracts and validation of the simulation parameters."""

import json
from math import isfinite
from pathlib import Path
from typing import Any

Row = dict[str, Any]
Tables = dict[str, list[Row]]
ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / "config/equipment_catalogue.json"

FACILITY = ("facility_id", "name", "city", "country", "focus", "html_layout")
WAVELENGTHS = ("excitation_nm", "excitation_ranges_nm", "sted_depletion_nm")
LIGHT = ("illumination_sources", *WAVELENGTHS, "laser_power_mw")
COLUMNS = {
    "facilities": FACILITY,
    "equipment_truth": (
        "equipment_id",
        "facility_id",
        "manufacturer",
        "model",
        "configuration_label",
        "primary_technology",
        "technology_tags",
        "technique_tags",
        "workflow_tags",
        *LIGHT,
        "camera_types",
        "other_detector_types",
        "objectives",
    ),
    "listing_truth": (
        "listing_id",
        "equipment_id",
        "facility_id",
        "listing_kind",
        "visible_instrument_label",
        "display_name",
        "technology_category",
    ),
    "reporting_truth": ("listing_id", "field", "status", "value_json"),
}
GROUPS = {
    "illumination": "illumination_sources",
    "wavelengths": WAVELENGTHS,
    "camera": "camera_types",
    "other_detector": "other_detector_types",
    "objectives": "objectives",
}
WEIGHTS = "primary_technology_weights"
RATES = "reporting_probability_if_applicable"
PAIRS = "minimum_distinct_same_model_pairs"
CROSS = "extra_cross_listings"
DUP = "extra_duplicate_listings"
COUNT = "instrument_count"


def read_json(path: Path) -> Row:
    return json.loads(path.read_text(encoding="utf-8"))


def validate(config: Row, catalogue: Row) -> None:
    if config["schema_version"] != 1 or sorted(config["reporting_statuses"]) != [
        "Explicitly no",
        "Not applicable",
        "Not reported",
        "Reported",
    ]:
        raise ValueError("Unsupported schema version or reporting statuses")
    facilities = config["facilities"]
    profiles = list(catalogue["profiles"].values())
    categories = {p["primary"] for p in profiles}
    secondary = {p["primary"] for p in profiles if p["secondary"]}
    for key in ("seed", "test_seed", "facility_count", COUNT):
        if type(config[key]) is not int:
            raise ValueError(f"{key} must be an integer")
    if len(facilities) != config["facility_count"] or not facilities:
        raise ValueError("Inconsistent facility_count")
    if len({f["facility_id"] for f in facilities}) != len(facilities):
        raise ValueError("Duplicate facility_id")
    for f in facilities:
        if any(not isinstance(f[k], str) or not f[k].strip() for k in FACILITY):
            raise ValueError("Empty or invalid facility metadata")
        for key in (COUNT, CROSS, DUP, PAIRS):
            if type(f[key]) is not int or f[key] < 0:
                raise ValueError(f"{key} must be a nonnegative integer")
        if (
            f[PAIRS] < 1
            or 2 * f[PAIRS] + f[CROSS] > f[COUNT]
            or f[DUP] + f[CROSS] > f[COUNT]
        ):
            raise ValueError(
                f"{f['facility_id']} cannot reserve distinct slots for quotas"
            )
        weights, rates = f[WEIGHTS], f[RATES]
        if set(weights) != categories or set(rates) != set(GROUPS):
            raise ValueError("Technology or reporting keys do not match the schema")
        for key, value in (weights | rates).items():
            if type(value) not in (int, float) or not isfinite(value) or value < 0:
                raise ValueError(f"Invalid parameter for {key}")
        if any(rate > 1 for rate in rates.values()):
            raise ValueError("Reporting probabilities must be in [0, 1]")
        if not 0 < sum(weights.values()) < float("inf"):
            raise ValueError(f"{f['facility_id']} needs positive finite total weight")
        if f[CROSS] and not any(weights[k] for k in secondary):
            raise ValueError(f"{f['facility_id']} has no supported cross-listings")
    if sum(f[COUNT] for f in facilities) != config[COUNT]:
        raise ValueError("Inconsistent instrument_count")
