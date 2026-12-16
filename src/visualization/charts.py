"""Static analytical figures. All plotted values come from the exported grids."""

from collections.abc import Sequence

import matplotlib as mpl

mpl.use("Agg")

from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.colors import Normalize, to_rgb
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from .tables import Tables

INK = "#182634"
SLATE = "#45596A"
MAKER_COLORS = (
    "#254E77",
    "#DB8147",
    "#369889",
    "#99547A",
    "#D8B43D",
    "#85BDE3",
    "#7863A1",
    "#A2C865",
)
MAP = "figure1_europe_facilities"
COUNTS = "figure2_technologies_by_facility"
PROFILE = "figure3_technologies_percentage_by_facility"
MAKERS = "figure4_manufacturer_distribution"
FIELDS = "figure5_metadata_completeness"


def contrast(color: str | tuple) -> str:
    rgb = to_rgb(color)
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    luminance = sum(c * w for c, w in zip(linear, (0.2126, 0.7152, 0.0722)))
    return "black" if luminance > 0.179 else "white"


def frame(config: dict, key: str, section: str, height: float) -> Figure:
    fig = plt.figure(figsize=(12, height), facecolor="white")
    fig.text(
        0.045,
        1 - 0.36 / height,
        f"FIGURE {key[6]}     /     {section.upper()}",
        fontsize=10,
        color=SLATE,
        weight="bold",
    )
    fig.text(
        0.045,
        1 - 0.83 / height,
        config["figure_titles"][key],
        fontsize=21,
        weight="normal",
    )
    fig.add_artist(
        Line2D(
            [0.045, 0.955],
            [0.55 / height] * 2,
            transform=fig.transFigure,
            color="#CCD5DE",
            lw=0.8,
        )
    )
    fig.text(0.045, 0.245 / height, config["source_note"], fontsize=10, color=SLATE)
    return fig


def bar_axes(ax: Axes, labels: Sequence[str], totals: list[int]) -> None:
    ax.set_yticks(range(len(labels)), labels)
    ax.set_ylim(len(labels) - 0.5, -0.5)
    ax.set_xlim(0, max(totals) * 1.07)
    ax.set_xticks([])
    ax.tick_params(length=0, pad=10, labelsize=12)
    ax.spines[:].set_visible(False)
    for i, n in enumerate(totals):
        ax.annotate(
            str(n),
            (n, i),
            xytext=(7, 0),
            textcoords="offset points",
            va="center",
            fontsize=12,
        )


def legend(fig: Figure, labels: list[str], colors: Sequence[str], y: float) -> None:
    # Matplotlib fills legend columns first. Read the resulting rows left to right.
    order = [i for j in range(4) for i in (j, j + 4)]
    handles = [Patch(color=colors[i], label=labels[i]) for i in order]
    fig.legend(
        handles=handles,
        loc="center",
        bbox_to_anchor=(0.5, y),
        ncols=4,
        frameon=False,
        handlelength=1.1,
        columnspacing=2.8,
        labelspacing=0.85,
        fontsize=11,
    )


def technology_counts(tables: Tables, config: dict) -> Figure:
    fig = frame(config, COUNTS, "Visible technology categories", 8)
    ax = fig.add_axes((0.267, 0.192, 0.693, 0.54))
    rows = tables.technology_by_facility
    labels = list(dict.fromkeys(r.technology for r in rows))
    slugs = config["facility_order"]
    colors = [config["facility_colors"][s] for s in slugs]
    legend(fig, [s.title() for s in slugs], colors, 0.81)
    left = [0] * len(labels)
    for slug, color in zip(slugs, colors):
        values = [r.equipment_count for r in rows if r.facility_slug == slug]
        ax.barh(
            range(len(labels)),
            values,
            left=left,
            height=0.72,
            color=color,
            ec="white",
            lw=0.7,
        )
        for i, n in enumerate(values):
            if n >= 2:
                ax.text(
                    left[i] + n / 2,
                    i,
                    str(n),
                    ha="center",
                    va="center",
                    fontsize=10,
                    color=contrast(color),
                )
            left[i] += n
    bar_axes(ax, labels, left)
    fig.text(
        0.045,
        0.112,
        f"One instrument may appear in several categories. The bars count {sum(left)} visible instrument-category pairs.",
        fontsize=11,
    )
    return fig


