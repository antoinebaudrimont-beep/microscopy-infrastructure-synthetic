"""Generate Stage 4 in a fresh build directory from an intact Stage 3 snapshot."""

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from src.visualization.tables import aggregate, read_sources

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
ASSET = ROOT / "assets/natural_earth_110m_europe.geojson"
INPUTS = {
    "crawl_log.csv",
    "equipment.csv",
    "equipment_mapping.csv",
    "equipment_metadata.csv",
    "facilities.csv",
    "listing_metadata.csv",
    "normalized_listings.csv",
    "raw_listings.csv",
    "technology_associations.csv",
}


def regular(path: Path) -> Path:
    if any(p.is_symlink() for p in (path, *path.parents)) or not path.is_file():
        raise ValueError(f"expected regular file without symlinks: {path}")
    return path


def build_child(path: Path, *, fresh: bool) -> Path:
    path = ROOT / path
    if (
        path.parent != BUILD
        or not re.fullmatch(r"[\w-]+", path.name)
        or BUILD.is_symlink()
        or path.is_symlink()
    ):
        raise ValueError(f"unsafe build path: {path}")
    if fresh and path.exists():
        raise ValueError(f"output already exists: {path}")
    return path


def verify(source: Path, expected: dict[str, str]) -> None:
    if set(expected) != INPUTS:
        raise ValueError("incomplete Stage 3 hash manifest")
    for name in sorted(expected):
        digest = hashlib.sha256(regular(source / name).read_bytes()).hexdigest()
        if digest != expected[name]:
            raise ValueError(f"Stage 3 hash mismatch for {name}: {digest}")


def run(config: dict, source: Path, output: Path) -> None:
    source = build_child(source, fresh=False)
    output = build_child(output, fresh=True)
    if (
        config["schema_version"] != 1
        or config["formats"] != ["png", "pdf"]
        or config["technology_policy"] != "visible_listing_categories_only"
        or config["documentation_policy"]
        != "reported_or_explicitly_absent_among_applicable_instruments"
        or config["manufacturer_policy"]
        != "exact_normalized_manufacturer_labels; no corporate consolidation"
        or config["technology_heatmap_scale"] != [0, 100]
        or config["metadata_heatmap_scale"] != [0, 100]
    ):
        raise ValueError("unsupported visualization settings")
    hashes = config["frozen_stage3_sha256"]
    verify(source, hashes)
    tables = aggregate(read_sources(source), config)
    from src.visualization.render import render

    with TemporaryDirectory(dir=BUILD) as temp:
        staging = Path(temp)
        tables.write(staging / "tables")
        render(tables, config, staging / "figures", regular(ASSET))
        verify(source, hashes)
        staging.rename(build_child(output, fresh=True))
    print(
        f"Verified all nine Stage 3 hashes before and after generation. Wrote {output}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=Path("config/visualization.json")
    )
    parser.add_argument("--input-dir", type=Path)
    parser.add_argument("--build-dir", type=Path)
    args = parser.parse_args()
    try:
        path = ROOT / args.config
        if path.parent != ROOT / "config" or path.suffix != ".json":
            raise ValueError("select a JSON file in config/")
        config = json.loads(regular(path).read_text(encoding="utf-8"))
        run(
            config,
            args.input_dir or Path(config["input_dir"]),
            args.build_dir or Path(config["output_dir"]),
        )
    except (ValueError, KeyError, TypeError, OSError, csv.Error) as exc:
        print(f"Stage 4 failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
