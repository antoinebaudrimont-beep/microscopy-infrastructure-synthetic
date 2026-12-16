"""Reconcile saved predictions against expected cases, then summarize counts."""

from collections import Counter, defaultdict
from pathlib import Path

from .reference import baseline, fixtures, require
from .scoring import score_case
from .tables import Row, index, read, write


def group(rows: list[Row], key: str) -> dict[str, list[Row]]:
    result: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        result[row[key]].append(row)
    return result


def total(rows: list[Row], flag: str) -> int:
    return sum(int(r[flag]) for r in rows)


def rate(numerator: int, denominator: int) -> str:
    return str(numerator / denominator) if denominator else ""


def field_counts(rows: list[Row]) -> Row:
    expected = [r for r in rows if r["error_category"] != "extra_prediction"]
    targets = [r for r in expected if r["field"] == r["target_field"]]
    returned = total(expected, "returned")
    joint = total(expected, "joint_match")
    wrong_values = sum(
        r["gold_status"] == r["actual_status"] == "Reported" and r["joint_match"] == "0"
        for r in expected
    )
    return {
        "expected_fields": str(len(expected)),
        "status_matches": str(total(expected, "status_match")),
        "joint_matches": str(joint),
        "target_fields": str(len(targets)),
        "target_joint_matches": str(total(targets, "joint_match")),
        "returned_fields": str(returned),
        "conditional_joint_matches": str(joint),
        "wrong": str(returned - joint),
        "missing": str(len(expected) - returned),
        "extra": str(len(rows) - len(expected)),
        "unsupported_positive": str(
            sum(r["error_category"] == "unsupported_positive" for r in expected)
        ),
        "wrong_reported_value": str(wrong_values),
        "status_accuracy": rate(total(expected, "status_match"), len(expected)),
        "joint_accuracy": rate(joint, len(expected)),
        "target_joint_accuracy": rate(total(targets, "joint_match"), len(targets)),
        "conditional_joint_accuracy": rate(joint, returned),
    }


def metrics(name: str, cases: list[Row], rows: list[Row]) -> Row:
    invalid = name == "invalid"
    counts = field_counts(rows)
    return {
        "cohort": name,
        "cases": str(len(cases)),
        "covered_cases": "" if invalid else str(total(cases, "covered")),
        "exact_cases": "" if invalid else str(total(cases, "exact")),
        "failed_cases": "" if invalid else str(len(cases) - total(cases, "exact")),
        "coverage": "" if invalid else rate(total(cases, "covered"), len(cases)),
        "case_accuracy": "" if invalid else rate(total(cases, "exact"), len(cases)),
        "disposition_accuracy": rate(total(cases, "disposition_match"), len(cases))
        if invalid
        else "",
        "rejected": str(sum(r["disposition"] == "rejected" for r in cases)),
        "reviewed": str(sum(r["disposition"] == "review" for r in cases)),
        "disposition_matches": str(total(cases, "disposition_match"))
        if invalid
        else "",
        "accepted_invalid": str(sum(r["disposition"] == "accepted" for r in cases))
        if invalid
        else "",
        **({k: "" for k in counts} if invalid else counts),
    }


def summaries(output: Path, config: dict, cases: list[Row], scores: list[Row]) -> None:
    cohorts = group(cases, "cohort")
    outcomes = group(scores, "cohort")
    results, details = [], []
    for name in ("baseline", *config["cohort_counts"]):
        results.append(metrics(name, cohorts[name], outcomes[name]))
        if name != "invalid":
            by_field = group(outcomes[name], "field")
            for field in config["fields"]:
                details.append(
                    {"cohort": name, "field": field} | field_counts(by_field[field])
                )
    valid = set(config["cohort_counts"]) - {"invalid"}
    results.append(
        metrics(
            "valid_fixtures",
            [c for c in cases if c["cohort"] in valid],
            [s for s in scores if s["cohort"] in valid],
        )
    )
    write(output / "cohort_metrics.csv", results)
    write(output / "field_metrics.csv", details)

    counts = Counter(
        (unit, r["cohort"], r.get("field", r["target_field"]), r["error_category"])
        for unit, rows in (("case", cases), ("field", scores))
        for r in rows
        if r["error_category"]
    )
    taxonomy = [
        {
            "unit": unit,
            "cohort": name,
            "field": field,
            "error_category": error,
            "count": str(count),
        }
        for (unit, name, field, error), count in sorted(counts.items())
    ]
    write(
        output / "error_taxonomy.csv",
        taxonomy,
        ["unit", "cohort", "field", "error_category", "count"],
    )


def evaluate(root: Path, config: dict, output: Path) -> None:
    predictions = group(read(output / "predictions.csv"), "case_id")
    listings, truth, inventory = baseline(root, config)
    inputs, gold = fixtures(root, config)
    references = group(truth + gold, "case_id")
    cases = index(listings + inputs, "case_id")
    require(
        predictions.keys() == cases.keys() == references.keys(),
        "attempt IDs differ from inputs or gold",
    )
    results, scores = [], []
    for key, case in cases.items():
        rows = predictions[key]
        require(
            all(r["cohort"] == case["cohort"] for r in rows), f"cohort mismatch: {key}"
        )
        result, fields = score_case(case, references[key], rows)
        results.append(result)
        scores.extend(fields)
    write(output / "inventory_reconciliation.csv", [inventory])
    write(output / "case_scores.csv", results)
    write(output / "field_scores.csv", scores)
    summaries(output, config, results, scores)
