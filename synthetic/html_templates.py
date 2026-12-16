"""Public presentation only. Layouts receive no physical inventory or truth IDs."""

import json
from dataclasses import dataclass
from decimal import Decimal
from html import escape

# Prism's whole manufacturer labels and detector class, reversible independently.
# Only sCMOS occurs among its reported sensors. No detector is inferred.
MAKERS = {"Akoya Biosciences": "Akoya Bio.", "Zeiss": "ZEISS", "Evident": "EVID."}
SENSORS = {"sCMOS": "s-CMOS"}
LABELS = {
    "illumination": "Illumination",
    "wavelengths": "Wavelengths",
    "camera": "Optical camera",
    "other_detector": "Other detectors",
    "objectives": "Objectives",
}
ABSENCE = {
    "wavelengths": "No discrete or tunable fluorescence excitation or STED depletion wavelengths",
    "camera": "No optical camera installed",
    "other_detector": "No additional detectors",
}
LEADS = {
    "Illumination": "Light is supplied by",
    "Wavelengths": "The wavelength settings are",
    "Optical camera": "The optical camera uses",
    "Other detectors": "Additional detection uses",
    "Objectives": "The objective selection includes",
}


def display_name(name: str, slug: str) -> str:
    if slug == "prism":
        for maker, alias in MAKERS.items():
            name = name.replace(maker, alias)
    return escape(name)


def format_group(field: str, status: str, raw: str, slug: str, number: int) -> str:
    if status == "Not applicable":
        return "Not applicable to electron microscopy"
    if status == "Explicitly no":
        return ABSENCE[field]
    if status != "Reported":
        raise ValueError(f"Unexpected visible status: {status}")
    data = json.loads(raw, parse_float=Decimal)
    separator = " / " if slug in {"meridian", "nova", "prism"} else ", "
    if field == "wavelengths":
        micro = slug == "atlas" or (slug == "nova" and number % 2 == 1)
        if slug == "nova" and not micro:
            separator = ", "

        def length(n: int) -> str:
            return f"{Decimal(n) / 1000:f}" if micro else str(n)

        unit = " µm" if micro else " nm"
        parts = []
        for key, label in [
            ("excitation_nm", "Discrete excitation"),
            ("excitation_ranges_nm", "Continuous excitation tuning"),
            ("sted_depletion_nm", "STED depletion"),
        ]:
            if not data[key]:
                continue
            values = [
                (f"{length(v[0])}–{length(v[1])}" if isinstance(v, list) else length(v))
                + unit
                for v in data[key]
            ]
            joiner = " = " if slug in {"prism", "atlas"} else ": "
            parts.append(label + joiner + separator.join(values))
        return " · ".join(parts)
    if field == "objectives":
        objectives = []
        for obj in data:
            mag = obj["magnification"]
            na = obj["numerical_aperture"]
            medium = obj["immersion_medium"]
            if slug in {"nova", "meridian", "spectrum"}:
                objectives.append(f"{mag}× {medium} (NA {na})")
            elif slug in {"prism", "atlas"}:
                objectives.append(f"{mag}x / NA={na} / {medium}")
            else:
                objectives.append(f"{mag} ×, NA {na}, {medium}")
        return " + ".join(objectives)
    if slug == "prism" and field in {"camera", "other_detector"}:
        data = [SENSORS.get(item, item) for item in data]
    return escape(separator.join(data))


@dataclass(frozen=True)
class Entry:
    number: int
    name: str
    category: str
    facts: list[tuple[str, str]]

    @property
    def anchor(self) -> str:
        return f"item-{self.number:02}"

    def render(self, layout: str) -> str:
        attr = f'id="{self.anchor}"'
        heading = f'<h2>{self.name}</h2><p class="category">{self.category}</p>'
        lines = [f"<strong>{k}</strong> — {v}" for k, v in self.facts]
        if layout == "table_rows":
            return (
                f'<tr {attr}><th scope="row">{self.name}</th><td>{self.category}</td>'
                f"<td>{'<br>'.join(lines)}</td></tr>"
            )
        if layout == "definition_lists":
            rows = "".join(
                f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in self.facts
            )
            table = f"<table><tbody>{rows}</tbody></table>" if rows else ""
            return (
                f"<dl {attr}><dt>{self.name}</dt><dd>{self.category}{table}</dd></dl>"
            )
        if layout == "paragraph_sections":
            sentences = []
            for key, value in self.facts:
                if value.startswith("No "):
                    sentences.append(value)
                elif value.startswith("Not applicable"):
                    sentences.append(f"{key} — {value}")
                else:
                    sentences.append(f"{LEADS[key]} {value}")
            paragraph = f"<p>{'. '.join(sentences)}.</p>" if sentences else ""
            return f"<section {attr}>{heading}{paragraph}</section>"
        if layout == "cards_detail":
            items = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in self.facts)
            return f'<article class="card" {attr}>{heading}<dl>{items}</dl></article>'
        if layout == "category_pages":
            items = "".join(f"<li>{line}</li>" for line in lines)
            return f"<article {attr}>{heading}<ul>{items}</ul></article>"
        if layout == "instrument_pages":
            items = "".join(f"<p>{line}</p>" for line in lines)
            return f"<article {attr}>{heading}<div>{items}</div></article>"
        if layout == "pagination":
            return (
                f"<li {attr}>{heading}{''.join(f'<div>{x}</div>' for x in lines)}</li>"
            )
        raise ValueError(layout)


def table(rows: str) -> str:
    return (
        '<table><thead><tr><th colspan="2" scope="colgroup">Instrument</th>'
        '<th rowspan="2" scope="col">Technical details</th></tr>'
        '<tr><th scope="col">Name and station</th><th scope="col">Category</th></tr>'
        f"</thead><tbody>{rows}</tbody></table>"
    )


def records(layout: str, entries: list[Entry]) -> str:
    if layout == "mixed":
        cycle = ("table_rows", "cards_detail", "paragraph_sections")
        return "\n".join(
            records(cycle[i % 3], [entry]) for i, entry in enumerate(entries)
        )
    rows = "\n".join(e.render(layout) for e in entries)
    if layout == "table_rows":
        return table(rows)
    if layout == "pagination":
        return f"<ol>{rows}</ol>"
    return rows


def link(path: str, label: str) -> str:
    return f'<a href="{path}">{label}</a>'


def menu(items: list[str], cards: bool = False) -> str:
    style = ' class="grid"' if cards else ""
    tag = "article" if cards else "li"
    outer = "div" if cards else "ul"
    rows = "\n".join(f"<{tag}>{item}</{tag}>" for item in items)
    return f"<{outer}{style}>{rows}</{outer}>"


def page(title: str, location: str, notice: str, body: str, nav: list[str]) -> str:
    prefix = "../" if nav else ""
    navigation = f"<nav>{''.join(nav)}</nav>" if nav else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="{prefix}style.css">
</head>
<body>
<header>
<p class="notice">{escape(notice)}</p>
{navigation}
<h1>{title}</h1>
<p class="location">{location}</p>
</header>
<main>
{body}
</main>
</body>
</html>
"""
