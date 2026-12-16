"""Normalize display names, resolve stations, and integrate their evidence."""

import re
from collections import defaultdict

from .acquisition import Row
from .metadata import encode, extract, merge

BRANDS = (
    "Akoya Biosciences",
    "Miltenyi Biotec",
    "Zeiss",
    "Evident",
    "FEI",
    "Femtonics",
    "Leica",
    "Olympus",
)
ALIASES = {"Akoya Bio.": "Akoya Biosciences", "EVID.": "Evident", "ZEISS": "Zeiss"}
MAKER = "|".join(map(re.escape, (*BRANDS, *ALIASES)))
STATION = r"Station\s+(?P<number>\d+)"


def normalize(row: Row) -> Row:
    name = " ".join(row["display_name_raw"].split())
    match = re.fullmatch(rf"(?P<maker>{MAKER}) (?P<model>.+?)\s*\({STATION}\)", name)
    if not match:
        match = re.fullmatch(
            rf"{STATION}\s*[-–]\s*(?P<model>.+?) by (?P<maker>{MAKER})", name
        )
    if not match or not match["model"].strip():
        raise ValueError(
            f"{row['raw_id']}: unknown manufacturer or malformed name {name!r}"
        )
    maker = match["maker"]
    return {
        "raw_id": row["raw_id"],
        "facility_slug": row["facility_slug"],
        "station_label": f"Station {int(match['number']):02d}",
        "manufacturer": ALIASES.get(maker, maker),
        "model": match["model"].strip(),
        "technology_category": " ".join(row["category_raw"].split()),
    }


def integrate(raw: list[Row], fields: list[str]) -> dict[str, list[Row]]:
    normalized = [normalize(row) for row in raw]
    stations: dict[tuple[str, str], list[Row]] = defaultdict(list)
    for row in normalized:
        stations[row["facility_slug"], row["station_label"]].append(row)
    equipment, mapping, pairs = [], [], []
    observations = []
    by_field: dict[tuple[str, str], Row] = {}
    for row in raw:
        for obs in extract(row, fields):
            observations.append(obs)
            by_field[obs["raw_id"], obs["field"]] = obs
    integrated = []
    for i, ((slug, label), group) in enumerate(sorted(stations.items()), 1):
        names = {(r["manufacturer"], r["model"]) for r in group}
        if len(names) != 1:
            raise ValueError(f"conflicting names at {slug} {label}: {sorted(names)}")
        maker, model = names.pop()
        eid = f"INST-{i:04d}"
        tags = sorted({r["technology_category"] for r in group})
        equipment.append(
            {
                "equipment_id": eid,
                "facility_slug": slug,
                "station_label": label,
                "manufacturer": maker,
                "model": model,
                "technology_tags": encode(tags),
            }
        )
        pairs.extend({"equipment_id": eid, "technology": tag} for tag in tags)
        mapping.extend({"raw_id": r["raw_id"], "equipment_id": eid} for r in group)
        for field in fields:
            entries = [by_field[r["raw_id"], field] for r in group]
            integrated.append(merge(eid, field, entries))
    return {
        "normalized_listings": normalized,
        "equipment_mapping": sorted(mapping, key=lambda r: r["raw_id"]),
        "equipment": equipment,
        "technology_associations": pairs,
        "listing_metadata": observations,
        "equipment_metadata": integrated,
    }
