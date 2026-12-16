"""Small independent examples for the plotting relations and output guard."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import create_figures as cli
from src.visualization.tables import Sources, aggregate

CONFIG = json.loads(
    (cli.ROOT / "config/visualization.json").read_text(encoding="utf-8")
)


class Aggregation(unittest.TestCase):
    def setUp(self) -> None:
        self.config = CONFIG | {"facility_order": ["nova"], "field_order": ["camera"]}
        self.data: Sources = {
            "facilities": [
                {
                    "facility_slug": "nova",
                    "name": "Example",
                    "city": "Milan",
                    "country": "Italy",
                }
            ],
            "equipment": [
                {
                    "equipment_id": i,
                    "facility_slug": "nova",
                    "manufacturer": maker,
                    "station_label": i,
                    "technology_tags": tags,
                }
                for i, maker, tags in [
                    ("a", "Olympus", '["A", "B"]'),
                    ("b", "Evident", '["B"]'),
                ]
            ],
            "technology_associations": [
                {"equipment_id": i, "technology": t}
                for i, t in [("a", "B"), ("b", "B"), ("a", "A")]
            ],
            "equipment_metadata": [
                {"equipment_id": i, "field": "camera", "status": status}
                for i, status in [("a", "Not applicable"), ("b", "Explicitly no")]
            ],
        }

    def test_denominators_and_altered_values(self) -> None:
        tables = aggregate(self.data, self.config)
        self.assertEqual(
            tables.technology_by_facility,
            [("nova", "B", 2, 2, 100), ("nova", "A", 1, 2, 50)],
        )
        self.assertEqual(
            tables.manufacturer_by_facility,
            [("nova", "Evident", 1, 2, 50), ("nova", "Olympus", 1, 2, 50)],
        )
        self.assertEqual(tables.metadata_by_facility[0][-3:], (1, 1, 100))
        self.data["equipment"][1]["manufacturer"] = "Olympus"
        self.data["equipment"][1]["technology_tags"] = '["A"]'
        self.data["technology_associations"][1]["technology"] = "A"
        self.data["equipment_metadata"][1]["status"] = "Not reported"
        changed = aggregate(self.data, self.config)
        self.assertEqual(
            changed.manufacturer_by_facility, [("nova", "Olympus", 2, 2, 100)]
        )
        self.assertEqual(changed.technology_by_facility[0], ("nova", "A", 2, 2, 100))
        self.assertEqual(changed.metadata_by_facility[0][-3:], (1, 0, 0))

    def test_no_applicable_instruments(self) -> None:
        self.data["equipment_metadata"][1]["status"] = "Not applicable"
        cell = aggregate(self.data, self.config).metadata_by_facility[0]
        self.assertEqual(cell[-3:], (0, 0, None))

    def test_invalid_keys_and_status(self) -> None:
        for table, field, value in [
            ("equipment", "facility_slug", "other"),
            ("equipment", "station_label", "b"),
            ("equipment", "equipment_id", "b"),
            ("equipment", "manufacturer", ""),
            ("technology_associations", "equipment_id", "unknown"),
            ("technology_associations", "technology", "A"),
            ("equipment_metadata", "status", "no"),
            ("equipment_metadata", "field", "unknown"),
            ("equipment_metadata", "equipment_id", "missing"),
        ]:
            with self.subTest(table=table, field=field), self.assertRaises(ValueError):
                data = deepcopy(self.data)
                data[table][0][field] = value
                aggregate(data, self.config)

    def test_incomplete_or_duplicate_relations(self) -> None:
        for name in self.data:
            for delta in (-1, 1):
                with (
                    self.subTest(table=name, delta=delta),
                    self.assertRaises(ValueError),
                ):
                    data = deepcopy(self.data)
                    if delta < 0:
                        data[name].pop()
                    else:
                        data[name].append(data[name][0])
                    aggregate(data, self.config)


class Safety(unittest.TestCase):
    def test_paths_and_hashes(self) -> None:
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            build = root / "build"
            build.mkdir()
            (build / "occupied").mkdir()
            (build / "link").symlink_to(root)
            with patch.object(cli, "BUILD", build), patch.object(cli, "ROOT", root):
                for name in [
                    "outside",
                    "build/../outside",
                    "build/link",
                    "build/occupied",
                    "build/nested/run",
                ]:
                    with self.assertRaises(ValueError):
                        cli.build_child(Path(name), fresh=True)
                with self.assertRaises(ValueError):
                    cli.regular(build / "link/file")
            for name in cli.INPUTS:
                (build / name).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                cli.verify(build, CONFIG["frozen_stage3_sha256"])
