"""Static map using local, reviewed Natural Earth geometry."""

import hashlib
import json
from math import asinh, degrees, radians, tan
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.patches import PathPatch
from matplotlib.path import Path as PlotPath

from .charts import MAP, SLATE, frame
from .tables import Tables

# Horizontal label offsets in points, relative to each projected city center.
OFFSETS = {
    "aurora": -19,
    "meridian": -18,
    "helix": -21,
    "nova": 17,
    "atlas": 19,
    "horizon": 16,
    "prism": 18,
    "spectrum": -20,
}


def mercator(latitude: float) -> float:
    return degrees(asinh(tan(radians(latitude))))


def facility_map(tables: Tables, config: dict, geometry: Path) -> Figure:
    extent = config["map_extent"]
    sites = tables.facility_counts
    total = sum(s.equipment_count for s in sites)
    if not config["figure_titles"][MAP].startswith(f"{total} simulated instruments "):
        raise ValueError("map title disagrees with equipment total")
    fig = frame(config, MAP, "Simulated facility locations", 9)
    ax = fig.add_axes((0.045, 0.171, 0.604, 0.716))
    ax.set_aspect("equal")
    ax.set_xlim(extent["west"], extent["east"])
    ax.set_ylim(mercator(extent["south"]), mercator(extent["north"]))
    ax.set_facecolor("#DEEDF4")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines[:].set_visible(False)
    raw = geometry.read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "e05cea9f02e2e1a7fbb715f3cabdde63efa560c2b1906080ddff8c43d1c5fb16"
    ):
        raise ValueError("unexpected Natural Earth geometry")
    asset = json.loads(raw)
    for feature in asset["features"]:
        shape = feature["geometry"]
        coords = shape["coordinates"]
        if shape["type"] == "Polygon":
            rings = [
                PlotPath([(x, mercator(y)) for x, y in ring], closed=True)
                for ring in coords
            ]
            ax.add_patch(
                PathPatch(
                    PlotPath.make_compound_path(*rings),
                    facecolor="#F7F6F1",
                    edgecolor="#ACBFC9",
                    lw=0.65,
                )
            )
        elif shape["type"] == "LineString":
            ax.plot(
                [x for x, y in coords],
                [mercator(y) for x, y in coords],
                color="#ACBFC9",
                lw=0.65,
            )
        else:
            raise ValueError("unsupported geometry")

    for i, site in enumerate(sites):
        slug = site.facility_slug
        color = config["facility_colors"][slug]
        x, y = site.longitude, mercator(site.latitude)
        n = site.equipment_count
        ax.scatter(
            x, y, s=28 * n, color=color, edgecolors="white", linewidths=1.4, zorder=3
        )
        dx = OFFSETS[slug]
        ax.annotate(
            f"{slug.title()}\nn = {n}",
            (x, y),
            xytext=(dx, 0),
            textcoords="offset points",
            ha="left" if dx > 0 else "right",
            va="center",
            fontsize=10.5,
            bbox={"fc": "white", "ec": "none", "alpha": 0.92, "pad": 2},
        )
        baseline = 0.84 - i * 0.09
        fig.text(0.678, baseline, "●", color=color, fontsize=14)
        fig.text(0.706, baseline, site.name, fontsize=11.5, weight="bold")
        fig.text(
            0.706,
            baseline - 0.029,
            f"{site.city}, {site.country}",
            fontsize=11,
            color=SLATE,
        )
    fig.text(
        0.045,
        0.113,
        "Locations are simulated assignments at real city centers. Circle area is proportional to the instrument count.",
        fontsize=11,
    )
    fig.text(
        0.045,
        0.078,
        "Made with Natural Earth  /  1:110 million land and national boundaries",
        color=SLATE,
        fontsize=10,
    )
    return fig
