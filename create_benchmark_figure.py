"""Reproduce the Apple PCC comparison from a live archive and its saved replay, offline."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

import matplotlib as mpl
from matplotlib.figure import Figure

from ai_benchmark.evaluation import replay
from benchmark.tables import Row, index, read, write
from src.visualization.charts import INK, SLATE, frame, plt

ROOT = Path(__file__).resolve().parent
KEY = "figure6_pcc_benchmark"
METHODS = {"rule": "Python", "ai": "PCC-only", "hybrid": "Hybrid"}
COHORTS = {
    "control": "Control",
    "format_variant": "Formatting variant",
    "unseen_wording": "Unseen wording",
}


def verify(root: Path, run: Path, saved: Path) -> None:
    config = json.loads((root / "config/ai_benchmark.json").read_bytes())
    if (config["provider"], config["model"]) != ("apple-fm", "pcc"):
        raise ValueError("expected the Apple PCC experiment")
    with TemporaryDirectory() as temp:
        fresh = Path(temp)
        replay(root, config, run / "requests.jsonl", fresh)
        tables = {p.relative_to(fresh) for p in fresh.glob("*/*.csv")}
        for source in (run, saved):
            if len(tables) != 15 or tables != {
                p.relative_to(source) for p in source.glob("*/*.csv")
            }:
                raise ValueError(f"unexpected scoring tables in {source}")
            for name in tables:
                if (source / name).read_bytes() != (fresh / name).read_bytes():
                    raise ValueError(f"replay mismatch in {source / name}")


def summarize(run: Path, cases: dict[str, list[Row]]) -> list[Row]:
    """Count case failures once, and count individual errors only for returned fields."""
    attempts = [
        json.loads(line) for line in (run / "requests.jsonl").read_bytes().splitlines()
    ]
    fallback = [
        a
        for a, case in zip(attempts, cases["rule"], strict=True)
        if case["disposition"] != "accepted"
    ]
    for label, rows in (("PCC-only", attempts), ("Fallback subset", fallback)):
        times = [a["seconds"] for a in rows]
        print(
            f"{label}  {len(rows)} calls, {sum(times):.3f} s, median {median(times):.3f} s"
        )
        usage: Counter[str] = Counter()
        for attempt in rows:
            usage.update(attempt["reply"]["usage"])
        print("Tokens", dict(usage))
        outcomes = Counter(
            (a["model_disposition"], a["validator_disposition"]) for a in rows
        )
        print("Model and validator dispositions", dict(outcomes))

    errors: Counter[tuple[str, ...]] = Counter()
    for method, records in cases.items():
        for case in records:
            if case["error_category"] and case["error_category"] != "field_error":
                category = (
                    case["error_class"]
                    if case["disposition"] == "error"
                    else case["error_category"]
                )
                detail = case["diagnostic"] if category == "schema_error" else ""
                errors[method, case["cohort"], "case", category, detail] += 1
        fields = read(run / method / "field_scores.csv")
        for field in fields:
            if field["returned"] == "1" and field["error_category"]:
                errors[
                    method,
                    field["cohort"],
                    "field",
                    field["error_category"],
                    field["field"],
                ] += 1
        for status in sorted({f["gold_status"] for f in fields}):
            group = [f for f in fields if f["gold_status"] == status]
            print(
                method,
                status,
                sum(int(f["joint_match"]) for f in group),
                "/",
                len(group),
            )
    columns = ("method", "cohort", "unit", "category", "detail")
    return [
        dict(zip(columns, key, strict=True), count=str(n))
        for key, n in sorted(errors.items())
    ]


def draw(run: Path, cases: dict[str, list[Row]], style: dict) -> Figure:
    metrics = {
        m: index(read(run / m / "cohort_metrics.csv"), "cohort") for m in METHODS
    }
    date = json.loads((run / "run.json").read_bytes())["started_utc"][:10]
    style = style | {
        "figure_titles": {
            KEY: "Metadata extraction on synthetic microscopy descriptions"
        },
        "source_note": f"Source: Stage 6 challenge fixtures. One Apple PCC run on {date}. Hybrid reuses cached PCC responses.",
    }
    fig = frame(style, KEY, "Extraction benchmark", 6.7)
    colors = list(style["facility_colors"].values())[: len(METHODS)]

    def heading(x: float, y: float, title: str, caption: str) -> None:
        fig.text(x, y, title, size=14, weight="bold")
        fig.text(x, y - 0.039, caption, size=10.5, color=SLATE)

    def bars(left: float, bottom: float, numer: str, denom: str, cohort: str) -> None:
        ax = fig.add_axes((left + 0.084, bottom, 0.355, 0.137))
        ax.set_xlim(0, 1.28)
        ax.set_ylim(2.5, -0.5)
        ax.set_yticks(range(len(METHODS)), list(METHODS.values()))
        ax.tick_params(length=0, pad=9, labelsize=10.5)
        ax.set_xticks([])
        ax.spines[:].set_visible(False)
        for i, method in enumerate(METHODS):
            row = metrics[method][cohort]
            n, total = int(row[numer]), int(row[denom])
            ax.barh(i, 1, height=0.56, color="#EEF2F5")
            ax.barh(i, n / total, height=0.56, color=colors[i])
            label = f"{n / total:.0%}" if numer == "joint_matches" else f"{n}/{total}"
            ax.text(1.05, i, label, va="center", size=11, weight="bold")

    totals = {metrics[m][c]["expected_fields"] for m in METHODS for c in COHORTS}
    (total,) = totals
    heading(
        0.045,
        0.79,
        "A   Joint field accuracy",
        f"Status and value matches across {total} fields per cohort",
    )
    for i, (cohort, label) in enumerate(COHORTS.items()):
        y = 0.69 - 0.207 * i
        fig.text(0.045, y, label, size=11, weight="bold")
        bars(0.045, y - 0.151, "joint_matches", "expected_fields", cohort)
    heading(
        0.525, 0.79, "B   Valid-case coverage", "Cases with all five fields returned"
    )
    bars(0.525, 0.58, "covered_cases", "cases", "valid_fixtures")

    (invalid,) = {metrics[m]["invalid"]["cases"] for m in METHODS}
    heading(
        0.525,
        0.505,
        "C   Invalid-input dispositions",
        f"Counts across {invalid} invalid inputs per method",
    )
    ax = fig.add_axes((0.609, 0.127, 0.343, 0.228))
    ax.set_xlim(0, 3)
    ax.set_ylim(3, 0)
    ax.set_axis_off()
    for j, title in enumerate(
        ("Correct rejection\nor review", "Validation\nfailure", "Accepted\ninvalid")
    ):
        ax.text(j + 0.5, -0.18, title, va="bottom", ha="center", size=10)
    for i, (method, label) in enumerate(METHODS.items()):
        row = metrics[method]["invalid"]
        failures = sum(
            c["cohort"] == "invalid"
            and c["error_class"] in {"schema_error", "ambiguous"}
            for c in cases[method]
        )
        counts = (
            int(row["disposition_matches"]),
            failures,
            int(row["accepted_invalid"]),
        )
        if sum(counts) != int(invalid):
            raise ValueError("unclassified invalid outcome")
        ax.text(-0.09, i + 0.5, label, va="center", ha="right", size=10.5)
        for j, n in enumerate(counts):
            shade = ("#D5EFE7", "#FBE6D7", "#F5DBE8")[j] if n else "#EEF2F5"
            ax.barh(i + 0.5, 0.98, left=j + 0.01, height=0.93, color=shade)
            ax.text(
                j + 0.5,
                i + 0.5,
                str(n),
                va="center",
                ha="center",
                size=12,
                weight="bold",
            )
    return fig


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--replay-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    run, saved, output = (
        p.resolve() for p in (args.run_dir, args.replay_dir, args.output_dir)
    )
    if run.parent.name != "stage6" or run.parent.parent.name != "build":
        parser.error("expected a run under the execution copy's build/stage6")
    root = run.parents[2]
    if output.exists() or output.is_relative_to(root) or output.is_relative_to(saved):
        parser.error("choose a fresh output directory outside both sources")
    verify(root, run, saved)
    cases = {m: read(run / m / "case_scores.csv") for m in METHODS}
    errors = summarize(run, cases)
    style = json.loads((ROOT / "config/visualization.json").read_bytes())
    with mpl.rc_context(
        {
            "font.family": style["font_family"],
            "text.color": INK,
            "ytick.color": INK,
            "pdf.fonttype": 42,
            "axes.grid": False,
            "savefig.facecolor": "white",
        }
    ):
        fig = draw(run, cases, style)
        try:
            output.mkdir(parents=True)
            write(output / "error_taxonomy.csv", errors)
            for fmt in style["formats"]:
                metadata = {"CreationDate": None} if fmt == "pdf" else {}
                fig.savefig(
                    output / f"{KEY}.{fmt}", dpi=style["png_dpi"], metadata=metadata
                )
        finally:
            plt.close(fig)


if __name__ == "__main__":
    main()
