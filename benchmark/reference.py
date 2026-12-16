"""Evaluator-only joins to fixture gold and frozen reporting truth."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from .scoring import compare
from .tables import Row, index, read


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def fixtures(root: Path, config: dict) -> tuple[list[Row], list[Row]]:
    inputs = index(read(root / config["fixture_inputs"]), "case_id")
    gold = read(root / config["fixture_gold"])
    counts = config["cohort_counts"]
    fields = config["fields"]
    require(
        Counter(r["cohort"] for r in inputs.values()) == counts, "fixture cohort sizes"
    )
    targets = Counter((r["cohort"], r["target_field"]) for r in inputs.values())
    require(
        targets
        == Counter(
            {(c, f): n // len(fields) for c, n in counts.items() for f in fields}
        ),
        "unbalanced targets",
    )
    pairs: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for row in inputs.values():
        if row["cohort"] != "invalid":
            pairs[row["base_case_id"]].append((row["cohort"], row["target_field"]))
    for base, group in pairs.items():
        require(
            sorted(c for c, _ in group) == sorted(counts.keys() - {"invalid"})
            and len({f for _, f in group}) == 1,
            f"unpaired {base}",
        )

    slots = {
        (key, f)
        for key, row in inputs.items()
        for f in ([row["target_field"]] if row["cohort"] == "invalid" else fields)
    }
    for row in gold:
        key = row["case_id"], row["field"]
        require(key in slots, f"unexpected or duplicate gold slot {key}")
        slots.remove(key)
        if inputs[key[0]]["cohort"] == "invalid":
            require(
                row["expected_disposition"] == "reject_or_review"
                and not row["status"]
                and not row["value_json"],
                f"invalid disposition gold {key}",
            )
        else:
            require(
                row["expected_disposition"] == "extract"
                and row["status"] in config["statuses"],
                f"invalid field gold {key}",
            )
    require(not slots, f"missing gold slots: {sorted(slots)}")
    return list(inputs.values()), gold


def baseline(root: Path, config: dict) -> tuple[list[Row], list[Row], Row]:
    source = root / config["baseline_input_dir"]
    truth = root / "data/ground_truth"
    raw = index(read(source / "raw_listings.csv"), "raw_id")
    mapping = index(read(source / "equipment_mapping.csv"), "raw_id")
    equipment = index(read(source / "equipment.csv"), "equipment_id")
    listings = index(read(truth / "listing_truth.csv"), "listing_id")
    originals = index(read(truth / "equipment_truth.csv"), "equipment_id")
    manifest = read(root / "data/website_truth/listing_locations.csv")
    locations = {(r["relative_path"], r["anchor"]): r for r in manifest}
    require(
        len(locations) == len(manifest) == len(raw) == config["baseline_listing_count"]
        and raw.keys() == mapping.keys(),
        "listing locator or mapping mismatch",
    )

    instruments: dict[str, str] = {}
    listing_ids: dict[str, str] = {}
    pairs = set()
    for rid, row in raw.items():
        link = locations.pop((row["source_path"], row["anchor"]))
        lid = link["listing_id"]
        listing = listings[lid]
        original = listing["equipment_id"]
        eid = mapping[rid]["equipment_id"]
        require(
            original == link["equipment_id"]
            and instruments.setdefault(original, eid) == eid,
            f"identity mismatch: {rid}",
        )
        require(
            row["category_raw"] == listing["technology_category"],
            f"category mismatch: {rid}",
        )
        pairs.add((eid, listing["technology_category"]))
        listing_ids[lid] = rid
    require(
        listing_ids.keys() == listings.keys() and len(listing_ids) == len(raw),
        "listing truth mismatch",
    )
    require(
        instruments.keys() == originals.keys()
        and set(instruments.values()) == equipment.keys()
        and len(equipment) == len(originals) == config["baseline_equipment_count"],
        "equipment mismatch",
    )
    associations = read(source / "technology_associations.csv")
    require(
        len(associations) == len(pairs) == config["baseline_technology_pairs"]
        and pairs == {(r["equipment_id"], r["technology"]) for r in associations},
        "visible pairs mismatch",
    )

    fields = config["fields"]
    slots = {(rid, f) for rid in raw for f in fields}
    evidence: dict[tuple[str, str], dict[str, Row]] = defaultdict(dict)
    gold = []
    for row in read(truth / "reporting_truth.csv"):
        rid = listing_ids[row["listing_id"]]
        field = row["field"]
        slots.remove((rid, field))
        require(
            row["status"] in config["statuses"], f"unknown truth status: {rid} {field}"
        )
        gold.append(row | {"case_id": rid})
        if row["status"] != "Not reported":
            evidence[mapping[rid]["equipment_id"], field][rid] = row
    require(
        not slots and len(gold) == config["baseline_field_count"],
        "reporting truth mismatch",
    )

    merged = read(source / "equipment_metadata.csv")
    remaining = {(eid, f) for eid in equipment for f in fields}
    matches = 0
    for row in merged:
        key = row["equipment_id"], row["field"]
        remaining.remove(key)
        group = evidence[key]
        require(
            json.loads(row["evidence_raw_ids"]) == sorted(group),
            f"equipment evidence mismatch: {key}",
        )
        expected = list(group.values()) or [
            {"field": key[1], "status": "Not reported", "value_json": ""}
        ]
        require(
            all(not compare(expected[0], other, "accepted") for other in expected[1:]),
            f"conflicting truth: {key}",
        )
        matches += int(not compare(expected[0], row, "accepted"))
    require(
        not remaining and len(merged) == config["baseline_equipment_field_count"],
        "integrated fields mismatch",
    )
    cases = [{"case_id": rid, "cohort": "baseline", "target_field": ""} for rid in raw]
    return (
        cases,
        gold,
        {
            "listings": str(len(raw)),
            "listing_fields": str(len(gold)),
            "instruments": str(len(equipment)),
            "visible_pairs": str(len(pairs)),
            "integrated_fields": str(len(merged)),
            "integrated_joint_matches": str(matches),
        },
    )
