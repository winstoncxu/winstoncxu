"""Turn a PAX design into a shopping list with IKEA search links.

IKEA has no public ordering API, so "ordering" means: an exact, quantity-
checked list the user (or the agent, via web search) can price, then add to
the cart on ikea.com. The planner is the source of truth for quantities.
"""

from __future__ import annotations

import csv
import io
from collections import Counter
from dataclasses import dataclass
from urllib.parse import quote_plus

from . import catalog as C
from .planner import Design

# country code -> ikea.com locale path
LOCALES = {
    "us": "us/en", "ca": "ca/en", "gb": "gb/en", "uk": "gb/en", "ie": "ie/en",
    "au": "au/en", "de": "de/de", "fr": "fr/fr", "nl": "nl/nl", "se": "se/sv",
    "es": "es/es", "it": "it/it", "cn": "cn/zh",
}


@dataclass
class LineItem:
    product: str
    size: str
    qty: int | None
    note: str = ""
    url: str = ""

    @property
    def query(self) -> str:
        return f"{self.product} {self.size}".strip()


def ikea_search_url(query: str, country: str = "us") -> str:
    locale = LOCALES.get(country.lower(), "us/en")
    return f"https://www.ikea.com/{locale}/search/?q={quote_plus(query)}"


def build_items(d: Design, country: str = "us", finish: str | None = None) -> list[LineItem]:
    """finish: frame/shelf/drawer colour from catalog.FINISHES (None = user still to choose)."""
    if finish is not None and finish not in C.FINISHES:
        raise ValueError(f"Unknown finish {finish!r}; choose from {sorted(C.FINISHES)}")
    metal = C.FINISHES[finish]["metal"] if finish else None
    items: list[LineItem] = []
    h, dp = d.height, d.depth

    for w, n in sorted(Counter(f.width for f in d.frames).items()):
        items.append(LineItem(f"PAX wardrobe frame{', ' + finish if finish else ''}", f"{w}x{dp}x{h} cm", n,
                              "" if finish else f"pick a finish: {', '.join(C.FINISHES)}"))

    if d.door_mode == "hinged":
        doors = sum(f.doors for f in d.frames)
        dh = C.HINGED_DOOR_HEIGHT[h]
        items.append(LineItem(f"{d.door_style} door", f"50x{dh} cm", doors, "hinged door; style is your choice"))
        items.append(LineItem("KOMPLEMENT hinge, soft-closing", "", None,
                              f"for {doors} doors; check per-door hinge count and whether your door style includes them"))
        items.append(LineItem("Knob / handle", "", doors, "optional; one per door"))
    elif d.door_mode == "sliding":
        for w, n in sorted(Counter(sum(d.frames[i].width for i in g) for g in d.sliding_groups).items()):
            items.append(LineItem(f"PAX {d.door_style} pair of sliding doors", f"{w}x{h} cm", n,
                                  "rail and fittings included with the pair"))

    fit = Counter()
    for f in d.frames:
        for k, q in f.fittings.items():
            fit[(k, f.width)] += q
    for (k, w), q in sorted(fit.items()):
        note = "check whether pull-out rails are sold separately" if k == "wire basket" else ""
        colour = (metal if k in C.METAL_PARTS else finish) if finish else None
        if colour and k in C.METAL_PARTS:
            note = (note + "; " if note else "") + "metal part: not made in wood finishes"
        name = C.FITTING_PRODUCT[k] + (f", {colour}" if colour else "")
        items.append(LineItem(name, f"{w}x{dp} cm" if k != "clothes rail" else f"{w} cm", q, note))

    if d.filler:
        items.append(LineItem("PAX cover panel", "", 1,
                              f"pick the size for {h} cm frames; cut it into a filler strip for the gap"))
    items.append(LineItem("Wall anchors/screws", "", None, "for your wall type; not included with frames"))

    for it in items:
        if it.product != "Wall anchors/screws":
            it.url = ikea_search_url(it.query, country)
    return items


def to_markdown(d: Design, items: list[LineItem], country: str = "us") -> str:
    m = d.measurements
    lines = [
        "# PAX wardrobe: design and shopping list",
        "",
        f"**Layout:** {d.summary()}",
        "",
        f"Wall {C.fmt_len(m['wall_width'])}, ceiling {C.fmt_len(m['ceiling_height'])}, "
        f"depth available {C.fmt_len(m['available_depth'])}, clear in front {C.fmt_len(m['front_clearance'])}.",
        "",
        "## Frames, left to right",
        "",
        "| # | Width | Interior | Doors |",
        "|---|---|---|---|",
    ]
    for f in d.frames:
        door = f"{f.doors} hinged" if d.door_mode == "hinged" else d.door_mode
        lines.append(f"| {f.index} | {f.width} cm | {C.INTERIORS[f.interior]['label']} | {door} |")
    if d.sliding_groups:
        runs = ", ".join("+".join(str(d.frames[i].width) for i in g) for g in d.sliding_groups)
        lines += ["", f"Sliding door pairs cover: {runs}"]
    lines += ["", "## Shopping list", "", "| Qty | Product | Size | Note |", "|---|---|---|---|"]
    for it in items:
        name = f"[{it.product}]({it.url})" if it.url else it.product
        lines.append(f"| {it.qty if it.qty is not None else 'check'} | {name} | {it.size} | {it.note} |")
    for title, rows in (("Warnings", d.warnings), ("Notes", d.notes), ("Alternatives", d.alternatives)):
        if rows:
            lines += ["", f"## {title}", ""] + [f"- {r}" for r in rows]
    if d.filler:
        lines += ["", f"- {d.filler}"]
    lines += [
        "",
        "## Before you order",
        "",
        "1. Re-measure width at floor, middle and top; use the smallest. Measure ceiling height at the wall.",
        "2. Enter this layout in IKEA's PAX planner on ikea.com to confirm stock and get a cart in one click.",
        "3. Prices and article numbers vary by country; the links above search your local IKEA.",
    ]
    return "\n".join(lines) + "\n"


def to_csv(items: list[LineItem]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["qty", "product", "size", "note", "link"])
    for it in items:
        w.writerow([it.qty if it.qty is not None else "check", it.product, it.size, it.note, it.url])
    return buf.getvalue()
