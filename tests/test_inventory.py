"""Acceptance checks on persisted CSVs, including independent CLI processes."""

import csv
import json
import math
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from collections import Counter
from copy import deepcopy
from itertools import product
from pathlib import Path

from synthetic.generate_inventory import generate, write_csvs
from synthetic.schema import (
    CATALOGUE,
    COLUMNS,
    COUNT,
    CROSS,
    DUP,
    FACILITY,
    LIGHT,
    PAIRS,
    RATES,
    ROOT,
    WAVELENGTHS,
    WEIGHTS,
    Row,
    Tables,
    read_json,
)

CONFIG = ROOT / "config/generation.json"
PARAMS = read_json(CONFIG)
CAT = read_json(CATALOGUE)
FACILITIES = {f["facility_id"]: f for f in PARAMS["facilities"]}
FILES = {f"{name}.csv" for name in COLUMNS}
FIELDS = {"illumination", "wavelengths", "camera", "other_detector", "objectives"}


def run_cli(
    directory: Path, seed: int | None = None, config: Path = CONFIG
) -> subprocess.CompletedProcess[str]:
    args = [
        sys.executable,
        "-m",
        "synthetic.generate_inventory",
        "--config",
        str(config),
        "--output-dir",
        str(directory),
    ]
    if seed is not None:
        args += ["--seed", str(seed)]
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=False)


