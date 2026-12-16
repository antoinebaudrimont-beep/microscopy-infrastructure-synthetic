"""Independent evaluation. Expected answers stay outside the production tree."""

import csv
import hashlib
import json
import shutil
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from src.visualization.tables import aggregate, read_sources

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config/visualization.json").read_text(encoding="utf-8"))
INPUT = ROOT / CONFIG["input_dir"]
REFERENCE = ROOT / "docs/stage_4_expected_results.json"
ORDER = CONFIG["facility_order"]
ANALYTICAL = {
    "equipment.csv",
    "equipment_metadata.csv",
    "technology_associations.csv",
    "facilities.csv",
}


def hashes(folder: Path, *, ignore_finder: bool = False) -> dict[str, str]:
    return {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in folder.rglob("*")
        if p.is_file() and not (ignore_finder and p.name == ".DS_Store")
    }


class Reconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name) / "tables"
        aggregate(read_sources(INPUT), CONFIG).write(cls.folder)
        cls.ref = json.loads(REFERENCE.read_text(encoding="utf-8"))

    def rows(self, name: str) -> list[dict[str, str]]:
        path = self.folder / f"{name}.csv"
        delivered = ROOT / CONFIG["output_dir"] / "tables"
        if delivered.exists():
            self.assertEqual(path.read_bytes(), (delivered / path.name).read_bytes())
        with path.open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_facilities(self) -> None:
        rows = self.rows("facility_counts")
        self.assertEqual([r["facility_slug"] for r in rows], ORDER)
        self.assertEqual(len(rows), 8)
        self.assertEqual(sum(int(r["equipment_count"]) for r in rows), 216)
        for row in rows:
            slug = row["facility_slug"]
            self.assertEqual(int(row["equipment_count"]), self.ref["facilities"][slug])
            for key in ["latitude", "longitude"]:
                self.assertEqual(float(row[key]), CONFIG["map_city_centers"][slug][key])

    def test_technology_and_manufacturer(self) -> None:
        for column, plural, pct, size, total in [
            ("technology", "technologies", "representation_pct", 88, 236),
            ("manufacturer", "manufacturers", "share_pct", 64, 216),
        ]:
            table = column + "_by_facility"
            rows = self.rows(table)
            self.assertEqual(len(rows), size)
            expected = self.ref[plural]
            labels = sorted(expected, key=lambda k: (-expected[k], k))
            self.assertEqual(
                [(r["facility_slug"], r[column]) for r in rows],
                [(s, k) for s in ORDER for k in labels],
            )
            totals: Counter[str] = Counter()
            shares = {slug: 0.0 for slug in ORDER}
            for row in rows:
                slug, key = row["facility_slug"], row[column]
                n = self.ref["facilities"][slug]
                count = self.ref[table][slug][key]
                self.assertEqual(int(row["equipment_count"]), count)
                self.assertEqual(int(row["facility_equipment_count"]), n)
                self.assertAlmostEqual(float(row[pct]), 100 * count / n, delta=1e-10)
                totals[key] += count
                shares[slug] += float(row[pct])
            self.assertEqual(dict(totals), expected)
            self.assertEqual(sum(totals.values()), total)
            if column == "manufacturer":
                for value in shares.values():
                    self.assertAlmostEqual(value, 100)
                self.assertEqual(totals["Zeiss"] + totals["Olympus"], 123)
                self.assertEqual(round(100 * 123 / total), 57)

    def test_documentation(self) -> None:
        rows = self.rows("metadata_by_facility")
        self.assertEqual(len(rows), 40)
        self.assertEqual(
            [(r["facility_slug"], r["field"]) for r in rows],
            [(s, f) for s in ORDER for f in CONFIG["field_order"]],
        )
        totals: Counter[str] = Counter()
        ratios = {}
        for row in rows:
            slug, field = row["facility_slug"], row["field"]
            counts = self.ref["metadata_by_facility"][slug][field]
            n = self.ref["facilities"][slug]
            self.assertEqual(sum(counts.values()), n)
            self.assertEqual(int(row["equipment_count"]), n)
            for label, count in counts.items():
                self.assertEqual(
                    int(row[label.lower().replace(" ", "_") + "_count"]), count
                )
            totals.update(counts)
            num = counts["Reported"] + counts["Explicitly no"]
            den = n - counts["Not applicable"]
            ratios[slug, field] = (
                int(row["documented_count"]),
                int(row["applicable_count"]),
            )
            self.assertEqual(ratios[slug, field], (num, den))
            if den:
                self.assertAlmostEqual(
                    float(row["documentation_pct"]), 100 * num / den, delta=1e-10
                )
            else:
                self.assertEqual(row["documentation_pct"], "")
        self.assertEqual(
            dict(totals),
            {
                "Reported": 585,
                "Explicitly no": 146,
                "Not reported": 265,
                "Not applicable": 84,
            },
        )
        self.assertEqual(sum(totals.values()), 1080)
        num, den = map(sum, zip(*ratios.values()))
        self.assertEqual((num, den, round(100 * num / den, 2)), (731, 996, 73.39))
        self.assertEqual(ratios["aurora", "objectives"], (0, 32))
        self.assertEqual(ratios["helix", "wavelengths"], (38, 38))
        self.assertEqual(ratios["horizon", "other_detector"], (9, 15))
        self.assertEqual(
            {k for k, v in ratios.items() if not v[1]},
            {
                ("horizon", f)
                for f in ("illumination", "wavelengths", "camera", "objectives")
            },
        )


