"""Stage 3 production CLI. Evaluation runs separately."""

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from src.acquisition import Row, crawl
from src.inventory import integrate
from src.metadata import ABSENT, INAPPLICABLE, LABELS, MISSING, REPORTED
from src.transport import serve, snapshot


def destination(path: Path) -> Path:
    base = Path.cwd() / "build"
    out = Path.cwd() / path
    if (
        base.is_symlink()
        or out.parent != base
        or out.is_symlink()
        or not re.fullmatch(r"[\w-]+", out.name)
    ):
        raise ValueError(f"choose a direct child of build/: {path}")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"output must be new or empty: {path}")
    return out


def write_tables(out: Path, tables: dict[str, list[Row]]) -> None:
    out.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        for name, rows in tables.items():
            if not rows:
                raise ValueError(f"empty table {name}")
            with (Path(temp) / f"{name}.csv").open(
                "x", encoding="utf-8", newline=""
            ) as stream:
                writer = csv.DictWriter(
                    stream, fieldnames=list(rows[0]), lineterminator="\n"
                )
                writer.writeheader()
                writer.writerows(rows)
        Path(temp).rename(destination(out))


def run(config: dict, path: Path) -> None:
    out = destination(path)
    settings = config["input"]
    fields = config["fields"]
    if (
        fields != list(LABELS.values())
        or config["statuses"] != [REPORTED, ABSENT, MISSING, INAPPLICABLE]
        or config["identity_key"] != ["facility_slug", "station_label"]
        or config["technology_policy"] != "visible_listing_categories_only"
        or config["documentation_policy"]
        != "reported_or_explicitly_absent_among_applicable_instruments"
        or config["conflict_policy"] != "fail_and_report"
        or config["schema_version"] != 1
    ):
        raise ValueError("unsupported extraction policy or schema")
    root = Path(settings["site_root"])
    if root.absolute() != Path.cwd() / "websites":
        raise ValueError("expected websites/ under the project root")
    hashes = config["frozen_websites_sha256"]
    files = snapshot(root, hashes)
    with serve(files, settings) as origin:
        facilities, log, raw = crawl(origin, settings)
    fetched = {row["source_path"]: row["sha256"] for row in log}
    if fetched != {p: d for p, d in hashes.items() if p.endswith(".html")}:
        raise ValueError(
            f"incomplete HTTP coverage: {sorted(set(hashes) - set(fetched))}"
        )
    tables = dict(
        facilities=facilities, crawl_log=log, raw_listings=raw, **integrate(raw, fields)
    )
    snapshot(root, hashes)
    write_tables(out, tables)
    for name, rows in tables.items():
        print(f"{name}: {len(rows)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/extraction.json"))
    parser.add_argument("--build-dir", type=Path)
    args = parser.parse_args()
    try:
        path = args.config.absolute()
        if path.suffix != ".json" or any(p.is_symlink() for p in (path, *path.parents)):
            raise ValueError(f"expected a regular JSON configuration: {path}")
        config = json.loads(path.read_text(encoding="utf-8"))
        run(config, args.build_dir or Path(config["output_dir"]))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Stage 3 failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
