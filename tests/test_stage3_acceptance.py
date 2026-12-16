"""Run production first. Only this evaluator joins results to the frozen references."""

import csv
import hashlib
import json
import shutil
import subprocess
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
TRUTH = ROOT / "data/ground_truth"
SITES = ROOT / "websites"
CONFIG = ROOT / "config/extraction.json"
Row = dict[str, str]
FIELDS = ("illumination", "wavelengths", "camera", "other_detector", "objectives")
TABLES = {
    "facilities",
    "crawl_log",
    "raw_listings",
    "normalized_listings",
    "equipment_mapping",
    "equipment",
    "technology_associations",
    "listing_metadata",
    "equipment_metadata",
}
# Audit the actual CLI in an isolated interpreter, including its import phase.
LAUNCH = """
import runpy, socket, sys
from pathlib import Path
root = Path.cwd()
ports = set()
def guard(event, args):
    if event in ('socket.connect', 'socket.bind'):
        host, port = args[1]
        if host != '127.0.0.1' or (event == 'socket.bind' and port != 0):
            raise AssertionError((event, args))
        if event == 'socket.connect':
            ports.add(port)
    if event == 'socket.getaddrinfo' and args[0] != '127.0.0.1':
        raise AssertionError((event, args))
    if event == 'open' and isinstance(args[0], str):
        path = Path(args[0]).absolute()
        if path.is_relative_to(root) and path.relative_to(root).parts[:1] in [('data',),('tests',),('synthetic',)]:
            raise AssertionError(path)
sys.addaudithook(guard)
sys.path.insert(0,str(root))
try:
    runpy.run_path('run_pipeline.py',run_name='__main__')
except SystemExit as exc:
    if exc.code != 0:
        raise
if len(ports)!=1:
    raise AssertionError(ports)
with socket.socket() as client:
    client.settimeout(1)
    if client.connect_ex(('127.0.0.1', next(iter(ports)))) == 0:
        raise AssertionError('server left listening')
"""


def rows(path: Path) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def indexed(path: Path, first: str, *rest: str) -> dict:
    result = {}
    for row in rows(path):
        key = tuple(row[k] for k in (first, *rest)) if rest else row[first]
        if key in result:
            raise AssertionError(f"{path}: duplicate {key}")
        result[key] = row
    return result


def hashes(directory: Path) -> dict[str, str]:
    return {
        p.relative_to(directory).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in directory.rglob("*")
        if p.is_file()
    }


def production(root: Path, folder: str) -> Path:
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-c",
            LAUNCH,
            "--config",
            "config/extraction.json",
            "--build-dir",
            folder,
        ],
        cwd=root,
        check=True,
        timeout=60,
        stdout=subprocess.DEVNULL,
    )
    return root / folder


