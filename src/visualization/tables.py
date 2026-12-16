"""Validate the four analytical relations and build complete plotting grids."""

import csv
import json
from collections import Counter
from pathlib import Path
from typing import NamedTuple

Row = dict[str, str]
Sources = dict[str, list[Row]]
SOURCES = ("facilities", "equipment", "technology_associations", "equipment_metadata")
STATUSES = ("Reported", "Explicitly no", "Not reported", "Not applicable")


class Facility(NamedTuple):
    facility_slug: str
    name: str
    city: str
    country: str
    equipment_count: int
    latitude: float
    longitude: float


class Technology(NamedTuple):
    facility_slug: str
    technology: str
    equipment_count: int
    facility_equipment_count: int
    representation_pct: float


class Manufacturer(NamedTuple):
    facility_slug: str
    manufacturer: str
    equipment_count: int
    facility_equipment_count: int
    share_pct: float


class Metadata(NamedTuple):
    facility_slug: str
    field: str
    equipment_count: int
    reported_count: int
    explicitly_no_count: int
    not_reported_count: int
    not_applicable_count: int
    applicable_count: int
    documented_count: int
    documentation_pct: float | None


class Tables(NamedTuple):
    facility_counts: list[Facility]
    technology_by_facility: list[Technology]
    manufacturer_by_facility: list[Manufacturer]
    metadata_by_facility: list[Metadata]

    def write(self, directory: Path) -> None:
        directory.mkdir()
        for name, rows in self._asdict().items():
            with (directory / f"{name}.csv").open(
                "x", encoding="utf-8", newline=""
            ) as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(rows[0]._fields)
                writer.writerows(rows)


def read_sources(folder: Path) -> Sources:
    result: Sources = {}
    for name in SOURCES:
        with (folder / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
            result[name] = list(csv.DictReader(stream, strict=True))
    return result


def unique(rows: list[Row], *keys: str) -> set[tuple[str, ...]]:
    seen = set()
    for row in rows:
        key = tuple(row[k] for k in keys)
        if key in seen or not all(v.strip() for v in key):
            raise ValueError(f"duplicate or empty {keys}: {key}")
        seen.add(key)
    return seen


def validate(data: Sources, config: dict) -> None:
    order = config["facility_order"]
    fields = config["field_order"]
    if tuple(config["statuses"]) != STATUSES or len(set(fields)) != len(fields):
        raise ValueError("invalid statuses or field order")
    sites = unique(data["facilities"], "facility_slug")
    if len(order) != len(sites) or sites != {(s,) for s in order}:
        raise ValueError("facility keys disagree with configuration")
    equipment = data["equipment"]
    unique(equipment, "equipment_id")
    unique(equipment, "facility_slug", "station_label")
    if {r["facility_slug"] for r in equipment} != set(order):
        raise ValueError("unknown or unrepresented facility")
    tags: set[tuple[str, str]] = set()
    for row in equipment:
        categories = json.loads(row["technology_tags"])
        if (
            not row["manufacturer"].strip()
            or not isinstance(categories, list)
            or not categories
            or categories != sorted(set(categories))
        ):
            raise ValueError(
                f"invalid manufacturer or categories: {row['equipment_id']}"
            )
        tags.update((row["equipment_id"], name) for name in categories)
    if unique(data["technology_associations"], "equipment_id", "technology") != tags:
        raise ValueError("visible associations disagree with equipment")
    metadata = data["equipment_metadata"]
    pairs = unique(metadata, "equipment_id", "field")
    if pairs != {(r["equipment_id"], f) for r in equipment for f in fields}:
        raise ValueError("invalid or missing equipment/field pair")
    if any(row["status"] not in STATUSES for row in metadata):
        raise ValueError("unknown documentation status")


def ranked(counts: Counter[tuple[str, str]]) -> list[str]:
    totals: Counter[str] = Counter()
    for (_, label), n in counts.items():
        totals[label] += n
    return sorted(totals, key=lambda label: (-totals[label], label))


def aggregate(data: Sources, config: dict) -> Tables:
    validate(data, config)
    sites = {r["facility_slug"]: r for r in data["facilities"]}
    owners = {r["equipment_id"]: r["facility_slug"] for r in data["equipment"]}
    sizes = Counter(owners.values())
    technologies = Counter(
        (owners[r["equipment_id"]], r["technology"])
        for r in data["technology_associations"]
    )
    makers = Counter((r["facility_slug"], r["manufacturer"]) for r in data["equipment"])
    statuses = Counter(
        (owners[r["equipment_id"]], r["field"], r["status"])
        for r in data["equipment_metadata"]
    )
    result = Tables([], [], [], [])
    tech_order, maker_order = ranked(technologies), ranked(makers)
    for slug in config["facility_order"]:
        site = sites[slug]
        n = sizes[slug]
        center = config["map_city_centers"][slug]
        result.facility_counts.append(
            Facility(
                slug,
                site["name"],
                site["city"],
                site["country"],
                n,
                center["latitude"],
                center["longitude"],
            )
        )
        for tech in tech_order:
            count = technologies[slug, tech]
            result.technology_by_facility.append(
                Technology(slug, tech, count, n, 100 * count / n)
            )
        for maker in maker_order:
            count = makers[slug, maker]
            result.manufacturer_by_facility.append(
                Manufacturer(slug, maker, count, n, 100 * count / n)
            )
        for field in config["field_order"]:
            yes, no, missing, na = (statuses[slug, field, s] for s in STATUSES)
            applicable = n - na
            documented = yes + no
            pct = 100 * documented / applicable if applicable else None
            result.metadata_by_facility.append(
                Metadata(
                    slug, field, n, yes, no, missing, na, applicable, documented, pct
                )
            )
    return result
