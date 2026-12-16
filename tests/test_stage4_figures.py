"""Check the numbers and labels sent to the renderer against independent counts."""

import json
import unittest
from pathlib import Path

from matplotlib.collections import PathCollection
from matplotlib.colors import to_hex, to_rgba_array
from matplotlib.patches import Rectangle, Wedge

from src.visualization import charts
from src.visualization.geography import facility_map
from src.visualization.tables import aggregate, read_sources

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config/visualization.json").read_text(encoding="utf-8"))
ORDER = CONFIG["facility_order"]


class PlottedValues(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tables = aggregate(read_sources(ROOT / "build/stage3"), CONFIG)
        cls.expected = json.loads(
            (ROOT / "docs/stage_4_expected_results.json").read_text(encoding="utf-8")
        )
        cls.sizes = cls.expected["facilities"]

    def tearDown(self) -> None:
        charts.plt.close("all")

    def labels(self, group: str) -> list[str]:
        values = self.expected[group]
        return sorted(values, key=lambda k: (-values[k], k))

    def test_map_and_visible_counts(self) -> None:
        fig = facility_map(
            self.tables, CONFIG, ROOT / "assets/natural_earth_110m_europe.geojson"
        )
        ax = fig.axes[0]
        self.assertEqual(
            [t.get_text() for t in ax.texts],
            [f"{s.title()}\nn = {self.sizes[s]}" for s in ORDER],
        )
        colors = [CONFIG["facility_colors"][s].lower() for s in ORDER]
        markers = [p for p in ax.collections if isinstance(p, PathCollection)]
        self.assertEqual(
            [to_hex(to_rgba_array(p.get_facecolor())[0]) for p in markers], colors
        )
        self.assertEqual(
            len(
                {
                    p.get_sizes()[0] / self.sizes[s]
                    for s, p in zip(ORDER, markers, strict=True)
                }
            ),
            1,
        )
        fig = charts.technology_counts(self.tables, CONFIG)
        ax = fig.axes[0]
        labels = self.labels("technologies")
        self.assertEqual([t.get_text() for t in ax.get_yticklabels()], labels)
        self.assertEqual(
            {t.get_text() for t in fig.legends[0].texts}, {s.title() for s in ORDER}
        )
        segments = [p for p in ax.patches if isinstance(p, Rectangle)]
        self.assertEqual(
            [p.get_width() for p in segments],
            [
                self.expected["technology_by_facility"][s][k]
                for s in ORDER
                for k in labels
            ],
        )
        self.assertEqual(
            [to_hex(p.get_facecolor()) for p in segments],
            [color for color in colors for _ in labels],
        )
        self.assertEqual(
            [t.get_text() for t in ax.texts][-len(labels) :],
            [str(self.expected["technologies"][k]) for k in labels],
        )

    def test_manufacturers(self) -> None:
        fig = charts.manufacturers(self.tables, CONFIG)
        labels = self.labels("manufacturers")
        ax = fig.axes[0]
        self.assertEqual([t.get_text() for t in ax.get_yticklabels()], labels)
        self.assertEqual(
            [t.get_text() for t in ax.texts],
            [str(self.expected["manufacturers"][k]) for k in labels],
        )
        self.assertEqual({t.get_text() for t in fig.legends[0].texts}, set(labels))
        self.assertEqual(
            [p.get_width() for p in ax.patches if isinstance(p, Rectangle)],
            [self.expected["manufacturers"][k] for k in labels],
        )
        for slug, sub in zip(ORDER, fig.axes[1:], strict=True):
            self.assertEqual(sub.texts[-1].get_text(), f"n = {self.sizes[slug]}")
            for key, wedge, color in zip(
                labels, sub.patches, charts.MAKER_COLORS, strict=True
            ):
                assert isinstance(wedge, Wedge)
                share = (
                    self.expected["manufacturer_by_facility"][slug][key]
                    / self.sizes[slug]
                )
                self.assertAlmostEqual(
                    (wedge.theta2 - wedge.theta1) / 360, share, delta=1e-6
                )
                self.assertEqual(to_hex(wedge.get_facecolor()), color.lower())

    def test_all_heatmap_labels(self) -> None:
        for metadata in [False, True]:
            fig = charts.heatmap(self.tables, CONFIG, metadata=metadata)
            ax = fig.axes[0]
            self.assertEqual(ax.images[0].get_clim(), (0, 100))
            self.assertEqual(
                ax.images[0].get_cmap().name, "YlGn" if metadata else "Blues"
            )
            self.assertEqual(
                [t.get_text() for t in ax.get_xticklabels()],
                [f"{s.title()}\nn = {self.sizes[s]}" for s in ORDER],
            )
            labels = CONFIG["field_order"] if metadata else self.labels("technologies")
            self.assertEqual(
                [t.get_text() for t in ax.get_yticklabels()],
                [CONFIG["field_labels"].get(k, k) for k in labels],
            )
            expected = {}
            for i, key in enumerate(labels):
                for j, slug in enumerate(ORDER):
                    n = self.sizes[slug]
                    if metadata:
                        cell = self.expected["metadata_by_facility"][slug][key]
                        count = cell["Reported"] + cell["Explicitly no"]
                        n -= cell["Not applicable"]
                    else:
                        count = self.expected["technology_by_facility"][slug][key]
                    expected[j, i] = f"{round(100 * count / n)}%" if n else "N/A"
            self.assertEqual(
                {t.get_position(): t.get_text() for t in ax.texts}, expected
            )