def manufacturers(tables: Tables, config: dict) -> Figure:
    rows = tables.manufacturer_by_facility
    labels = list(dict.fromkeys(r.manufacturer for r in rows))
    totals = [
        sum(r.equipment_count for r in rows if r.manufacturer == label)
        for label in labels
    ]
    share = 100 * sum(totals[:2]) / sum(totals)
    title = (
        f"{labels[0]} and {labels[1]} represent {share:.0f}% of simulated instruments"
    )
    if title != config["figure_titles"][MAKERS] or len(labels) != len(MAKER_COLORS):
        raise ValueError("manufacturer title or palette disagrees with data")
    fig = frame(config, MAKERS, "Manufacturer counts and facility shares", 10)
    ax = fig.add_axes((0.25, 0.593, 0.705, 0.29))
    ax.barh(range(len(labels)), totals, color="#72777D", height=0.68)
    bar_axes(ax, labels, totals)
    legend(fig, labels, MAKER_COLORS, 0.525)
    for i, site in enumerate(tables.facility_counts):
        x, y = 0.155 + (i % 4) * 0.23, 0.354 - (i // 4) * 0.202
        sub = fig.add_axes((x - 0.07, y - 0.084, 0.14, 0.168))
        counts = [
            r.equipment_count for r in rows if r.facility_slug == site.facility_slug
        ]
        sub.pie(
            counts,
            startangle=90,
            counterclock=False,
            colors=list(MAKER_COLORS),
            radius=1.20,
            wedgeprops={"width": 0.38, "edgecolor": "white", "linewidth": 0.8},
        )
        sub.text(
            0, 0, f"n = {site.equipment_count}", ha="center", va="center", fontsize=12
        )
        fig.text(
            x,
            y + 0.09,
            site.facility_slug.title(),
            ha="center",
            fontsize=12,
            weight="bold",
        )
    return fig


def heatmap(tables: Tables, config: dict, *, metadata: bool) -> Figure:
    cells: dict[tuple[str, str], float | None]
    if metadata:
        fig = frame(config, FIELDS, "Documentation among applicable instruments", 6.6)
        cells = {
            (r.facility_slug, r.field): r.documentation_pct
            for r in tables.metadata_by_facility
        }
        labels = config["field_order"]
        names = [config["field_labels"][field] for field in labels]
        scale, palette = config["metadata_heatmap_scale"], "YlGn"
        bottom, top = 0.355, 0.712
        fig.text(
            0.045,
            0.174,
            "Percentages use only applicable instruments. N/A means no instrument at that facility was applicable.",
            fontsize=11,
        )
        fig.text(
            0.045,
            0.125,
            "Reported values and explicit absences both count as documentation. Coverage does not measure component presence.",
            fontsize=10.5,
        )
    else:
        fig = frame(config, PROFILE, "Instruments with a visible category", 8.5)
        cells = {
            (r.facility_slug, r.technology): r.representation_pct
            for r in tables.technology_by_facility
        }
        labels = names = list(
            dict.fromkeys(r.technology for r in tables.technology_by_facility)
        )
        scale, palette = config["technology_heatmap_scale"], "Blues"
        bottom, top = 0.26, 0.77
        fig.text(
            0.045,
            0.105,
            "Each percentage uses all instruments at that facility. Columns can exceed 100% because multiple categories can apply.",
            fontsize=10.7,
        )
    ax = fig.add_axes(
        (
            0.26 if not metadata else 0.215,
            bottom,
            0.695 if not metadata else 0.74,
            top - bottom,
        )
    )
    sites = tables.facility_counts
    matrix = [[cells[s.facility_slug, label] for s in sites] for label in labels]
    cmap = mpl.colormaps[palette].with_extremes(bad="#DDE1E5")
    norm = Normalize(*scale)
    image = ax.imshow(
        [[float("nan") if x is None else x for x in row] for row in matrix],
        cmap=cmap,
        norm=norm,
        aspect="auto",
        interpolation="nearest",
    )
    ax.set_yticks(range(len(labels)), names, fontsize=11.5)
    ax.set_xticks(
        range(len(sites)),
        [f"{s.facility_slug.title()}\nn = {s.equipment_count}" for s in sites],
        fontsize=11,
    )
    ax.xaxis.tick_top()
    ax.tick_params(length=0, pad=9)
    ax.spines[:].set_visible(False)
    for i, row in enumerate(matrix):
        for j, value in enumerate(row):
            label = "N/A" if value is None else f"{value:.0f}%"
            color = INK if value is None else contrast(cmap(norm(value)))
            ax.text(j, i, label, ha="center", va="center", color=color, fontsize=12)
        ax.axhline(i + 0.5, color="white", lw=1.6)
    for j in range(len(sites) - 1):
        ax.axvline(j + 0.5, color="white", lw=1.6)
    cax = fig.add_axes((0.315, bottom - 0.062, 0.37, 0.017))
    bar = fig.colorbar(
        image, cax=cax, orientation="horizontal", ticks=range(0, 101, 25), format="%d%%"
    )
    bar.outline.set_visible(False)
    cax.tick_params(length=0, labelsize=10)
    return fig
