"""Offline replay. Join by input order, route without labels, then score."""

import hashlib
import json
from pathlib import Path

from benchmark.evaluate import field_counts, group, metrics
from benchmark.reference import fixtures, require
from benchmark.scoring import score_case
from benchmark.tables import Row, index, read, write

from .predict import Reply, assess
from .validation import FIELDS, Outcome


def normalize(case: Row, outcome: Outcome) -> list[Row]:
    # Only an explicit, schema-valid review earns review credit.
    status = outcome.validator
    disposition = status if status in ("accepted", "review") else "error"
    common = {
        "case_id": case["case_id"],
        "cohort": case["cohort"],
        "disposition": disposition,
        "error_class": status if disposition == "error" else "",
        "diagnostic": outcome.diagnostic,
    }
    empty = {"field": "", "status": "", "value_json": "", "evidence_text": ""}
    return [common | row for row in outcome.fields or (empty,)]


def route(rules: list[Row], ai: list[Row]) -> list[Row]:
    if (
        len(rules) == 5
        and {r["field"] for r in rules} == FIELDS
        and all(r["disposition"] == "accepted" for r in rules)
    ):
        return rules
    return ai


def verified_log(root: Path, config: dict, raw: Path) -> tuple[str, bytes]:
    """Check the exact bytes used for replay before routing or parsing labels."""
    run = raw.parent
    require(raw.name == "requests.jsonl", "unexpected cache path")
    manifest = (run / "run.json").read_bytes()
    fingerprint = hashlib.sha256(manifest).hexdigest()
    log = raw.read_bytes()
    receipt = json.loads((run / "cache.json").read_bytes())
    require(
        receipt
        == {
            "manifest_sha256": fingerprint,
            "requests_sha256": hashlib.sha256(log).hexdigest(),
        },
        "run manifest or cache changed",
    )
    meta = json.loads(manifest)
    settings = (root / "config/ai_benchmark.json").read_bytes()
    require(
        meta["run_id"] == run.name
        and meta["mode"] == "live"
        and meta["config_sha256"] == hashlib.sha256(settings).hexdigest()
        and json.loads(settings) == config
        and all(
            meta[key] == config[key]
            for key in (
                "backend",
                "model",
                "provider",
                "endpoint_sha256",
                "prompt_sha256",
            )
        )
        and meta["parameters"]
        == {
            "aliases": config.get("model_aliases", []),
            "model": config["model"],
            "timeout": config["request_timeout_seconds"],
            "hosted": config["backend"] == "http-hosted",
            **({"generation": config["generation"]} if "generation" in config else {}),
        },
        "run or deployment mismatch",
    )
    for key in ("input_csv", "gold_csv", "rule_predictions", "prompt_file"):
        path = config[key]
        expected = (
            config["prompt_sha256"]
            if key == "prompt_file"
            else config["frozen_sha256"][path]
        )
        require(
            hashlib.sha256((root / path).read_bytes()).hexdigest() == expected,
            f"source changed: {path}",
        )
    require(
        meta["input_sha256"] == config["frozen_sha256"][config["input_csv"]],
        "input mismatch",
    )
    bundle = run / "bundle"
    require(
        {
            str(p.relative_to(bundle)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in bundle.rglob("*")
            if p.is_file()
        }
        == meta["bundle_sha256"]
        and meta["bundle_sha256"]["prompt.txt"] == config["prompt_sha256"],
        "bundle changed",
    )
    return fingerprint, log


def replay(root: Path, config: dict, raw: Path, output: Path) -> None:
    fingerprint, log = verified_log(root, config, raw)
    cases = index(read(root / config["input_csv"]), "case_id")
    descriptions = json.loads((raw.parent / "bundle/descriptions.json").read_bytes())
    require(
        descriptions == [row["technical_text_raw"] for row in cases.values()],
        "case order changed",
    )
    rules = group(
        [
            r
            for r in read(root / config["rule_predictions"])
            if r["cohort"] != "baseline"
        ],
        "case_id",
    )
    require(rules.keys() == cases.keys() and len(cases) == 70, "rule case mismatch")
    methods: dict[str, list[Row]] = {"rule": [], "ai": [], "hybrid": []}
    fallback = 0
    for i, ((key, case), line) in enumerate(
        zip(cases.items(), log.splitlines(), strict=True)
    ):
        record = json.loads(line)
        require(record["index"] == i, "missing or reordered attempt")
        require(
            record["manifest_sha256"] == fingerprint
            and record["description_sha256"]
            == hashlib.sha256(descriptions[i].encode()).hexdigest(),
            "attempt provenance mismatch",
        )
        if not record["failure"]:
            require(
                record["reply"]["reported_model"]
                in (config["model"], *config.get("model_aliases", [])),
                "unauthorized cached identifier",
            )
        outcome = assess(
            Reply(**record["reply"]), case["technical_text_raw"], record["failure"]
        )
        ai = normalize(case, outcome)
        hybrid = route(rules[key], ai)
        fallback += int(hybrid is ai)
        methods["rule"].extend(rules[key])
        methods["ai"].extend(ai)
        methods["hybrid"].extend(hybrid)
    require(fallback == 30, "unexpected rule acceptance count")
    for name, rows in methods.items():
        folder = output / name
        folder.mkdir()
        write(folder / "predictions.csv", rows)

    # First label parsing. No prediction or routing decision follows this point.
    inputs, gold = fixtures(
        root,
        {
            "fixture_inputs": config["input_csv"],
            "fixture_gold": config["gold_csv"],
            "fields": config["fields"],
            "statuses": config["statuses"],
            "cohort_counts": config["cohort_counts"],
        },
    )
    references = group(gold, "case_id")
    for name in methods:
        score(output / name, inputs, references, config)


def score(
    folder: Path, inputs: list[Row], references: dict[str, list[Row]], config: dict
) -> None:
    predictions = group(read(folder / "predictions.csv"), "case_id")
    cases, fields = [], []
    for case in inputs:
        key = case["case_id"]
        result, rows = score_case(case, references[key], predictions[key])
        cases.append(result)
        fields.extend(rows)
    write(folder / "case_scores.csv", cases)
    write(folder / "field_scores.csv", fields)
    summary, details = [], []
    for cohort in (*config["cohort_counts"], "valid_fixtures"):
        names = (
            set(config["cohort_counts"]) - {"invalid"}
            if cohort == "valid_fixtures"
            else {cohort}
        )
        subset = [r for r in fields if r["cohort"] in names]
        summary.append(
            metrics(cohort, [r for r in cases if r["cohort"] in names], subset)
        )
        if cohort != "invalid":
            for field in config["fields"]:
                details.append(
                    {"cohort": cohort, "field": field}
                    | field_counts([r for r in subset if r["field"] == field])
                )
    write(folder / "cohort_metrics.csv", summary)
    write(folder / "field_metrics.csv", details)
