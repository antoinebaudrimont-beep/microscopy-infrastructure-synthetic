"""Input-only extraction. No evaluator, truth files or expected outcomes required."""

from pathlib import Path
from statistics import median
from time import perf_counter

from src.metadata import extract

from .tables import Row, read, write

Result = list[Row] | Exception


def parse(records: list[Row], fields: list[str]) -> list[Result]:
    results: list[Result] = []
    for record in records:
        try:
            results.append(extract(record, fields))
        except Exception as exc:  # noqa: BLE001 - preserve every per-case failure
            results.append(exc.with_traceback(None))
    return results


def predictions(cohort: str, records: list[Row], results: list[Result]) -> list[Row]:
    rows = []
    for record, result in zip(records, results, strict=True):
        error = isinstance(result, Exception)
        disposition = "accepted"
        if error:
            disposition = "rejected" if isinstance(result, ValueError) else "error"
        common = {
            "case_id": record["raw_id"],
            "cohort": cohort,
            "disposition": disposition,
            "error_class": type(result).__name__ if error else "",
            "diagnostic": str(result) if error else "",
        }
        # A fieldless marker preserves the attempt without inventing field outputs.
        returned: list[Row] = result if isinstance(result, list) else []
        for row in returned or [{}]:
            if row and row["raw_id"] != record["raw_id"]:
                raise ValueError("extractor returned an unrelated ID")
            rows.append(
                common
                | {
                    key: row.get(key, "")
                    for key in ("field", "status", "value_json", "evidence_text")
                }
            )
    return rows


def predict(
    raw: Path, fixtures: Path, fields: list[str], repeats: int, output: Path
) -> None:
    groups: dict[str, list[Row]] = {"baseline": []}
    for path, key in ((raw, "raw_id"), (fixtures, "case_id")):
        for row in read(path):
            groups.setdefault(row.get("cohort", "baseline"), []).append(
                {"raw_id": row[key], "technical_text_raw": row["technical_text_raw"]}
            )

    rows, timings, summaries = [], [], []
    for cohort, records in groups.items():
        first = parse(records, fields)
        durations = []
        for _ in range(repeats):
            start = perf_counter()
            result = parse(records, fields)
            durations.append(perf_counter() - start)
            del result
        rows.extend(predictions(cohort, records, first))
        info = {"cohort": cohort, "cases": str(len(records))}
        for repeat, duration in enumerate(durations, 1):
            timings.append(info | {"repeat": str(repeat), "seconds": str(duration)})
        elapsed = median(durations)
        summaries.append(
            info
            | {
                "median_seconds": str(elapsed),
                "records_per_second": str(len(records) / elapsed),
            }
        )
    write(output / "predictions.csv", rows)
    write(output / "timing_runs.csv", timings)
    write(output / "timing_summary.csv", summaries)