class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.expected = json.loads(CONFIG.read_text(encoding="utf-8"))[
            "frozen_websites_sha256"
        ]
        if len(cls.expected) != 67 or hashes(SITES) != cls.expected:
            raise AssertionError("frozen websites changed before acquisition")
        build = ROOT / "build"
        if build.is_symlink():
            raise AssertionError("unsafe build root")
        build.mkdir(exist_ok=True)
        tmp = TemporaryDirectory(prefix="stage3-", dir=build)
        cls.addClassCleanup(tmp.cleanup)
        cls.output = production(ROOT, str(Path(tmp.name).relative_to(ROOT)))
        cls.truth_hashes = json.loads(
            (ROOT / "config/websites.json").read_text(encoding="utf-8")
        )["ground_truth_sha256"]
        if hashes(TRUTH) != cls.truth_hashes:
            raise AssertionError("ground truth checksum mismatch")
        cls.manifest = indexed(
            ROOT / "data/website_truth/listing_locations.csv", "relative_path", "anchor"
        )
        cls.raw = indexed(cls.output / "raw_listings.csv", "raw_id")
        cls.mapping = indexed(cls.output / "equipment_mapping.csv", "raw_id")
        cls.listings = indexed(TRUTH / "listing_truth.csv", "listing_id")
        cls.equipment = indexed(cls.output / "equipment.csv", "equipment_id")

    @classmethod
    def tearDownClass(cls) -> None:
        if hashes(SITES) != cls.expected or hashes(TRUTH) != cls.truth_hashes:
            raise AssertionError("frozen inputs changed after acquisition")

    def test_isolated_reproduction(self) -> None:
        reference = hashes(self.output)
        self.assertEqual(set(reference), {f"{name}.csv" for name in TABLES})
        delivered = ROOT / "build/stage3"
        if delivered.exists():
            self.assertEqual(hashes(delivered), reference)
        for file in reference:
            content = (self.output / file).read_bytes().decode("utf-8")
            self.assertNotRegex(content, r"[\r\ufeff\u200b-\u200f\u2060]")
            self.assertTrue(content.endswith("\n"))
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for file in ("run_pipeline.py", "requirements.txt"):
                shutil.copyfile(ROOT / file, root / file)
            (root / "config").mkdir()
            shutil.copyfile(CONFIG, root / "config" / CONFIG.name)
            shutil.copytree(
                ROOT / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__")
            )
            shutil.copytree(SITES, root / "websites")
            for suffix in ("first", "second"):
                result = production(root, "build/" + suffix)
                self.assertEqual(hashes(result), reference)
            self.assertEqual(hashes(root / "websites"), self.expected)

    def test_reachability_and_raw_evidence(self) -> None:
        log = indexed(self.output / "crawl_log.csv", "source_path")
        self.assertEqual(len(log), 66)
        self.assertEqual(
            {k: r["sha256"] for k, r in log.items()},
            {k: v for k, v in self.expected.items() if k.endswith(".html")},
        )
        self.assertEqual({r["http_status"] for r in log.values()}, {"200"})
        self.assertEqual(len(self.raw), 246)
        self.assertEqual(
            Counter(r["facility_slug"] for r in self.raw.values()),
            {
                "aurora": 35,
                "meridian": 28,
                "helix": 48,
                "nova": 21,
                "atlas": 33,
                "horizon": 16,
                "prism": 25,
                "spectrum": 40,
            },
        )
        locators = indexed(self.output / "raw_listings.csv", "source_path", "anchor")
        self.assertEqual(locators.keys(), self.manifest.keys())
        self.assertCountEqual(
            [r["listing_id"] for r in self.manifest.values()], self.listings.keys()
        )
        pages = {
            p: BeautifulSoup((SITES / p).read_text(encoding="utf-8"), "html.parser")
            for p in log
        }
        for (page, anchor), row in locators.items():
            (record,) = pages[page].find_all(id=anchor)
            self.assertEqual(
                record.get_text(" ", strip=True),
                " ".join(
                    [
                        row["display_name_raw"],
                        row["category_raw"],
                        row["technical_text_raw"],
                    ]
                ).strip(),
            )
            self.assertIn(row["technical_html_raw"], str(record))
            self.assertEqual(
                BeautifulSoup(row["technical_html_raw"], "html.parser").get_text(
                    " ", strip=True
                ),
                row["technical_text_raw"],
            )
            self.assertIn(row["station_raw"], row["display_name_raw"])

    def test_identity_and_categories(self) -> None:
        sites = indexed(self.output / "facilities.csv", "facility_slug")
        facilities = indexed(TRUTH / "facilities.csv", "facility_id")
        known = indexed(TRUTH / "equipment_truth.csv", "equipment_id")
        normalized = indexed(self.output / "normalized_listings.csv", "raw_id")
        self.assertEqual(len(sites), 8)
        self.assertEqual(self.raw.keys(), normalized.keys())
        self.assertEqual(self.raw.keys(), self.mapping.keys())
        self.assertEqual(len(self.equipment), 216)
        self.assertEqual(
            Counter(r["listing_kind"] for r in self.listings.values()),
            {"primary": 216, "cross_listing": 20, "duplicate": 10},
        )
        ids = {}
        expected_pairs = set()
        for rid, row in self.raw.items():
            source = self.manifest[row["source_path"], row["anchor"]]
            listing = self.listings[source["listing_id"]]
            original = listing["equipment_id"]
            self.assertEqual(source["equipment_id"], original)
            eid = self.mapping[rid]["equipment_id"]
            self.assertEqual(ids.setdefault(original, eid), eid)
            self.assertRegex(eid, r"^INST-\d+$")
            self.assertRegex(rid, r"^RAW-\d+$")
            slug = row["source_path"].split("/")[0]
            self.assertEqual(row["facility_slug"], slug)
            for column in ("name", "city", "country"):
                self.assertEqual(
                    sites[slug][column], facilities[listing["facility_id"]][column]
                )
            self.assertEqual(row["station_raw"], listing["visible_instrument_label"])
            category = listing["technology_category"]
            self.assertEqual(row["category_raw"], category)
            self.assertEqual(normalized[rid]["technology_category"], category)
            for target in (normalized[rid], self.equipment[eid]):
                self.assertEqual(target["facility_slug"], slug)
                self.assertEqual(
                    target["station_label"], listing["visible_instrument_label"]
                )
                for key in ("manufacturer", "model"):
                    self.assertEqual(target[key], known[original][key], rid)
            expected_pairs.add((eid, category))
        self.assertEqual(ids.keys(), known.keys())
        self.assertCountEqual(ids.values(), self.equipment.keys())
        actual = indexed(
            self.output / "technology_associations.csv", "equipment_id", "technology"
        )
        self.assertEqual(actual.keys(), expected_pairs)
        self.assertEqual(len(actual), 236)
        supported = {
            (ids[k], tag)
            for k, r in known.items()
            for tag in json.loads(r["technology_tags"])
        }
        self.assertEqual(len(supported), 342)
        self.assertLess(expected_pairs, supported)
        for eid, record in self.equipment.items():
            self.assertEqual(
                json.loads(record["technology_tags"]),
                sorted(tag for k, tag in expected_pairs if eid == k),
            )

    def test_outcomes_and_unions(self) -> None:
        truth = indexed(TRUTH / "reporting_truth.csv", "listing_id", "field")
        observations = indexed(self.output / "listing_metadata.csv", "raw_id", "field")
        merged = indexed(
            self.output / "equipment_metadata.csv", "equipment_id", "field"
        )
        self.assertEqual(
            observations.keys(), {(rid, f) for rid in self.raw for f in FIELDS}
        )
        self.assertEqual(
            merged.keys(), {(eid, f) for eid in self.equipment for f in FIELDS}
        )
        self.assertEqual(len(truth), 1230)
        self.assertEqual(len(merged), 1080)
        unions: dict[tuple[str, str], dict[str, Row]] = defaultdict(dict)
        for rid, row in self.raw.items():
            source = self.manifest[row["source_path"], row["anchor"]]
            remainder = row["technical_text_raw"]
            for field in FIELDS:
                expected = truth[source["listing_id"], field]
                obs = observations[rid, field]
                status = expected["status"]
                self.assertEqual(obs["status"], status, (rid, field))
                span = obs["evidence_text"]
                if status == "Not reported":
                    self.assertEqual(span, "")
                else:
                    self.assertTrue(span)
                    self.assertIn(span, remainder)
                    remainder = remainder.replace(span, "", 1)
                    unions[source["equipment_id"], field][rid] = expected
                if status == "Reported":
                    self.assertEqual(
                        json.loads(obs["value_json"]),
                        json.loads(expected["value_json"]),
                        (rid, field),
                    )
                    self.assertNotRegex(span, r"\bNo |Not applicable")
                    if field in {"camera", "illumination", "other_detector"}:
                        for component in json.loads(expected["value_json"]):
                            self.assertIn(component, span.replace("s-CMOS", "sCMOS"))
                    else:
                        self.assertRegex(span, r"\d")
                else:
                    self.assertEqual(obs["value_json"], "")
                if status == "Explicitly no":
                    self.assertIn(
                        {
                            "camera": "No optical camera installed",
                            "wavelengths": "No discrete or tunable",
                            "other_detector": "No additional detectors",
                        }[field],
                        span,
                    )
                if status == "Not applicable":
                    self.assertIn("Not applicable to electron microscopy", span)
                if row["facility_slug"] == "aurora" and field == "objectives":
                    self.assertEqual(status, "Not reported")
                if row["facility_slug"] == "horizon" and field != "other_detector":
                    self.assertEqual(status, "Not applicable")
            self.assertFalse(remainder.strip(), rid)
        self.assertEqual(
            Counter(r["status"] for r in observations.values()),
            {
                "Reported": 651,
                "Explicitly no": 161,
                "Not reported": 326,
                "Not applicable": 92,
            },
        )
        originals = {
            self.mapping[rid]["equipment_id"]: self.manifest[
                r["source_path"], r["anchor"]
            ]["equipment_id"]
            for rid, r in self.raw.items()
        }
        for (eid, field), row in merged.items():
            group = unions[originals[eid], field]
            outcomes = {(r["status"], r["value_json"]) for r in group.values()}
            self.assertLessEqual(len(outcomes), 1)
            status, value = next(iter(outcomes), ("Not reported", ""))
            self.assertEqual(row["status"], status)
            self.assertEqual(json.loads(row["evidence_raw_ids"]), sorted(group))
            if value:
                self.assertEqual(json.loads(row["value_json"]), json.loads(value))
            else:
                self.assertEqual(row["value_json"], "")
        counts = Counter(r["status"] for r in merged.values())
        self.assertEqual(counts["Not applicable"], 84)
        self.assertEqual(len(merged) - counts["Not applicable"], 996)
        self.assertEqual(counts["Reported"] + counts["Explicitly no"], 731)
        self.assertEqual(counts["Not reported"], 265)
