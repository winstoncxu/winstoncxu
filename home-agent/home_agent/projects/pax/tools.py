"""Agent tools for the PAX project: design, draw, and build the order."""

from __future__ import annotations

import json
from pathlib import Path

from . import catalog as C
from .order import build_items, to_csv, to_markdown
from .planner import Measurements, PlanError, plan
from .render import render_svg

_DESIGNS: dict[str, object] = {}

PROMPT = """\
## Project: IKEA PAX wardrobe

Goal: design the best PAX wardrobe for the user's wall and produce an order-ready list.

1. Interview briefly. You need: wall width, floor-to-ceiling height (lowest point,
   note sloped ceilings, beams, crown moulding), how far out the wardrobe may stick
   (available depth), free floor in front (for door swing), baseboard depth/height,
   the room's floor size if it's small (walk-in closets: frames are built lying flat),
   the entry door's width, which way it swings and where it sits,
   obstacles (outlets, switches, vents, windows, door frames, radiators), and what
   they store (long vs. short hanging, folded, drawers, shoes, who uses it). Ask
   for the measurement unit. Ask for everything in one message; don't drip-feed.
2. Call `pax_design` with the raw numbers and unit. Never do the geometry yourself:
   the planner checks tilt-up clearance, depth, door swing and sliding-door runs.
   Translate storage needs into `priorities` (or explicit `interiors`).
3. If useful, call `pax_design` again with alternatives (e.g. hinged vs sliding) and
   compare in two or three lines. Recommend one.
4. Call `pax_render` so the user can see it, then `pax_build_order` with their country.
5. If web search is available, look up current prices and stock for the frames and
   doors on ikea.com and give a total estimate, citing what you found. Never invent
   prices or article numbers.
6. You cannot check out on ikea.com. Hand over the shopping list with links and tell
   the user the last step: confirm in IKEA's PAX planner, add to cart, choose delivery
   (and optionally IKEA assembly).
"""


def _out_dir(base: Path) -> Path:
    d = base / "pax"
    d.mkdir(parents=True, exist_ok=True)
    return d


def pax_design(
    wall_width: float,
    ceiling_height: float,
    available_depth: float,
    front_clearance: float,
    unit: str = "cm",
    side_gap: float | None = None,
    baseboard_depth: float = 0,
    room_length: float | None = None,
    room_width: float | None = None,
    door_mode: str = "auto",
    priorities: list[str] | None = None,
    interiors: list[str] | None = None,
    frame_widths_cm: list[int] | None = None,
    door_style: str | None = None,
    name: str = "design",
) -> str:
    try:
        m = Measurements.from_units(
            unit,
            wall_width=wall_width,
            ceiling_height=ceiling_height,
            available_depth=available_depth,
            front_clearance=front_clearance,
            side_gap=side_gap,
            baseboard_depth=baseboard_depth,
            room_length=room_length,
            room_width=room_width,
        )
        d = plan(m, door_mode=door_mode, priorities=priorities, interiors=interiors,
                 frame_widths=frame_widths_cm, door_style=door_style)
    except (PlanError, ValueError) as e:
        return json.dumps({"ok": False, "error": str(e)})
    _DESIGNS[name] = d
    return json.dumps({"ok": True, "name": name, "summary": d.summary(), "design": d.to_dict()})


def pax_render(name: str = "design", *, out: Path) -> str:
    d = _DESIGNS.get(name)
    if d is None:
        return json.dumps({"ok": False, "error": f"No design named {name!r}; call pax_design first."})
    path = _out_dir(out) / f"{name}.svg"
    path.write_text(render_svg(d))
    return json.dumps({"ok": True, "file": str(path)})


