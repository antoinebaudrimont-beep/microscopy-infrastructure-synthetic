"""Stage 2 acceptance against persisted files, independent of production formatting."""

import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from collections import Counter, defaultdict
from copy import deepcopy
from decimal import Decimal
from functools import partial
from hashlib import sha256
from http.client import HTTPConnection
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from xml.etree.ElementTree import Element

from synthetic.generate_websites import generate
from tests.website_oracle import Outcome, inspect_record, parse, tokens

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/websites.json"
SPEC = json.loads(CONFIG.read_text(encoding="utf-8"))
TRUTH = ROOT / "data/ground_truth"
WEB = ROOT / "websites"
KEYS = ROOT / "data/website_truth"
SITES = {s["slug"]: s["facility_id"] for s in SPEC["facilities"]}
QUOTAS = dict(zip(SITES, [35, 28, 48, 21, 33, 16, 25, 40], strict=True))
PAGES = dict(zip(SITES, [1, 29, 10, 1, 1, 17, 5, 1], strict=True))
Row = dict[str, str]


def rows(path: Path) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def indexed(name: str, key: str) -> dict[str, Row]:
    return {r[key]: r for r in rows(TRUTH / name)}


def snapshot(root: Path) -> dict[str, bytes]:
    return {
        f.relative_to(root).as_posix(): f.read_bytes()
        for f in root.rglob("*")
        if f.is_file()
    }


def clean_text(raw: bytes) -> str:
    text = raw.decode("utf-8")
    assert all(
        c == "\n" or unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp"}
        for c in text
    )
    return text


def location(f: Row) -> str:
    return f["city"] + ", " + f["country"]


class RenderedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.files = snapshot(WEB)
        cls.pages = {
            k: parse(clean_text(v)) for k, v in cls.files.items() if k.endswith(".html")
        }
        cls.facilities = indexed("facilities.csv", "facility_id")
        cls.listings = indexed("listing_truth.csv", "listing_id")
        cls.instruments = indexed("equipment_truth.csv", "equipment_id")
        cls.manifest = rows(KEYS / "listing_locations.csv")
        cls.expected = {
            (r["listing_id"], r["field"]): (
                r["status"],
                json.loads(r["value_json"] or "null", parse_float=Decimal),
            )
            for r in rows(TRUTH / "reporting_truth.csv")
        }

    def check_record(
        self, node: Element, path: str, lid: str
    ) -> tuple[str, str, dict[str, Outcome]]:
        slug = path.split("/")[0]
        row = self.listings[lid]
        eq = self.instruments[row["equipment_id"]]
        name, category, facts = inspect_record(node, slug)
        self.assertEqual(row["facility_id"], SITES[slug])
        self.assertEqual(name, row["display_name"])
        self.assertIn(eq["manufacturer"], name)
        self.assertIn(eq["model"], name)
        self.assertEqual(category, row["technology_category"])
        stations = re.findall(r"Station \d+", name)
        self.assertEqual(stations, [row["visible_instrument_label"]])
        for field in SPEC["required_fields"]:
            actual = facts.get(field, ("Not reported", None))
            self.assertEqual(actual, self.expected[lid, field], (lid, field, actual))
            self.assertEqual(
                actual[0] == "Not applicable",
                category == "Electron microscopy" and field != "other_detector",
            )
        if slug == "aurora":
            self.assertNotIn("objectives", facts)
        if slug == "horizon":
            self.assertEqual(sum(v[0] == "Not applicable" for v in facts.values()), 4)
        return stations[0], category, facts

    def test_all_listings_values_and_unions(self) -> None:
        self.assertEqual(len(self.expected), 1230)
        self.assertCountEqual(
            [r["listing_id"] for r in self.manifest], list(self.listings)
        )
        found = {}
        for path, page in self.pages.items():
            for node in page.findall(".//*[@id]"):
                locator = (path, node.attrib["id"])
                self.assertNotIn(locator, found)
                found[locator] = node
        self.assertEqual(len(found), 246)
        identities = {}
        supported = {
            (eid, t)
            for eid, eq in self.instruments.items()
            for t in json.loads(eq["technology_tags"])
        }
        categories = set()
        documented = set()
        applicable = set()
        statuses = Counter()
        quotas = Counter()
        evidence: dict[str, list[set[str]]] = defaultdict(list)
        for ref in self.manifest:
            path, lid, eid = (
                ref["relative_path"],
                ref["listing_id"],
                ref["equipment_id"],
            )
            self.assertEqual(eid, self.listings[lid]["equipment_id"])
            node = found.pop((path, ref["anchor"]))
            station, category, facts = self.check_record(node, path, lid)
            slug = path.split("/")[0]
            quotas[slug] += 1
            self.assertEqual(identities.setdefault((slug, station), eid), eid)
            categories.add((eid, category))
            seen = set()
            for field in SPEC["required_fields"]:
                status = facts.get(field, ("Not reported", None))[0]
                statuses[status] += 1
                if status != "Not applicable":
                    applicable.add((eid, field))
                if status in {"Reported", "Explicitly no"}:
                    documented.add((eid, field))
                    seen.add(field)
            evidence[eid].append(seen)
        self.assertFalse(found)
        self.assertEqual(quotas, QUOTAS)
        self.assertEqual(len(identities), 216)
        self.assertCountEqual(list(identities.values()), list(self.instruments))
        self.assertEqual(len(supported), 342)
        self.assertTrue(categories < supported)
        self.assertEqual(len(categories), 236)
        self.assertEqual(len(categories) - len(identities), 20)
        self.assertEqual(len(self.manifest) - len(categories), 10)
        self.assertEqual(
            Counter(r["listing_kind"] for r in self.listings.values()),
            {"primary": 216, "cross_listing": 20, "duplicate": 10},
        )
        cross = [
            evidence[r["equipment_id"]]
            for r in self.listings.values()
            if r["listing_kind"] == "cross_listing"
        ]
        self.assertEqual(sum(1 for a, b in cross if a - b and b - a), 5)
        self.assertEqual(statuses, SPEC["expected_status_counts"])
        self.assertEqual(statuses["Reported"] + statuses["Explicitly no"], 812)
        self.assertEqual((len(documented), len(applicable)), (731, 996))

    def test_mutations(self) -> None:
        # Change only in-memory HTML. First inject actual omitted objectives.
        cases = [
            (
                "aurora/index.html",
                "PMT</td>",
                "PMT<br><strong>Objectives</strong> — 40 ×, NA 1.1, water + 63 ×, NA 1.4, oil</td>",
            ),
            ("aurora/index.html", "488 nm", "489 nm"),
            ("aurora/index.html", "No optical camera installed", "sCMOS"),
            ("atlas/index.html", "0.75–1 µm", "0.75–1 nm"),
            ("meridian/instrument-01.html", " · STED depletion: ", " / "),
            ("meridian/instrument-01.html", "NA 1.4", "NA 1.3"),
            (
                "horizon/instrument-01.html",
                "Not applicable to electron microscopy",
                "Fixed laser",
            ),
        ]
        for path, old, new in cases:
            with self.subTest(path=path, mutation=new):
                text = self.files[path].decode()
                self.assertIn(old, text)
                page = parse(text.replace(old, new, 1))
                with self.assertRaises(AssertionError):
                    for row in self.manifest:
                        if row["relative_path"] == path:
                            (node,) = page.findall(f".//*[@id='{row['anchor']}']")
                            self.check_record(node, path, row["listing_id"])
        for leak in (' title="E0001"', ' data-field="objectives"'):
            with self.assertRaises(AssertionError):
                parse(
                    self.files["index.html"].decode().replace("<main>", f"<main{leak}>")
                )

    def test_public_tree_and_navigation(self) -> None:
        self.assertEqual(len(self.pages), 66)
        self.assertEqual(
            Counter(p.split("/")[0] for p in self.pages if "/" in p), PAGES
        )
        self.assertEqual(set(self.files), set(self.pages) | {"style.css"})
        self.assertEqual(
            {p.relative_to(WEB).as_posix() for p in WEB.rglob("*") if p.is_dir()},
            set(SITES),
        )
        self.assertFalse(any(f.is_symlink() for f in WEB.rglob("*")))
        self.assertEqual(set(snapshot(KEYS)), {"listing_locations.csv"})
        clean_text((KEYS / "listing_locations.csv").read_bytes())
        css = clean_text(self.files["style.css"])
        self.assertEqual(
            self.files["style.css"], (ROOT / "synthetic/style.css").read_bytes()
        )
        self.assertNotRegex(
            css, r"(?i)url\s*\(|@import|content\s*:|display:\s*none|visibility:|/\*"
        )
        for path, raw in self.files.items():
            self.assertNotRegex(
                path + "\n" + clean_text(raw),
                r"(?i)\b(?:[EL]\d{4}|S0[1-8]|duplicate|primary|cross[_ -]listing|mW)\b|_id|configuration_label|listing_kind|laser_power|value_json|://|/Users/|/Volumes/|<!--|not reported",
            )
        pending = ["index.html"]
        visited = set()
        while pending:
            path = pending.pop()
            if path in visited:
                continue
            visited.add(path)
            page = self.pages[path]
            (style,) = page.findall(".//link")
            self.assertEqual(
                style.attrib,
                {
                    "rel": "stylesheet",
                    "href": "../style.css" if "/" in path else "style.css",
                },
            )
            for item in page.findall(".//*[@href]"):
                self.assertIn(item.tag, {"a", "link"})
                target = (WEB / path).parent / item.attrib["href"]
                key = target.resolve().relative_to(WEB).as_posix()
                self.assertIn(key, self.files)
                if item.tag == "a":
                    self.assertIn(key, self.pages)
                    pending.append(key)
        self.assertEqual(visited, set(self.pages))

    def test_page_chrome_and_layouts(self) -> None:
        # Remove verified records, then account for every remaining text token,
        # including all preview cards, headings, navigation and metadata titles.
        for path, original in self.pages.items():
            with self.subTest(path=path):
                page = deepcopy(original)
                (notice,) = page.findall("./body/header/p[@class='notice']")
                self.assertEqual(tokens(notice), [SPEC["fiction_notice"]])
                (main,) = page.findall("./body/main")
                records = main.findall(".//*[@id]")
                extra = []
                if path == "index.html":
                    self.assertFalse(records)
                    title = "Microscopy inventories"
                    expected = [
                        title,
                        SPEC["fiction_notice"],
                        title,
                        "Fictional facilities",
                    ]
                    self.assertEqual(
                        [a.get("href") for a in main.iter("a")],
                        [s + "/index.html" for s in SITES],
                    )
                    for fid in SITES.values():
                        facility = self.facilities[fid]
                        extra.extend([facility["name"], location(facility)])
                else:
                    slug, file = path.split("/")
                    facility = self.facilities[SITES[slug]]
                    title = facility["name"]
                    expected = [title, SPEC["fiction_notice"], "All facilities"]
                    if file != "index.html":
                        expected.append("Site index")
                    expected.extend([title, location(facility)])
                    extra = self.check_layout(slug, file, main, records)
                for record in records:
                    self.assertFalse((record.tail or "").strip())
                    record.clear()
                self.assertEqual(tokens(page), expected + extra)

    def check_layout(
        self, slug: str, file: str, main: Element, records: list[Element]
    ) -> list[str]:
        tags = [r.tag for r in records]
        if slug in {"meridian", "horizon", "helix"} and file == "index.html":
            self.assertFalse(records)
            selector = (
                "./div[@class='grid']/article/a" if slug == "meridian" else "./ul/li/a"
            )
            previews = main.findall(selector)
            self.assertEqual(len(previews), PAGES[slug] - 1)
            self.assertEqual(len({a.get("href") for a in previews}), len(previews))
            labels = []
            for a in previews:
                target = self.pages[slug + "/" + a.attrib["href"]]
                heading = (
                    "./body/main/h2" if slug == "helix" else "./body/main/article/h2"
                )
                (label,) = target.findall(heading)
                self.assertEqual(tokens(a), tokens(label))
                labels.extend(tokens(label))
            return labels
        self.assertTrue(records)
        if slug == "meridian":
            self.assertIsNotNone(main.find("./article[@class='card']/dl/dt"))
            self.assertEqual(tags, ["article"])
        if slug == "horizon":
            self.assertIsNotNone(main.find("./article/div/p/strong"))
            self.assertEqual(tags, ["article"])
        if slug == "helix":
            (category,) = main.findall("./h2")
            self.assertEqual(main.findall("./article"), records)
            for record in records:
                self.assertEqual(tokens(record)[1], category.text)
                self.assertIsNotNone(record.find("./ul/li/strong"))
            return tokens(category)
        if slug == "nova":
            self.assertEqual(main.findall("./section"), records)
            self.assertIsNotNone(main.find("./section/p[2]"))
        if slug == "atlas":
            self.assertEqual(main.findall("./dl"), records)
            self.assertIsNotNone(main.find("./dl/dd/table/tbody/tr/th"))
        if slug == "prism":
            self.assertEqual(main.findall("./ol/li"), records)
            self.assertEqual(len(records), 5)
            paths = ["index.html"] + [f"page-{n}.html" for n in range(2, 6)]
            i = paths.index(file)
            links = {}
            if i:
                links["Previous"] = paths[i - 1]
            if i < 4:
                links["Next"] = paths[i + 1]
            self.assertEqual(
                {a.text: a.get("href") for a in main.findall("nav/a")}, links
            )
            return (
                (["Previous"] if i else [])
                + [f"Page {i + 1} of 5"]
                + (["Next"] if i < 4 else [])
            )
        if slug in {"aurora", "spectrum"}:
            if slug == "aurora":
                self.assertEqual(main.findall("./table/tbody/tr"), records)
                self.assertIsNotNone(main.find(".//td/br"))
            else:
                self.assertEqual(tags, (["tr", "article", "section"] * 14)[:40])
            count = len(main.findall("./table/thead/tr/th[@colspan='2']"))
            self.assertEqual(count, 1 if slug == "aurora" else 14)
            return [
                "Instrument",
                "Technical details",
                "Name and station",
                "Category",
            ] * count
        return []