class Acceptance(unittest.TestCase):
    def read_tables(self, path: Path) -> Tables:
        self.assertEqual({p.name for p in path.iterdir() if p.suffix == ".csv"}, FILES)
        tables: Tables = {}
        for table, columns in COLUMNS.items():
            file = path / f"{table}.csv"
            text = file.read_bytes().decode("utf-8")
            self.assertTrue(text.endswith("\n"))
            self.assertNotIn("\r", text)
            self.assertFalse(any(unicodedata.category(c) == "Cf" for c in text))
            self.assertNotRegex(text, r"(?i)https?://|www\.|file:|/Volumes/|/Users/|@")
            with file.open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(reader.fieldnames, list(columns))
                rows = tables[table] = list(reader)
            for row in rows:
                self.assertNotIn(None, row)
                self.assertNotIn(None, row.values())
                if table == "equipment_truth":
                    for column in columns[6:]:
                        row[column] = json.loads(row[column]) if row[column] else None
        return tables

    def audit(self, t: Tables) -> None:
        facilities, equipment, listings, reporting = (
            t["facilities"],
            t["equipment_truth"],
            t["listing_truth"],
            t["reporting_truth"],
        )
        self.assertEqual(
            tuple(map(len, (facilities, equipment, listings, reporting))),
            (8, 216, 246, 1230),
        )
        self.assertEqual(
            facilities, [{k: f[k] for k in FACILITY} for f in PARAMS["facilities"]]
        )
        by_id = {e["equipment_id"]: e for e in equipment}
        by_listing = {l["listing_id"]: l for l in listings}
        for index, rows in (
            (FACILITIES, facilities),
            (by_id, equipment),
            (by_listing, listings),
        ):
            self.assertEqual(len(index), len(rows))
            self.assertTrue(all(index))
        for i, e in enumerate(equipment, 1):
            self.assertEqual(e["equipment_id"], f"E{i:04d}")
            self.assertGreater(
                FACILITIES[e["facility_id"]][WEIGHTS][e["primary_technology"]], 0
            )
            self.check_equipment(e)
        categories = {e["primary_technology"] for e in equipment}
        self.assertEqual(len(categories), 11)
        self.assertEqual(categories, set(PARAMS["facilities"][0][WEIGHTS]))
        for field in WAVELENGTHS:
            self.assertTrue(any(e[field] for e in equipment))
        primaries = [l for l in listings if l["listing_kind"] == "primary"]
        self.assertCountEqual([l["equipment_id"] for l in primaries], list(by_id))
        primary = {l["equipment_id"]: l for l in primaries}
        for fid, f in FACILITIES.items():
            items = [e for e in equipment if e["facility_id"] == fid]
            self.assertEqual(len(items), f[COUNT])
            labels = {
                primary[e["equipment_id"]]["visible_instrument_label"] for e in items
            }
            self.assertEqual(
                labels, {f"Station {i:02d}" for i in range(1, f[COUNT] + 1)}
            )
            models = Counter((e["manufacturer"], e["model"]) for e in items)
            self.assertGreaterEqual(sum(n // 2 for n in models.values()), f[PAIRS])
            kinds = Counter(
                l["listing_kind"] for l in listings if l["facility_id"] == fid
            )
            self.assertEqual(
                kinds,
                Counter(primary=f[COUNT], cross_listing=f[CROSS], duplicate=f[DUP]),
            )
        for i, listing in enumerate(listings, 1):
            self.assertEqual(listing["listing_id"], f"L{i:04d}")
            eid = listing["equipment_id"]
            e = by_id[eid]
            self.assertEqual(listing["facility_id"], e["facility_id"])
            station = primary[eid]["visible_instrument_label"]
            self.assertEqual(listing["visible_instrument_label"], station)
            category = listing["technology_category"]
            self.assertIn(category, e["technology_tags"])
            self.assertEqual(
                category != e["primary_technology"],
                listing["listing_kind"] == "cross_listing",
            )
            maker, model = e["manufacturer"], e["model"]
            expected = f"{maker} {model} ({station})"
            if listing["listing_kind"] == "duplicate":
                expected = f"{station} - {model} by {maker}"
                self.assertNotEqual(
                    listing["display_name"], primary[eid]["display_name"]
                )
            self.assertEqual(listing["display_name"], expected)
        self.assertCountEqual(
            [(r["listing_id"], r["field"]) for r in reporting],
            list(product(by_listing, FIELDS)),
        )
        self.assertEqual(
            {r["status"] for r in reporting}, set(PARAMS["reporting_statuses"])
        )
        for row in reporting:
            e = by_id[by_listing[row["listing_id"]]["equipment_id"]]
            self.check_report(row, e)

    def check_equipment(self, e: Row) -> None:
        p = CAT["profiles"][e["configuration_label"]]
        self.assertIn([e["manufacturer"], e["model"]], p["models"])
        self.assertEqual(e["primary_technology"], p["primary"])
        self.assertEqual(e["technology_tags"], [p["primary"], *p["secondary"]])
        for k in ("technology_tags", "technique_tags", "workflow_tags"):
            self.assertEqual(len(e[k]), len(set(e[k])))
            self.assertTrue(e[k])
        for k in (
            "technique_tags",
            "workflow_tags",
            "camera_types",
            "other_detector_types",
        ):
            self.assertEqual(e[k], p[k])
        if p["primary"] == "Electron microscopy":
            for k in (*LIGHT, "objectives", "camera_types"):
                self.assertIsNone(e[k])
            self.assertTrue(e["other_detector_types"])
            self.assertEqual(e["technology_tags"], ["Electron microscopy"])
            return
        self.assertIn(
            {k: e[k] for k in LIGHT},
            [CAT["illumination"][k] for k in p["illumination"]],
        )
        self.assertIn(
            e["objectives"],
            [[CAT["objectives"][k] for k in group] for group in p["objective_sets"]],
        )
        self.assertTrue(e["objectives"])
        self.assertEqual(bool(e["sted_depletion_nm"]), "STED" in e["technique_tags"])
        self.assertEqual(bool(e["excitation_ranges_nm"]), p["primary"] == "Multiphoton")
        self.assertTrue(e["camera_types"] or e["other_detector_types"])
        if e["laser_power_mw"]:
            self.assertIn(
                p["primary"],
                {
                    "Confocal",
                    "Super-resolution",
                    "Spinning disk",
                    "Light sheet",
                    "Multiphoton",
                },
            )

    def check_report(self, row: Row, e: Row) -> None:
        field, status = row["field"], row["status"]
        expected = {
            "illumination": e["illumination_sources"],
            "wavelengths": {k: e[k] for k in WAVELENGTHS}
            if e["excitation_nm"] is not None
            else None,
            "camera": e["camera_types"],
            "other_detector": e["other_detector_types"],
            "objectives": e["objectives"],
        }[field]
        if expected is None:
            self.assertEqual(status, "Not applicable")
        else:
            rate = FACILITIES[e["facility_id"]][RATES][field]
            if rate == 0 or (e["facility_id"] == "S01" and field == "objectives"):
                self.assertEqual(status, "Not reported")
            if rate == 1:
                self.assertNotEqual(status, "Not reported")
            present = (
                any(e[k] for k in WAVELENGTHS)
                if field == "wavelengths"
                else bool(expected)
            )
            self.assertIn(
                status, {"Not reported", "Reported" if present else "Explicitly no"}
            )
        if status == "Reported":
            self.assertEqual(json.loads(row["value_json"]), expected)
        else:
            self.assertEqual(row["value_json"], "")

    def test_catalogue_units(self) -> None:
        for obj in CAT["objectives"].values():
            self.assertEqual(
                set(obj), {"magnification", "numerical_aperture", "immersion_medium"}
            )
            mag, na = obj["magnification"], obj["numerical_aperture"]
            self.assertTrue(math.isfinite(mag) and 0 < mag <= 100)
            self.assertTrue(
                math.isfinite(na)
                and 0
                < na
                < {"air": 1, "water": 1.33, "oil": 1.52}[obj["immersion_medium"]]
            )
        for light in CAT["illumination"].values():
            self.assertEqual(set(light), set(LIGHT))
            lines, ranges, depletion = (light[k] for k in WAVELENGTHS)
            self.assertTrue(set(lines).isdisjoint(depletion))
            for low, high in ranges:
                self.assertTrue(300 <= low < high <= 1500)
                self.assertFalse(any(low <= nm <= high for nm in depletion))
            for nm in lines + depletion:
                self.assertTrue(math.isfinite(nm) and 300 <= nm <= 1500)
            laser = any("laser" in source for source in light["illumination_sources"])
            powers = light["laser_power_mw"]
            self.assertEqual(
                len(powers), len(lines) + len(ranges) + len(depletion) if laser else 0
            )
            self.assertTrue(all(math.isfinite(mw) and 0 < mw <= 5000 for mw in powers))

    def test_both_seeds_and_byte_reproduction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            first, second, alternate = [
                Path(tmp) / s for s in ("first", "second", "alternate")
            ]
            for dest, seed in (
                (first, None),
                (second, None),
                (alternate, PARAMS["test_seed"]),
            ):
                result = run_cli(dest, seed)
                self.assertEqual(result.returncode, 0, result.stderr)
            for name in sorted(FILES):
                self.assertEqual(
                    (first / name).read_bytes(), (second / name).read_bytes(), name
                )
            base = self.read_tables(first)
            other = self.read_tables(alternate)
            self.audit(base)
            self.audit(other)
            self.assertEqual(base["facilities"], other["facilities"])
            self.assertNotEqual(
                [r["model"] for r in base["equipment_truth"]],
                [r["model"] for r in other["equipment_truth"]],
            )

    def test_configured_rates_and_counts(self) -> None:
        params = deepcopy(PARAMS)
        params[COUNT] += 1
        f = params["facilities"][0]
        f[COUNT] += 1
        f[CROSS] = f[DUP] = 0
        f[WEIGHTS] = {k: int(k == "Widefield") for k in f[WEIGHTS]}
        f[RATES].update(camera=1, other_detector=1, illumination=0)
        tables = generate(params, CAT, seed=0)
        items = [
            e for e in tables["equipment_truth"] if e["facility_id"] == f["facility_id"]
        ]
        self.assertEqual(len(items), f[COUNT])
        self.assertEqual({e["primary_technology"] for e in items}, {"Widefield"})
        lids = {
            l["listing_id"]
            for l in tables["listing_truth"]
            if l["facility_id"] == f["facility_id"]
        }
        self.assertEqual(len(lids), f[COUNT])
        for field, status in (
            ("camera", "Reported"),
            ("other_detector", "Explicitly no"),
            ("illumination", "Not reported"),
        ):
            self.assertEqual(
                [
                    r["status"]
                    for r in tables["reporting_truth"]
                    if r["listing_id"] in lids and r["field"] == field
                ],
                [status] * len(lids),
            )

    def test_invalid_cli_parameters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config, out = Path(tmp) / "bad.json", Path(tmp) / "out"
            for key, subkey, value, message in (
                (WEIGHTS, "Widefield", -1, "Invalid parameter"),
                (RATES, "camera", 1.1, "probabilities"),
                (CROSS, None, 1000, "quotas"),
                (DUP, None, 1000, "quotas"),
                (PAIRS, None, 1000, "quotas"),
                (COUNT, None, 33, "instrument_count"),
            ):
                with self.subTest(key=key):
                    params = deepcopy(PARAMS)
                    f = params["facilities"][0]
                    if subkey:
                        f[key][subkey] = value
                    else:
                        f[key] = value
                    config.write_text(json.dumps(params), encoding="utf-8")
                    result = run_cli(out, config=config)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(message, result.stderr)
                    self.assertFalse(out.exists())

    def test_impossible_coverage(self) -> None:
        params = deepcopy(PARAMS)
        for f in params["facilities"]:
            f[WEIGHTS]["Macroscopy"] = 0
        with self.assertRaisesRegex(ValueError, "global coverage"):
            generate(params, CAT)
        params = deepcopy(PARAMS)
        params["facilities"][5][CROSS] = 1
        with self.assertRaisesRegex(ValueError, "no supported cross"):
            generate(params, CAT)

    def test_output_link_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "equipment_truth.csv").symlink_to(directory / "target")
            with self.assertRaisesRegex(ValueError, "unsafe output"):
                write_csvs({}, directory)
            self.assertFalse((directory / "facilities.csv").exists())
