"""Discover sites, traverse visible catalogue links and preserve source fragments."""

import re
from collections import deque

import requests
from bs4 import Tag

from .transport import fetch, target

Row = dict[str, str]


def one(node: Tag, selector: str) -> Tag:
    matches = node.select(selector)
    if len(matches) != 1:
        raise ValueError(f"expected one {selector}, found {len(matches)}")
    return matches[0]


def text(node: Tag) -> str:
    return node.get_text(" ", strip=True)


def record(node: Tag, path: str, slug: str) -> Row:
    anchor = str(node.get("id", ""))
    if node.name == "tr":
        name = text(one(node, "th"))
        category_cell, technical = node.select(":scope > td")
        category = text(category_cell)
        parts = [technical]
    elif node.name == "dl":
        name = text(one(node, "dt"))
        definition = one(node, "dd")
        category = "".join(definition.find_all(string=True, recursive=False)).strip()
        parts = [one(definition, "table")]
    elif node.name in {"li", "article", "section"}:
        name = text(one(node, "h2"))
        category = text(one(node, ".category"))
        parts = node.select(":scope > :not(h2):not(.category)")
    else:
        raise ValueError(f"unsupported record {node.name}")
    stations = re.findall(r"\bStation\s+\d+\b", name, re.IGNORECASE)
    if not anchor or not category or len(stations) != 1:
        raise ValueError(f"ambiguous listing {name!r}, {category!r}, {anchor!r}")
    technical_text = " ".join(text(p) for p in parts)
    if text(node) != f"{name} {category} {technical_text}".strip():
        raise ValueError("unaccounted visible listing text")
    return {
        "facility_slug": slug,
        "source_path": path,
        "anchor": anchor,
        "display_name_raw": name,
        "category_raw": category,
        "station_raw": stations[0],
        "technical_text_raw": technical_text,
        "technical_html_raw": "".join(map(str, parts)),
    }


def listings(main: Tag, path: str, slug: str) -> list[Row]:
    nodes = main.select("[id]")
    if len({str(n["id"]) for n in nodes}) != len(nodes):
        raise ValueError(f"{path}: duplicate anchor")
    for node in main.select(
        "tbody > tr, article:has(h2), section, ol > li, dl:has(table)"
    ):
        if not node.has_attr("id") and not node.find_parent(id=True):
            raise ValueError(f"{path}: listing without anchor")
    rows = []
    for node in nodes:
        try:
            row = record(node, path, slug)
            heading = main.select_one(":scope > h2")
            if heading and text(heading) != row["category_raw"]:
                raise ValueError("category heading mismatch")
            rows.append(row)
        except ValueError as exc:
            raise ValueError(f"{path}#{node['id']}: {exc}") from exc
    return rows


def crawl(origin: str, settings: dict) -> tuple[list[Row], list[Row], list[Row]]:
    facilities: dict[str, Row] = {}
    log: dict[str, Row] = {}
    raw = []
    pending = deque([(target("", settings["entrypoint"]), "")])
    with requests.Session() as session:
        while pending:
            path, slug = pending.popleft()
            if path in log:
                continue
            page, log[path] = fetch(session, origin, path, settings["timeout_seconds"])
            main = one(page, "main")
            if not slug:
                for card in main.select("article"):
                    link = one(card, "a[href]")
                    dest = target(path, str(link["href"]))
                    key, _ = dest.split("/")
                    city, country = text(one(card, "div")).split(", ")
                    if key in facilities:
                        raise ValueError(f"duplicate facility {key}")
                    facilities[key] = {
                        "facility_slug": key,
                        "name": text(link),
                        "city": city,
                        "country": country,
                    }
                    pending.append((dest, key))
                if not facilities:
                    raise ValueError("empty facility index")
                continue
            site = facilities[slug]
            if (
                text(one(page, "h1")) != site["name"]
                or text(one(page, ".location")) != f"{site['city']}, {site['country']}"
            ):
                raise ValueError(f"{path}: inconsistent facility")
            rows = listings(main, path, slug)
            links = main.select("a[href]")
            if not rows and not links:
                raise ValueError(f"{path}: no records or navigation")
            raw.extend(rows)
            pending.extend((target(path, str(link["href"])), slug) for link in links)
    raw.sort(key=lambda r: (r["source_path"], r["anchor"]))
    for index, row in enumerate(raw, 1):
        row["raw_id"] = f"RAW-{index:04d}"
    return (
        [facilities[s] for s in sorted(facilities)],
        [log[p] for p in sorted(log)],
        raw,
    )
