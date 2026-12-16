"""Generate the Stage 2 static fixtures and a separate evaluation manifest."""

import argparse
import csv
import io
import json
import random
import re
from collections import Counter, defaultdict
from hashlib import sha256
from html import escape
from pathlib import Path
from typing import Any

from .html_templates import (
    LABELS,
    Entry,
    display_name,
    format_group,
    link,
    menu,
    page,
    records,
)

Row = dict[str, str]
Files = dict[str, bytes]
INPUTS = {
    "facilities.csv",
    "listing_truth.csv",
    "reporting_truth.csv",
    "equipment_truth.csv",
}


def verify(directory: Path, hashes: Row) -> None:
    if set(hashes) != INPUTS:
        raise ValueError("Expected the four Stage 1 hashes")
    for name, digest in hashes.items():
        path = directory / name
        if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen input mismatch: {path}")


def read_rows(path: Path) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def site_pages(
    layout: str, entries: list[Entry], size: int
) -> dict[str, tuple[str, list[Entry]]]:
    """Pair each page body with just its authoritative records."""
    pages: dict[str, tuple[str, list[Entry]]] = {}
    if layout in {"cards_detail", "instrument_pages"}:
        previews = []
        for entry in entries:
            path = f"instrument-{entry.number:02}.html"
            previews.append(link(path, entry.name))
            pages[path] = records(layout, [entry]), [entry]
        pages["index.html"] = menu(previews, layout == "cards_detail"), []
    elif layout == "category_pages":
        links = []
        for i, category in enumerate(sorted({e.category for e in entries}), 1):
            path = f"category-{i:02}.html"
            group = [e for e in entries if e.category == category]
            pages[path] = f"<h2>{category}</h2>\n" + records(layout, group), group
            links.append(link(path, category))
        pages["index.html"] = menu(links), []
    elif layout == "pagination":
        groups = [entries[i : i + size] for i in range(0, len(entries), size)]
        paths = ["index.html"] + [f"page-{n}.html" for n in range(2, len(groups) + 1)]
        for i, group in enumerate(groups):
            controls = []
            if i:
                controls.append(link(paths[i - 1], "Previous"))
            controls.append(f"<span>Page {i + 1} of {len(groups)}</span>")
            if i + 1 < len(groups):
                controls.append(link(paths[i + 1], "Next"))
            pages[paths[i]] = (
                f"<nav>{''.join(controls)}</nav>\n" + records(layout, group),
                group,
            )
    else:
        pages["index.html"] = records(layout, entries), entries
    return pages


def render(config: dict[str, Any], truth: Path) -> tuple[Files, Files]:
    facilities = {f["facility_id"]: f for f in read_rows(truth / "facilities.csv")}
    listings = read_rows(truth / "listing_truth.csv")
    reports = read_rows(truth / "reporting_truth.csv")
    if (
        len(facilities) != config["site_count"]
        or len(listings) != config["listing_count"]
        or Counter(r["status"] for r in reports) != config["expected_status_counts"]
        or config["required_fields"] != list(LABELS)
        or config["technology_visibility"] != "listing_category_only"
    ):
        raise ValueError("Stage 2 contract mismatch")
    facts: dict[str, dict[str, Row]] = defaultdict(dict)
    for row in reports:
        facts[row["listing_id"]][row["field"]] = row

    website = {"style.css": Path(__file__).with_name("style.css").read_bytes()}
    manifest = io.StringIO(newline="")
    writer = csv.writer(manifest, lineterminator="\n")
    writer.writerow(["listing_id", "equipment_id", "relative_path", "anchor"])
    notice = config["fiction_notice"]
    links = []
    rng = random.Random(config["seed"])
    mapped: set[str] = set()
    for site in config["facilities"]:
        fid, slug = site["facility_id"], site["slug"]
        facility = facilities[fid]
        if (
            not re.fullmatch("[a-z]+", slug)
            or site["html_layout"] != facility["html_layout"]
        ):
            raise ValueError(f"Invalid site: {slug}")
        name = escape(facility["name"])
        location = escape(f"{facility['city']}, {facility['country']}")
        links.append(link(f"{slug}/index.html", name) + f"<div>{location}</div>")
        rows = [r for r in listings if r["facility_id"] == fid]
        if len(rows) != site["expected_listings"]:
            raise ValueError(f"Listing quota mismatch: {slug}")
        rng.shuffle(rows)
        entries = []
        for number, row in enumerate(rows, 1):
            groups = facts[row["listing_id"]]
            visible = []
            for field, label in LABELS.items():
                group = groups[field]
                if group["status"] != "Not reported":
                    visible.append(
                        (
                            label,
                            format_group(
                                field,
                                group["status"],
                                group["value_json"],
                                slug,
                                number,
                            ),
                        )
                    )
            entries.append(
                Entry(
                    number,
                    display_name(row["display_name"], slug),
                    escape(row["technology_category"]),
                    visible,
                )
            )
        pages = site_pages(site["template"], entries, site.get("page_size", 0))
        for filename, (body, authoritative) in pages.items():
            path = f"{slug}/{filename}"
            if path in website:
                raise ValueError(f"Repeated path: {path}")
            nav = [link("../index.html", "All facilities")]
            if filename != "index.html":
                nav.append(link("index.html", "Site index"))
            website[path] = page(name, location, notice, body, nav).encode()
            for entry in authoritative:
                row = rows[entry.number - 1]
                writer.writerow(
                    [row["listing_id"], row["equipment_id"], path, entry.anchor]
                )
                mapped.add(row["listing_id"])
    if len(mapped) != len(listings):
        raise ValueError("Incomplete listing map")
    website["index.html"] = page(
        "Microscopy inventories", "Fictional facilities", notice, menu(links, True), []
    ).encode()
    return website, {"listing_locations.csv": manifest.getvalue().encode()}