GUARD = """
import runpy, sys
from pathlib import Path
root = Path.cwd()
original = Path(sys.argv.pop(1))
def guard(event, args):
    if event.startswith("socket."):
        raise AssertionError(event)
    if event == "open" and isinstance(args[0],str):
        path = Path(args[0]).resolve()
        if path.name == "stage_4_expected_results.json" or path.is_relative_to(original.parent):
            raise AssertionError(path)
        if path.is_relative_to(root) and set(path.relative_to(root).parts) & {"tests","synthetic","docs","data","websites"}:
            raise AssertionError(path)
sys.addaudithook(guard)
sys.path.insert(0,str(root))
"""
CLI = 'runpy.run_path("create_figures.py",run_name="__main__")'
FOUR_ONLY = """
from src.visualization.tables import aggregate, read_sources
from src.visualization.render import render
import json
config = json.loads(Path("config/visualization.json").read_text(encoding="utf-8"))
tables = aggregate(read_sources(Path("four")), config)
tables.write(Path("results/tables"))
render(tables,config,Path("results/figures"),Path("assets/natural_earth_110m_europe.geojson"))
"""


class Isolation(unittest.TestCase):
    def test_clean_runs(self) -> None:
        manifest = CONFIG["frozen_stage3_sha256"]
        self.assertEqual(hashes(INPUT), manifest)
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for name in (
                "config/visualization.json",
                "create_figures.py",
                "src/__init__.py",
                "assets/natural_earth_110m_europe.geojson",
            ):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)
            shutil.copytree(
                ROOT / "src/visualization",
                root / "src/visualization",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            source = root / "build/stage3"
            shutil.copytree(INPUT, source)

            def launch(code: str, *args: str) -> None:
                subprocess.run(
                    [sys.executable, "-I", "-B", "-c", GUARD + code, str(ROOT), *args],
                    cwd=root,
                    check=True,
                    timeout=120,
                )

            launch(CLI)
            launch(CLI, "--build-dir", "build/repeat")
            self.assertEqual(hashes(source), manifest)
            files = hashes(root / "build/stage4")
            self.assertEqual(
                set(files),
                {
                    f"figures/{key}.{fmt}"
                    for key in CONFIG["figure_titles"]
                    for fmt in ("png", "pdf")
                }
                | {
                    f"tables/{name}.csv"
                    for name in (
                        "facility_counts",
                        "technology_by_facility",
                        "manufacturer_by_facility",
                        "metadata_by_facility",
                    )
                },
            )
            self.assertEqual(files, hashes(root / "build/repeat"))
            if (ROOT / "build/stage4").exists():
                # Finder can add metadata when the delivered figures are opened.
                self.assertEqual(
                    files, hashes(ROOT / "build/stage4", ignore_finder=True)
                )
            (root / "four").mkdir()
            for name in ANALYTICAL:
                shutil.copyfile(source / name, root / "four" / name)
            shutil.rmtree(root / "build")
            (root / "results").mkdir()
            launch(FOUR_ONLY)
            self.assertEqual(files, hashes(root / "results"))
        self.assertEqual(hashes(INPUT), manifest)