class GenerationTests(unittest.TestCase):
    def test_clean_runs_and_frozen_inputs(self) -> None:
        def hashes() -> dict[str, str]:
            return {
                p.name: sha256(p.read_bytes()).hexdigest() for p in TRUTH.glob("*.csv")
            }

        self.assertEqual(hashes(), SPEC["ground_truth_sha256"])
        with tempfile.TemporaryDirectory() as directory:
            for name in ("first", "second"):
                run = Path(directory).resolve() / name
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "synthetic.generate_websites",
                        "--config",
                        str(CONFIG),
                        "--truth-dir",
                        str(TRUTH),
                        "--output-dir",
                        str(run / "public"),
                        "--evaluation-dir",
                        str(run / "private"),
                    ],
                    check=True,
                    cwd=ROOT,
                )
                self.assertEqual(snapshot(run / "public"), snapshot(WEB))
                self.assertEqual(snapshot(run / "private"), snapshot(KEYS))
                self.assertEqual(hashes(), SPEC["ground_truth_sha256"])
            generate(CONFIG, TRUTH, run / "public", run / "private")
            self.assertEqual(snapshot(run / "public"), snapshot(WEB))

    def test_refuse_unsafe_paths_and_input_drift(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            truth = base / "truth"
            shutil.copytree(TRUTH, truth)
            site, keys = base / "sites", base / "keys"
            alias = base / "alias"
            alias.symlink_to(truth, target_is_directory=True)
            for public, private in [
                (truth, keys),
                (truth / "subdir", keys),
                (base, keys),
                (site, site),
                (site, site / "keys"),
                (keys / "site", keys),
                (site, base / "SITES"),
                (alias / "test", keys),
                (site, alias),
            ]:
                with self.assertRaises(ValueError):
                    generate(CONFIG, truth, public, private)
            self.assertFalse(site.exists() or keys.exists())
            keys.mkdir()
            unrelated = keys / "listing_locations.csv"
            unrelated.write_bytes(b"keep")
            with self.assertRaises(ValueError):
                generate(CONFIG, truth, site, keys)
            self.assertEqual(unrelated.read_bytes(), b"keep")
            self.assertFalse(site.exists())
            site.mkdir()
            (site / "aurora").symlink_to(truth, target_is_directory=True)
            with self.assertRaises(ValueError):
                generate(CONFIG, truth, site, base / "other")
            self.assertEqual(snapshot(truth), snapshot(TRUTH))
            (truth / "facilities.csv").write_bytes(b"drift")
            with self.assertRaisesRegex(ValueError, "Frozen input mismatch"):
                generate(CONFIG, truth, base / "fresh", base / "other")
            self.assertFalse((base / "fresh").exists())

    def test_loopback_http(self) -> None:
        class QuietHandler(SimpleHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                pass

        handler = partial(QuietHandler, directory=str(WEB))
        try:
            server = HTTPServer(("127.0.0.1", 0), handler)
        except PermissionError as exc:
            self.skipTest(f"Loopback bind restricted: {exc}")
        with server:
            thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
            thread.start()
            try:
                for path, raw in snapshot(WEB).items():
                    client = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        client.request("GET", "/" + path)
                        response = client.getresponse()
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.read(), raw)
                    finally:
                        client.close()
            finally:
                server.shutdown()
                thread.join()
