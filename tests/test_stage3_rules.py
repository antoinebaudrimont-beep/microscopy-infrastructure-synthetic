"""Small examples independent of the generated inventory."""

import json
import socket
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import requests
from bs4 import BeautifulSoup

from run_pipeline import destination
from src.acquisition import Row, crawl, listings
from src.inventory import integrate, normalize
from src.metadata import decode, extract, wavelengths
from src.transport import fetch, serve, snapshot, target

FIELDS = ["illumination", "wavelengths", "camera", "other_detector", "objectives"]
SETTINGS = {
    "transport": "loopback_http",
    "bind_host": "127.0.0.1",
    "port": 0,
    "entrypoint": "index.html",
    "timeout_seconds": 2,
}


def sample(key: str, name: str, technical: str) -> Row:
    return {
        "raw_id": key,
        "display_name_raw": name,
        "facility_slug": "lab",
        "category_raw": "Imaging",
        "technical_text_raw": technical,
    }


class Rules(unittest.TestCase):
    def test_station_and_evidence_union(self) -> None:
        a = sample("A", "ZEISS Test Model (Station 7)", "Optical camera — s-CMOS")
        b = sample(
            "B",
            "Station 07 - Test Model by Zeiss",
            "Other detectors — No additional detectors",
        )
        c = sample("C", "Zeiss Test Model (Station 8)", "")
        d = sample(
            "D", "Zeiss Test Model (Station 07)", "The optical camera uses sCMOS."
        )
        b["category_raw"] = "Survey"
        tables = integrate([a, b, c, d], FIELDS)
        self.assertEqual(len(tables["equipment"]), 2)
        self.assertEqual(len(tables["technology_associations"]), 3)
        links = {r["raw_id"]: r["equipment_id"] for r in tables["equipment_mapping"]}
        self.assertEqual(links["A"], links["B"])
        self.assertNotEqual(links["A"], links["C"])
        rows = {
            (r["equipment_id"], r["field"]): r for r in tables["equipment_metadata"]
        }
        self.assertEqual(rows[links["C"], "camera"]["status"], "Not reported")
        self.assertEqual(rows[links["A"], "camera"]["evidence_raw_ids"], '["A","D"]')
        self.assertEqual(rows[links["A"], "other_detector"]["status"], "Explicitly no")
        self.assertEqual(
            rows[links["A"], "other_detector"]["evidence_raw_ids"], '["B"]'
        )

    def test_conflicts(self) -> None:
        name = "FEI Sample (Station 42)"
        a = sample("A", name, "Optical camera — CMOS")
        for value in (
            "sCMOS",
            "No optical camera installed",
            "Not applicable to electron microscopy",
        ):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, "conflicting camera"),
            ):
                integrate([a, sample("B", name, "Optical camera — " + value)], FIELDS)
        with self.assertRaisesRegex(ValueError, "conflicting names"):
            integrate([a, sample("B", name.replace("Sample", "Another"), "")], FIELDS)
        with self.assertRaisesRegex(ValueError, "manufacturer"):
            normalize(sample("C", "Unrecognized Brand (Station 3)", ""))

    def test_units_and_tuples(self) -> None:
        bands = wavelengths(
            "STED depletion=0.735 µm · Continuous excitation tuning: 0.72 µm – 940 nm · Discrete excitation: 0.503µm / 591 nm"
        )
        self.assertEqual(
            bands,
            {
                "excitation_nm": [503, 591],
                "excitation_ranges_nm": [[720, 940]],
                "sted_depletion_nm": [735],
            },
        )
        _, objectives = decode(
            "objectives",
            "80 × , NA 1.24, water + 12x / NA=0.51 / air + 45× oil (NA 1.32)",
        )
        self.assertEqual(
            json.loads(objectives),
            [
                {
                    "magnification": 80,
                    "numerical_aperture": 1.24,
                    "immersion_medium": "water",
                },
                {
                    "magnification": 12,
                    "numerical_aperture": 0.51,
                    "immersion_medium": "air",
                },
                {
                    "magnification": 45,
                    "numerical_aperture": 1.32,
                    "immersion_medium": "oil",
                },
            ],
        )
        row = sample(
            "X",
            "",
            "No additional detectors. The optical camera uses CMOS. Light is supplied by White LED.",
        )
        self.assertEqual(
            [r["status"] for r in extract(row, FIELDS)],
            ["Reported", "Not reported", "Reported", "Explicitly no", "Not reported"],
        )

    def test_invalid_statements(self) -> None:
        for content in [
            "Optical camera — unknown",
            "Wavelengths — Discrete excitation: 13 mW",
            "Wavelengths — Continuous excitation tuning: 850–500 nm",
            "Objectives — 5x oil",
            "Camera data pending",
            "Illumination —",
            "Other detectors — PMT Other detectors — PMT",
        ]:
            with (
                self.subTest(content=content),
                self.assertRaisesRegex(ValueError, "bad-input"),
            ):
                extract(sample("bad-input", "", content), FIELDS)
        for markup in [
            "<section></section>",
            '<div id="x"></div>',
            '<article id="x"></article>' * 2,
        ]:
            with self.assertRaises(ValueError):
                listings(BeautifulSoup(markup, "html.parser"), "example.html", "lab")