def checked_path(path: Path) -> Path:
    absolute = path.absolute()
    if ".." in absolute.parts or any(
        p.is_symlink() for p in (absolute, *absolute.parents)
    ):
        raise ValueError(f"Unsafe path: {path}")
    return absolute.resolve()


def preflight(root: Path, files: Files) -> None:
    """Only reuse empty directories or byte-identical generated trees."""
    if not root.exists():
        return
    if not root.is_dir():
        raise ValueError(f"Expected directory: {root}")
    allowed_dirs = {Path(name).parent for name in files}
    existing = set()
    pending = list(root.iterdir())
    while pending:
        path = pending.pop()
        rel = path.relative_to(root)
        if path.is_symlink():
            raise ValueError(f"Symlink: {path}")
        if path.is_dir() and rel in allowed_dirs:
            pending.extend(path.iterdir())
            continue
        key = rel.as_posix()
        if key not in files or not path.is_file() or path.read_bytes() != files[key]:
            raise ValueError(f"Unrelated or changed content: {path}")
        existing.add(key)
    if existing and existing != set(files):
        raise ValueError(f"Incomplete output: {root}")


def generate(
    config_path: Path, truth_dir: Path, output_dir: Path, evaluation_dir: Path
) -> None:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    roots = [checked_path(p) for p in (truth_dir, output_dir, evaluation_dir)]
    # Treat case variants conservatively even before the directories exist.
    folded = [Path(str(p).casefold()) for p in roots]
    for i, root in enumerate(folded):
        for other in folded[:i]:
            if root.is_relative_to(other) or other.is_relative_to(root):
                raise ValueError(f"Overlapping paths: {other}, {root}")
    truth, output, evaluation = roots
    verify(truth, config["ground_truth_sha256"])
    website, manifest = render(config, truth)
    preflight(output, website)
    preflight(evaluation, manifest)
    for root, files in ((output, website), (evaluation, manifest)):
        for name, content in files.items():
            target = root / name
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(content)
    verify(truth, config["ground_truth_sha256"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/websites.json"))
    for name in ("truth-dir", "output-dir", "evaluation-dir"):
        parser.add_argument(f"--{name}", type=Path)
    args = parser.parse_args()
    defaults = json.loads(args.config.read_text(encoding="utf-8"))
    generate(
        args.config,
        args.truth_dir or Path(defaults["input_dir"]),
        args.output_dir or Path(defaults["site_root"]),
        args.evaluation_dir or Path(defaults["evaluation_dir"]),
    )


if __name__ == "__main__":
    main()
