"""Verify two cached Stage 6 runs and export five-method tables and Figure 7 offline."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from ai_benchmark.evaluation import replay
from benchmark.evaluate import field_counts, group
from benchmark.reference import require
from benchmark.tables import Row, index, read, write
from src.visualization.charts import INK, SLATE, contrast, frame, plt

ROOT = Path(__file__).resolve().parent
PCC = ROOT / "docs/results/stage6/apple-pcc/tables"
KEY = "figure7_benchmark_comparison"
VALID = "valid_fixtures"
METHODS = ("Python", "Apple PCC", "Local Qwen4", "Python + PCC", "Python + Qwen4")
COHORTS = ("control", "format_variant", "unseen_wording", "invalid")


def verify(run: Path, model: str, base: dict) -> list[dict]:
    """Bind the archive to the experiment, then replay into a disposable destination."""
    root = run.parents[2]
    config = json.loads((root / "config/ai_benchmark.json").read_bytes())
    meta = json.loads((run / "run.json").read_bytes())
    if model == "Local Qwen4":
        profile = json.loads((ROOT / "config/qwen4_omlx.json").read_bytes())
        require(
            config == base | profile | {"allow_live_requests": True},
            "Qwen profile mismatch",
        )
        port = 8000
    else:
        require(
            (config["provider"], config["model"]) == ("apple-fm", "pcc"), "PCC mismatch"
        )
        port = 1976
    endpoint = f"http://127.0.0.1:{port}/v1/chat/completions"
    require(
        meta["approved_requests"] == 70
        and meta["endpoint_sha256"] == hashlib.sha256(endpoint.encode()).hexdigest()
        and meta["worker_sha256"]
        == hashlib.sha256((root / "ai_benchmark/worker.py").read_bytes()).hexdigest()
        and config["frozen_sha256"] == base["frozen_sha256"]
        and config["prompt_sha256"] == base["prompt_sha256"],
        "execution provenance mismatch",
    )
    for name, digest in (
        base["frozen_sha256"] | {base["prompt_file"]: base["prompt_sha256"]}
    ).items():
        require(
            hashlib.sha256((root / name).read_bytes()).hexdigest() == digest,
            f"changed input: {name}",
        )
    log = run / "requests.jsonl"
    with TemporaryDirectory() as temp:
        fresh = Path(temp)
        replay(root, config, log, fresh)
        files = {f.relative_to(fresh) for f in fresh.glob("*/*.csv")}
        require(
            len(files) == 15
            and files == {f.relative_to(run) for f in run.glob("*/*.csv")},
            "unexpected tables",
        )
        for file in files:
            require(
                (run / file).read_bytes() == (fresh / file).read_bytes(),
                f"replay mismatch: {file}",
            )
    records = [json.loads(line) for line in log.read_bytes().splitlines()]
    cases = read(run / "ai/case_scores.csv")
    require(len(records) == 70, "unexpected call count")
    for record, case in zip(records, cases, strict=True):
        reply = record["reply"]
        usage = reply["usage"]
        require(
            not record["failure"]
            and reply["finish"] == "stop"
            and reply["reported_model"] == meta["model"]
            and record["validator_disposition"]
            == (case["error_class"] or case["disposition"])
            and usage["total_tokens"]
            == usage["prompt_tokens"] + usage["completion_tokens"],
            "unexpected exchange, disposition or usage",
        )
    print(f"{model}: 70 recorded exchanges, 15/15 tables identical")
    return records


def resources(method: str, records: list[dict], rules: list[Row]) -> list[Row]:
    """Select fallback by rule disposition alone. Its observations overlap the total."""
    pairs = list(zip(records, rules, strict=True))
    subsets = {"all": records}
    for cohort in COHORTS:
        subsets[cohort] = [r for r, case in pairs if case["cohort"] == cohort]
    subsets["cached_fallback"] = [
        r for r, case in pairs if case["disposition"] != "accepted"
    ]
    result = []
    for subset, rows in subsets.items():
        seconds = [r["seconds"] for r in rows]
        counts = Counter(r["validator_disposition"] for r in rows)
        result.append(
            {
                "method": method,
                "subset": subset,
                "calls": str(len(rows)),
                "model_accepted": str(
                    sum(r["model_disposition"] == "accepted" for r in rows)
                ),
                "model_review": str(
                    sum(r["model_disposition"] == "review" for r in rows)
                ),
                "model_unknown": str(
                    sum(r["model_disposition"] == "unknown" for r in rows)
                ),
                **{
                    k: str(counts[k])
                    for k in (
                        "accepted",
                        "review",
                        "invalid_json",
                        "schema_error",
                        "ambiguous",
                    )
                },
                **{
                    k: str(sum(r["reply"]["usage"][k] for r in rows))
                    for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                },
                "sum_seconds": f"{sum(seconds):.6f}",
                "median_seconds": f"{median(seconds):.6f}",
                "min_seconds": f"{min(seconds):.6f}",
                "max_seconds": f"{max(seconds):.6f}",
            }
        )
    return result


def error_counts(method: str, cases: list[Row], fields: list[Row]) -> list[Row]:
    """Separate whole-case losses from errors within returned extractions."""
    counts: Counter[tuple[str, str, str, str]] = Counter()
    for case in cases:
        if case["exact"] == "1" or case["disposition_match"] == "1":
            continue
        category = (
            case["error_class"]
            if case["disposition"] == "error"
            else case["disposition"]
        )
        if category == "accepted":
            if case["cohort"] != "invalid":
                continue
            category = "accepted_invalid"
        detail = case["diagnostic"] if category == "schema_error" else ""
        counts[case["cohort"], "case", category, detail] += 1
    for field in fields:
        if field["returned"] == "1" and field["error_category"]:
            counts[
                field["cohort"], "field", field["error_category"], field["field"]
            ] += 1
    return [
        {
            "method": method,
            "cohort": cohort,
            "unit": unit,
            "category": category,
            "detail": detail,
            "count": str(n),
        }
        for (cohort, unit, category, detail), n in sorted(counts.items())
    ]


def paired_results(pcc: Path, qwen: Path) -> list[Row]:
    result = []
    for mode in ("ai", "hybrid"):
        left, right = [
            index(read(run / mode / "case_scores.csv"), "case_id")
            for run in (pcc, qwen)
        ]
        require(left.keys() == right.keys(), "different challenge cases")
        for metric in ("covered", "exact", "disposition_match"):
            pairs = Counter(
                (row[metric], right[key][metric])
                for key, row in left.items()
                if row[metric] != ""
            )
            result.append(
                {
                    "mode": mode,
                    "metric": metric,
                    "both": str(pairs["1", "1"]),
                    "pcc_only": str(pairs["1", "0"]),
                    "qwen_only": str(pairs["0", "1"]),
                    "neither": str(pairs["0", "0"]),
                }
            )
    return result


def compare(pcc: Path, qwen: Path) -> dict[str, list[Row]]:
    config = json.loads((ROOT / "config/ai_benchmark.json").read_bytes())
    rules = read(qwen / "rule/case_scores.csv")
    calls = []
    for name, run in zip(METHODS[1:3], (pcc, qwen), strict=True):
        calls.extend(resources(name, verify(run, name, config), rules))
    for file in (qwen / "rule").glob("*.csv"):
        require(
            file.read_bytes() == (pcc / "rule" / file.name).read_bytes(),
            "rule baseline changed",
        )
    summaries = list(PCC.glob("*/*_metrics.csv"))
    require(len(summaries) == 6, "missing approved PCC tables")
    for file in summaries:
        require(
            file.read_bytes() == (pcc / file.relative_to(PCC)).read_bytes(),
            "PCC summary changed",
        )
    scores, details, statuses, errors = [], [], [], []
    folders = (pcc / "rule", pcc / "ai", qwen / "ai", pcc / "hybrid", qwen / "hybrid")
    for name, folder in zip(METHODS, folders, strict=True):
        cases = read(folder / "case_scores.csv")
        fields = read(folder / "field_scores.csv")
        for row in read(folder / "cohort_metrics.csv"):
            subset = [
                c
                for c in cases
                if c["cohort"] == row["cohort"]
                or (row["cohort"] == VALID and c["cohort"] != "invalid")
            ]
            failures = sum(c["disposition"] == "error" for c in subset)
            scores.append({"method": name, **row, "validation_failures": str(failures)})
        details.extend(
            {"method": name, **row} for row in read(folder / "field_metrics.csv")
        )
        for status, rows in group(fields, "gold_status").items():
            statuses.append(
                {"method": name, "gold_status": status, **field_counts(rows)}
            )
        errors.extend(error_counts(name, cases, fields))
    return {
        "cohort_metrics": scores,
        "field_metrics": details,
        "status_metrics": statuses,
        "error_taxonomy": errors,
        "request_resources": calls,
        "paired_cases": paired_results(pcc, qwen),
    }


def draw(scores: list[Row], style: dict) -> Figure:
    by_method = {k: index(v, "cohort") for k, v in group(scores, "method").items()}
    fig = frame(
        style
        | {
            "figure_titles": {
                KEY: "Metadata extraction with Python, Apple PCC and local Qwen4"
            },
            "source_note": "Source: synthetic Stage 6 challenge. One live run per model. Both hybrids reuse cached predictions.",
        },
        KEY,
        "Extraction benchmark",
        7.6,
    )
    fig.text(0.045, 0.824, "A   Joint field accuracy", fontsize=14, weight="bold")
    fig.text(
        0.045,
        0.789,
        "Correct status and value / expected fields. The final column includes only returned fields.",
        fontsize=10.5,
        color=SLATE,
    )
    ax = fig.add_axes((0.187, 0.466, 0.768, 0.255))
    ax.set(xlim=(0, 6), ylim=(5, 0))
    ax.set_axis_off()
    for j, label in enumerate(
        (
            "Control",
            "Formatting",
            "Unseen wording",
            "All valid",
            "Target",
            "Returned only",
        )
    ):
        ax.text(
            j + 0.5, -0.23, label, va="bottom", ha="center", size=10.5, weight="bold"
        )
    for i, method in enumerate(METHODS):
        ax.text(-0.09, i + 0.5, method, ha="right", va="center", size=11)
        rows = by_method[method]
        valid = rows[VALID]
        cells = [
            (rows[k]["joint_matches"], rows[k]["expected_fields"])
            for k in (*COHORTS[:3], VALID)
        ]
        cells.extend(
            [
                (valid["target_joint_matches"], valid["target_fields"]),
                (valid["conditional_joint_matches"], valid["returned_fields"]),
            ]
        )
        for j, (n, total) in enumerate(cells):
            shade = mpl.colormaps["Blues"](0.045 + 0.81 * int(n) / int(total))
            ax.add_patch(Rectangle((j + 0.01, i + 0.025), 0.98, 0.95, facecolor=shade))
            ax.text(
                j + 0.5,
                i + 0.5,
                f"{n}/{total}",
                va="center",
                ha="center",
                size=11,
                color=contrast(shade),
                weight="bold" if j == 3 else "normal",
            )

    fig.text(0.045, 0.397, "B   Valid-case coverage", size=14, weight="bold")
    (count,) = {rows["invalid"]["cases"] for rows in by_method.values()}
    fig.text(
        0.536,
        0.397,
        f"C   Invalid-input dispositions (n = {count})",
        size=14,
        weight="bold",
    )
    green, orange = "#007D62", "#D55E00"
    for x, label, color in (
        (0.045, "Exact", green),
        (0.135, "Returned with errors", orange),
        (0.346, "Unavailable", "#E4EBF0"),
    ):
        fig.add_artist(
            Rectangle(
                (x, 0.348), 0.014, 0.018, transform=fig.transFigure, facecolor=color
            )
        )
        fig.text(x + 0.02, 0.349, label, size=10, color=SLATE)
    bars = fig.add_axes((0.187, 0.114, 0.314, 0.208))
    bars.set(xlim=(0, 1.26), ylim=(5, 0))
    bars.set_axis_off()
    invalid = fig.add_axes((0.68, 0.114, 0.275, 0.208))
    invalid.set(xlim=(0, 3), ylim=(5, 0))
    invalid.set_axis_off()
    for j, label in enumerate(
        ("Rejected\nor reviewed", "Validation\nfailure", "Accepted\ninvalid")
    ):
        invalid.text(j + 0.5, -0.22, label, va="bottom", ha="center", size=10)
    for i, method in enumerate(METHODS):
        rows = by_method[method]
        valid = rows[VALID]
        exact, covered, total = (
            int(valid[k]) for k in ("exact_cases", "covered_cases", "cases")
        )
        bars.text(-0.045, i + 0.5, method, ha="right", va="center", size=11)
        bars.barh(i + 0.5, 1, height=0.68, color="#E4EBF0")
        bars.barh(i + 0.5, exact / total, height=0.68, color=green)
        bars.barh(
            i + 0.5,
            (covered - exact) / total,
            left=exact / total,
            height=0.68,
            color=orange,
        )
        bars.text(
            exact / total - 0.034,
            i + 0.5,
            str(exact),
            ha="right",
            va="center",
            color="white",
            weight="bold",
            size=10,
        )
        bars.text(
            1.047, i + 0.5, f"{covered}/{total}", va="center", size=10.5, weight="bold"
        )
        row = rows["invalid"]
        counts = [
            int(row[k])
            for k in ("disposition_matches", "validation_failures", "accepted_invalid")
        ]
        require(sum(counts) == int(row["cases"]), "unclassified invalid case")
        invalid.text(-0.12, i + 0.5, method, va="center", ha="right", size=11)
        for j, n in enumerate(counts):
            shade = ("#D5EFE7", "#FBE6D7", "#F5DBE8")[j] if n else "#EEF2F5"
            invalid.add_patch(
                Rectangle((j + 0.015, i + 0.035), 0.97, 0.93, facecolor=shade)
            )
            invalid.text(
                j + 0.5,
                i + 0.5,
                str(n),
                size=11,
                weight="bold",
                ha="center",
                va="center",
            )
    return fig


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pcc-run", type=Path, required=True)
    cli.add_argument("--qwen-run", type=Path, required=True)
    cli.add_argument("--output-dir", type=Path, required=True)
    args = cli.parse_args()
    pcc, qwen, out = (
        p.resolve() for p in (args.pcc_run, args.qwen_run, args.output_dir)
    )
    if out.exists() or any(out.is_relative_to(r.parents[2]) for r in (qwen, pcc)):
        cli.error("choose a fresh output directory outside both execution copies")
    tables = compare(pcc, qwen)
    style = json.loads((ROOT / "config/visualization.json").read_bytes())
    with mpl.rc_context(
        {
            "font.family": style["font_family"],
            "text.color": INK,
            "pdf.fonttype": 42,
            "savefig.facecolor": "white",
        }
    ):
        fig = draw(tables["cohort_metrics"], style)
        try:
            out.mkdir(parents=True)
            (out / "tables").mkdir()
            (out / "figures").mkdir()
            for name, rows in tables.items():
                write(out / "tables" / f"{name}.csv", rows)
            for fmt in style["formats"]:
                metadata = {"CreationDate": None} if fmt == "pdf" else {}
                fig.savefig(
                    out / "figures" / f"{KEY}.{fmt}",
                    dpi=style["png_dpi"],
                    metadata=metadata,
                )
        finally:
            plt.close(fig)


if __name__ == "__main__":
    main()