class LocalAcquisition(unittest.TestCase):
    def test_changed_visible_input_and_cycle(self) -> None:
        index = b'<main><article><a href="lab/index.html">Demo</a><div>City, Country</div></article></main>'
        for nm in (511, 523):
            page = f"""<h1>Demo</h1><p class="location">City, Country</p>
            <main><a href="index.html">Again</a>
            <section id="unique"><h2>EVID. Trial (Station 2)</h2>
            <p class="category">Survey</p><p>The wavelength settings are Discrete excitation: {nm} nm.</p>
            <p hidden>Other detectors — PMT</p></section></main>"""
            with serve(
                {"index.html": index, "lab/index.html": page.encode()}, SETTINGS
            ) as origin:
                _, log, raw = crawl(origin, SETTINGS)
            self.assertEqual(len(log), 2)
            self.assertEqual(normalize(raw[0])["manufacturer"], "Evident")
            values = {r["field"]: r for r in extract(raw[0], FIELDS)}
            self.assertEqual(
                json.loads(values["wavelengths"]["value_json"])["excitation_nm"], [nm]
            )
            self.assertEqual(values["other_detector"]["status"], "Not reported")

    def test_failed_http_and_shutdown(self) -> None:
        with (
            self.assertRaisesRegex(ValueError, "missing.html: HTTP 404"),
            serve({}, SETTINGS) as origin,
            requests.Session() as session,
        ):
            fetch(session, origin, "missing.html", 2)
        with socket.socket() as sock:
            sock.settimeout(1)
            self.assertNotEqual(
                sock.connect_ex(("127.0.0.1", int(origin.rsplit(":", 1)[1]))), 0
            )
        with requests.Session() as session:
            with (
                patch.object(session, "get", side_effect=requests.Timeout),
                self.assertRaisesRegex(ValueError, "HTTP acquisition failed"),
            ):
                fetch(session, origin, "index.html", 1)
            with (
                patch.object(session, "get") as get,
                self.assertRaisesRegex(ValueError, "HTTP 302"),
            ):
                get.return_value.status_code = 302
                fetch(session, origin, "index.html", 1)
            self.assertFalse(get.call_args.kwargs["allow_redirects"])

    def test_unsafe_inputs_and_outputs(self) -> None:
        for href in [
            "https://example.invalid/x.html",
            "//outside/index.html",
            "../x.html",
            "%2e%2e/x.html",
            "/x.html",
            "a\\b.html",
        ]:
            with self.assertRaises(ValueError):
                target("index.html", href)
        with (
            TemporaryDirectory() as tmp,
            patch.object(Path, "cwd", return_value=Path(tmp).resolve()),
        ):
            root = Path(tmp).resolve() / "websites"
            root.mkdir()
            (root / "index.html").write_bytes(b"demo")
            with self.assertRaisesRegex(ValueError, "checksum"):
                snapshot(root, {"index.html": "changed"})
            (root / "alias.html").symlink_to(root / "index.html")
            with self.assertRaisesRegex(ValueError, "symlink"):
                snapshot(root, {})
            build = Path(tmp).resolve() / "build"
            build.mkdir()
            (build / "linked").symlink_to(root)
            (build / "used").mkdir()
            (build / "used" / "keep").write_bytes(b"safe")
            for path in [
                "websites",
                "build/linked",
                "build/used",
                "build/../websites",
                "data",
            ]:
                with self.assertRaises(ValueError):
                    destination(Path(path))
            self.assertEqual((build / "used" / "keep").read_bytes(), b"safe")
