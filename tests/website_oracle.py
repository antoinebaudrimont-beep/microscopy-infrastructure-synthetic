"""Test-only HTML inspection and inverse notation rules for the eight fixtures."""

import re
from decimal import Decimal
from html.parser import HTMLParser
from xml.etree.ElementTree import Element, TreeBuilder

TAGS = {
    "html",
    "head",
    "meta",
    "title",
    "link",
    "body",
    "header",
    "nav",
    "a",
    "h1",
    "p",
    "main",
    "div",
    "article",
    "section",
    "h2",
    "table",
    "thead",
    "tr",
    "th",
    "tbody",
    "td",
    "strong",
    "br",
    "dl",
    "dt",
    "dd",
    "ul",
    "li",
    "ol",
    "span",
}
ALLOWED = {
    "lang": "en",
    "charset": "utf-8",
    "name": "viewport",
    "content": "width=device-width, initial-scale=1",
    "rel": "stylesheet",
    "class": "notice|grid|card|category|location",
    "scope": "colgroup|row|col",
    "colspan": "2",
    "rowspan": "2",
    "id": r"item-[0-9]{2}",
    "href": r"(?:\.\./)?(?:[a-z]+/)?(?:index\.html|style\.css|(?:instrument|category|page)-[0-9]+\.html)",
}


class Document(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tree = TreeBuilder()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        assert tag in TAGS and len(dict(attrs)) == len(attrs), (tag, attrs)
        clean = {}
        for key, value in attrs:
            assert value and key in ALLOWED and re.fullmatch(ALLOWED[key], value), (
                key,
                value,
            )
            clean[key] = value
        self.tree.start(tag, clean)
        if tag in {"meta", "link", "br"}:
            self.tree.end(tag)

    def handle_endtag(self, tag: str) -> None:
        self.tree.end(tag)

    def handle_data(self, data: str) -> None:
        self.tree.data(data)

    def handle_decl(self, decl: str) -> None:
        assert decl == "doctype html"

    def handle_comment(self, data: str) -> None:
        raise AssertionError(data)

    def handle_pi(self, data: str) -> None:
        raise AssertionError(data)


def parse(source: str) -> Element:
    parser = Document()
    parser.feed(source)
    parser.close()
    return parser.tree.close()


def tokens(node: Element) -> list[str]:
    return [s.strip() for s in node.itertext() if s.strip()]


def wavelengths(value: str) -> dict[str, list]:
    labels = {
        "Discrete excitation": "excitation_nm",
        "Continuous excitation tuning": "excitation_ranges_nm",
        "STED depletion": "sted_depletion_nm",
    }
    result: dict[str, list] = {key: [] for key in labels.values()}
    for part in value.split(" · "):
        label, numbers = re.split(r": | = ", part)
        key = labels[label]
        assert not result[key]
        for item in re.split(r", | / ", numbers):
            number, unit = item.split()
            scale = {"µm": 1000, "nm": 1}[unit]
            nm = [Decimal(x) * scale for x in number.split("–")]
            assert len(nm) == (2 if key == "excitation_ranges_nm" else 1)
            result[key].append(nm if len(nm) == 2 else nm[0])
    return result


def objective(value: str) -> dict[str, object]:
    # Accept the three printed tuple orders, preserving every quantity.
    match = re.fullmatch(r"(\d+)× (air|oil|water) \(NA ([\d.]+)\)", value)
    if match:
        mag, medium, na = match.groups()
    else:
        match = re.fullmatch(
            r"(\d+)(?: ×, NA |x / NA=)([\d.]+)(?:, | / )(air|oil|water)", value
        )
        assert match, value
        mag, na, medium = match.groups()
    return {
        "magnification": int(mag),
        "numerical_aperture": Decimal(na),
        "immersion_medium": medium,
    }


FIELDS = {
    "Illumination": "illumination",
    "Wavelengths": "wavelengths",
    "Optical camera": "camera",
    "Other detectors": "other_detector",
    "Objectives": "objectives",
}
PROSE = {
    "Light is supplied by ": "illumination",
    "The wavelength settings are ": "wavelengths",
    "The optical camera uses ": "camera",
    "Additional detection uses ": "other_detector",
    "The objective selection includes ": "objectives",
}
NEGATIVES = {
    "No optical camera installed": "camera",
    "No additional detectors": "other_detector",
    "No discrete or tunable fluorescence excitation or STED depletion wavelengths": "wavelengths",
}
Outcome = tuple[str, object]


def outcome(field: str, value: str, prism: bool) -> Outcome:
    if value == "Not applicable to electron microscopy":
        return "Not applicable", None
    if value in NEGATIVES:
        assert NEGATIVES[value] == field
        return "Explicitly no", None
    if field == "wavelengths":
        return "Reported", wavelengths(value)
    if field == "objectives":
        return "Reported", [objective(item) for item in value.split(" + ")]
    if prism and field == "camera" and value == "s-CMOS":
        value = "sCMOS"
    return "Reported", re.split(", | / ", value)


def inspect_record(node: Element, slug: str) -> tuple[str, str, dict[str, Outcome]]:
    name, category, *items = tokens(node)
    if slug == "prism":
        for alias, maker in [
            ("ZEISS", "Zeiss"),
            ("Akoya Bio.", "Akoya Biosciences"),
            ("EVID.", "Evident"),
        ]:
            name = name.replace(alias, maker)
    pairs: list[tuple[str, str]] = []
    if node.tag == "section":
        if items:
            assert len(items) == 1 and items[0].endswith(".")
            for sentence in items[0][:-1].split(". "):
                if sentence in NEGATIVES:
                    pairs.append((NEGATIVES[sentence], sentence))
                elif " — " in sentence:
                    label, value = sentence.split(" — ")
                    pairs.append((FIELDS[label], value))
                else:
                    lead = next(s for s in PROSE if sentence.startswith(s))
                    pairs.append((PROSE[lead], sentence[len(lead) :]))
    else:
        for label, value in zip(items[::2], items[1::2], strict=True):
            pairs.append((FIELDS[label], value.removeprefix("— ")))
    facts = {field: outcome(field, value, slug == "prism") for field, value in pairs}
    assert len(facts) == len(pairs)
    return name, category, facts
