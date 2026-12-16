"""Integrity, prediction isolation and end-to-end denominator checks."""

import json
import shutil
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from benchmark.evaluate import evaluate, group
from benchmark.predict import predict
from benchmark.reference import fixtures
from benchmark.tables import index, read
from run_benchmark import ROOT, snapshot, verify

CONFIG = json.loads((ROOT / "config/benchmark.json").read_text(encoding="utf-8"))
SOURCE = ROOT / CONFIG["baseline_input_dir"] / "raw_listings.csv"
INPUTS = ROOT / CONFIG["fixture_inputs"]

ISOLATED = """
import json,sys
from pathlib import Path
root = Path.cwd()
original = Path(sys.argv[1])
def guard(event,args):
    if event.startswith("socket."):
        raise AssertionError(event)
    if event == "open" and isinstance(args[0],str):
        path = Path(args[0]).resolve()
        if path.is_relative_to(original) or path.name == "metadata_gold.csv":
            raise AssertionError(path)
sys.addaudithook(guard)
sys.path.insert(0,str(root))
from benchmark import predict
fields = json.loads(sys.argv[2])
extract = predict.extract
calls = 0
def checked(row, requested):
    global calls
    assert set(row) == {"raw_id","technical_text_raw"} and requested == fields
    calls += 1
    return extract(row,requested)
predict.extract = checked
predict.predict(Path("raw_listings.csv"),Path("metadata_inputs.csv"),fields,5,root)
assert calls == 316 * 6
"""


class Acceptance(unittest.TestCase):
    def test_hashes_and_gold(self) -> None:
        hashes = snapshot()
        verify(CONFIG, hashes)
        for key in ("fixture_gold", "fixture_inputs"):
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                verify(CONFIG, hashes | {CONFIG[key]: "changed"})
        cases, gold = fixtures(ROOT, CONFIG)
        self.assertEqual(len(cases), 70)
        self.assertEqual(
            Counter(r["expected_disposition"] for r in gold),
            {"extract": 300, "reject_or_review": 10},
        )
        self.assertEqual(
            {r["status"] for r in gold if r["status"]}, set(CONFIG["statuses"])
        )

    def test_input_only(self) -> None:
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for name in (
                "src/__init__.py",
                "src/acquisition.py",
                "src/transport.py",
                "src/metadata.py",
                "benchmark/__init__.py",
                "benchmark/predict.py",
                "benchmark/tables.py",
            ):
                (root / name).parent.mkdir(exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)
            for path in (SOURCE, INPUTS):
                shutil.copyfile(path, root / path.name)
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-c",
                    ISOLATED,
                    str(ROOT),
                    json.dumps(CONFIG["fields"]),
                ],
                cwd=root,
                check=True,
                timeout=60,
            )
            rows = read(root / "predictions.csv")
            self.assertEqual(
                set(rows[0]),
                {
                    "case_id",
                    "cohort",
                    "field",
                    "status",
                    "value_json",
                    "evidence_text",
                    "disposition",
                    "error_class",
                    "diagnostic",
                },
            )
            expected = {r["case_id"] for r in read(INPUTS)} | {
                r["raw_id"] for r in read(SOURCE)
            }
            self.assertEqual({r["case_id"] for r in rows}, expected)
            self.assertFalse(any(r["disposition"] == "error" for r in rows))
            for row in rows:
                if row["disposition"] == "rejected":
                    self.assertTrue(row["error_class"] and row["diagnostic"])
                    self.assertFalse(row["field"] or row["status"] or row["value_json"])

    def test_reconciliation_and_timing(self) -> None:
        with TemporaryDirectory() as temp:
            output = Path(temp)
            predict(
                SOURCE, INPUTS, CONFIG["fields"], CONFIG["timing_repetitions"], output
            )
            evaluate(ROOT, CONFIG, output)
            summary = index(read(output / "cohort_metrics.csv"), "cohort")
            cases = group(read(output / "case_scores.csv"), "cohort")
            scores = group(read(output / "field_scores.csv"), "cohort")
            times = group(read(output / "timing_runs.csv"), "cohort")
            medians = index(read(output / "timing_summary.csv"), "cohort")
            (inventory,) = read(output / "inventory_reconciliation.csv")
            self.assertEqual(
                inventory,
                {
                    "listings": "246",
                    "listing_fields": "1230",
                    "instruments": "216",
                    "visible_pairs": "236",
                    "integrated_fields": "1080",
                    "integrated_joint_matches": "1080",
                },
            )
            self.assertNotIn("invalid", scores)
            self.assertEqual(summary["valid_fixtures"]["expected_fields"], "300")
            self.assertEqual(summary["valid_fixtures"]["target_fields"], "60")
            for name, n in ({"baseline": 246} | CONFIG["cohort_counts"]).items():
                self.assertEqual(len(cases[name]), n)
                self.assertEqual(
                    [int(r["repeat"]) for r in times[name]], list(range(1, 6))
                )
                self.assertTrue(all(int(r["cases"]) == n for r in times[name]))
                elapsed = median(float(r["seconds"]) for r in times[name])
                self.assertGreater(elapsed, 0)
                self.assertEqual(float(medians[name]["median_seconds"]), elapsed)
                self.assertEqual(
                    float(medians[name]["records_per_second"]), n / elapsed
                )
                row = summary[name]
                if name == "invalid":
                    self.assertEqual(
                        int(row["accepted_invalid"]) + int(row["disposition_matches"]),
                        n,
                    )
                    self.assertEqual(row["joint_accuracy"], "")
                    continue
                self.assertEqual(len(scores[name]), 5 * n)
                self.assertEqual(
                    int(row["joint_matches"]) + int(row["wrong"]) + int(row["missing"]),
                    5 * n,
                )
                self.assertEqual(
                    sum(r["returned"] == "0" for r in scores[name]), int(row["missing"])
                )
                self.assertEqual(int(row["failed_cases"]) + int(row["exact_cases"]), n)
                self.assertEqual(
                    sum(r["joint_match"] == "1" for r in scores[name]),
                    int(row["joint_matches"]),
                )
            delivered = ROOT / CONFIG["output_dir"]
            if delivered.exists():
                for path in output.glob("*.csv"):
                    if not path.name.startswith("timing_"):
                        self.assertEqual(
                            path.read_bytes(),
                            (delivered / path.name).read_bytes(),
                            path.name,
                        )
