"""Generate deterministic, local Stage 1 ground-truth CSVs."""

import argparse
import csv
import json
from pathlib import Path
from random import Random

from .sampling import coverage, sample_facility
from .schema import (
    CATALOGUE,
    COLUMNS,
    CROSS,
    DUP,
    FACILITY,
    GROUPS,
    RATES,
    ROOT,
    Row,
    Tables,
    read_json,
    validate,
)


def reports(equipment: Row, listing_id: str, rates: Row, rng: Random) -> list[Row]:
    rows: list[Row] = []
    for field, column in GROUPS.items():
        if isinstance(column, tuple):
            value = None
            if equipment[column[0]] is not None:
                value = {k: equipment[k] for k in column}
        else:
            value = equipment[column]
        if value is None:
            status = "Not applicable"
        elif rng.random() >= rates[field]:
            status = "Not reported"
        elif not (any(value.values()) if isinstance(value, dict) else value):
            status = "Explicitly no"
        else:
            status = "Reported"
        rows.append(
            {
                "listing_id": listing_id,
                "field": field,
                "status": status,
                "value_json": value if status == "Reported" else None,
            }
        )
    return rows


def add_listings(tables: Tables, facility: Row, items: list[Row], rng: Random) -> None:
    listings = tables["listing_truth"]
    available = range(len(items))
    cross = set(
        rng.sample(
            [i for i in available if len(items[i]["technology_tags"]) > 1],
            facility[CROSS],
        )
    )
    duplicates = set(
        rng.sample([i for i in available if i not in cross], facility[DUP])
    )
    stations = rng.sample(range(1, len(items) + 1), len(items))
    for i, item in enumerate(items):
        label = f"Station {stations[i]:02d}"
        maker, model = item["manufacturer"], item["model"]
        name = f"{maker} {model} ({label})"
        primary = item["primary_technology"]
        entries = [("primary", primary, name)]
        if i in cross:
            entries.append(
                ("cross_listing", rng.choice(item["technology_tags"][1:]), name)
            )
        if i in duplicates:
            entries.append(("duplicate", primary, f"{label} - {model} by {maker}"))
        for kind, category, display in entries:
            lid = f"L{len(listings) + 1:04d}"
            listings.append(
                {
                    "listing_id": lid,
                    "equipment_id": item["equipment_id"],
                    "facility_id": facility["facility_id"],
                    "listing_kind": kind,
                    "visible_instrument_label": label,
                    "display_name": display,
                    "technology_category": category,
                }
            )
            tables["reporting_truth"].extend(reports(item, lid, facility[RATES], rng))


def generate(config: Row, catalogue: Row, seed: int | None = None) -> Tables:
    validate(config, catalogue)
    rng = Random(config["seed"] if seed is None else seed)
    tables: Tables = {table: [] for table in COLUMNS}
    reserved = coverage(config["facilities"], rng)
    for facility in config["facilities"]:
        tables["facilities"].append({k: facility[k] for k in FACILITY})
        items = sample_facility(
            facility,
            reserved[facility["facility_id"]],
            catalogue,
            rng,
            len(tables["equipment_truth"]),
        )
        tables["equipment_truth"].extend(items)
        add_listings(tables, facility, items, rng)
    return tables


def write_csvs(tables: Tables, output: Path) -> None:
    output = output.resolve()
    for name in ("Project_1", "european-microscopy-analytics"):
        private = (ROOT.parent / name).resolve()
        if Path(str(output).casefold()).is_relative_to(str(private).casefold()):
            raise ValueError("Output inside a private repository is prohibited")
    for table in COLUMNS:
        path = output / f"{table}.csv"
        if path.is_symlink() or (
            path.exists() and (not path.is_file() or path.stat().st_nlink > 1)
        ):
            raise ValueError(f"Refusing unsafe output file {path.name}")
    output.mkdir(parents=True, exist_ok=True)
    for table, columns in COLUMNS.items():
        with (output / f"{table}.csv").open(
            "w", encoding="utf-8", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            for row in tables[table]:
                writer.writerow(
                    {
                        k: json.dumps(
                            v,
                            ensure_ascii=False,
                            separators=(",", ":"),
                            allow_nan=False,
                        )
                        if isinstance(v, (list, dict))
                        else v
                        for k, v in row.items()
                    }
                )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "config/generation.json")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    try:
        tables = generate(read_json(args.config), read_json(CATALOGUE), args.seed)
        write_csvs(tables, args.output_dir)
    except (ValueError, KeyError, TypeError, OSError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