def pax_build_order(name: str = "design", country: str = "us", finish: str | None = None, *, out: Path) -> str:
    d = _DESIGNS.get(name)
    if d is None:
        return json.dumps({"ok": False, "error": f"No design named {name!r}; call pax_design first."})
    try:
        items = build_items(d, country, finish)
    except ValueError as e:
        return json.dumps({"ok": False, "error": str(e)})
    md = _out_dir(out) / f"{name}-order.md"
    csv_path = _out_dir(out) / f"{name}-order.csv"
    md.write_text(to_markdown(d, items, country))
    csv_path.write_text(to_csv(items))
    return json.dumps({
        "ok": True,
        "files": [str(md), str(csv_path)],
        "items": [{"qty": i.qty, "product": i.product, "size": i.size, "note": i.note, "link": i.url}
                  for i in items],
    })


_INTERIOR_ENUM = sorted(C.INTERIORS)
_INTERIOR_HELP = "; ".join(f"{k} = {v['label']}" for k, v in C.INTERIORS.items())

TOOL_SCHEMAS = [
    {
        "name": "pax_design",
        "description": (
            "Plan an IKEA PAX wardrobe for one wall and validate that it physically fits "
            "(frame height vs ceiling tilt-up clearance, depth, door swing, sliding-door runs). "
            "Pass measurements exactly as the user gave them plus their unit; the tool converts. "
            "Returns the layout (frames left to right, interiors, doors), leftover width, "
            "warnings and notes, or an error explaining why it can't fit. "
            f"Interior options: {_INTERIOR_HELP}."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "wall_width": {"type": "number", "description": "Usable wall width (smallest of floor/middle/top)."},
                "ceiling_height": {"type": "number", "description": "Floor to ceiling at the lowest point along the wall."},
                "available_depth": {"type": "number", "description": "How far from the wall the wardrobe may extend."},
                "front_clearance": {"type": "number", "description": "Free floor in front of the wardrobe (bed, door, walkway)."},
                "unit": {"type": "string", "enum": ["cm", "mm", "in", "ft"]},
                "side_gap": {"type": "number", "description": "Gap to keep at each end, in the same unit. Default 1 cm."},
                "baseboard_depth": {"type": "number", "description": "Skirting board thickness if it stays, same unit. 0 if removed/none."},
                "room_length": {"type": "number", "description": "Room floor length, same unit. Pass for small rooms/closets: frames are assembled lying flat, so a tall frame may not be buildable in a small room."},
                "room_width": {"type": "number", "description": "Room floor width, same unit."},
                "door_mode": {"type": "string", "enum": ["auto", "hinged", "sliding", "open"]},
                "priorities": {"type": "array", "items": {"type": "string", "enum": _INTERIOR_ENUM},
                               "description": "Interior types in order of importance; widest frames get the first."},
                "interiors": {"type": "array", "items": {"type": "string", "enum": _INTERIOR_ENUM},
                              "description": "Explicit interior per frame, left to right. Use with frame_widths_cm or after seeing the frame count."},
                "frame_widths_cm": {"type": "array", "items": {"type": "integer", "enum": [50, 75, 100]},
                                    "description": "Force these frame widths, left to right."},
                "door_style": {"type": "string", "description": "Door style name, e.g. FORSAND, BERGSBO (hinged) or HASVIK, AULI (sliding)."},
                "name": {"type": "string", "description": "Name to save this design under, e.g. 'hinged' or 'sliding'."},
            },
            "required": ["wall_width", "ceiling_height", "available_depth", "front_clearance", "unit"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pax_render",
        "description": "Draw a saved PAX design as a front-elevation SVG file and return its path.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "pax_build_order",
        "description": (
            "Build the shopping list for a saved PAX design: quantities per product with "
            "IKEA search links for the user's country, written to Markdown and CSV files."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "country": {"type": "string", "description": "Two-letter country code, e.g. us, ca, gb, de."},
                "finish": {"type": "string", "enum": list(C.FINISHES),
                           "description": "Colour for frames, shelves and drawers. Omit if the user hasn't chosen."},
            },
            "required": [],
            "additionalProperties": False,
        },
    },
]


def handlers(out: Path) -> dict:
    return {
        "pax_design": pax_design,
        "pax_render": lambda **kw: pax_render(out=out, **kw),
        "pax_build_order": lambda **kw: pax_build_order(out=out, **kw),
    }
