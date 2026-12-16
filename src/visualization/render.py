"""Export both formats from each figure and release the artists."""

from pathlib import Path

import matplotlib as mpl

from .charts import (
    COUNTS,
    FIELDS,
    INK,
    MAKERS,
    MAP,
    PROFILE,
    heatmap,
    manufacturers,
    plt,
    technology_counts,
)
from .geography import facility_map
from .tables import Tables


def render(tables: Tables, config: dict, directory: Path, geometry: Path) -> None:
    directory.mkdir()
    with mpl.rc_context(
        {
            "font.family": config["font_family"],
            "text.color": INK,
            "xtick.color": INK,
            "ytick.color": INK,
            "pdf.fonttype": 42,
            "axes.grid": False,
            "savefig.facecolor": "white",
        }
    ):
        plots = {
            MAP: lambda: facility_map(tables, config, geometry),
            COUNTS: lambda: technology_counts(tables, config),
            PROFILE: lambda: heatmap(tables, config, metadata=False),
            MAKERS: lambda: manufacturers(tables, config),
            FIELDS: lambda: heatmap(tables, config, metadata=True),
        }
        for key, draw in plots.items():
            fig = draw()
            try:
                for fmt in config["formats"]:
                    metadata = {"CreationDate": None} if fmt == "pdf" else {}
                    fig.savefig(
                        directory / f"{key}.{fmt}",
                        dpi=config["png_dpi"],
                        metadata=metadata,
                    )
            finally:
                plt.close(fig)
