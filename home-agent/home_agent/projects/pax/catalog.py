"""IKEA PAX dimensional catalog.

Only *dimensions and compatibility rules* live here, never prices or article
numbers: those change by country and month, so the agent looks them up live
(web search restricted to ikea.com) when it builds an order.

All values are nominal centimetres. IKEA's range varies by region; the agent
is instructed to confirm availability before the user checks out.
"""

from __future__ import annotations

import math

# --- Frames -----------------------------------------------------------------
FRAME_WIDTHS = (50, 75, 100)            # nominal width, cm
FRAME_HEIGHTS = {201: 201.2, 236: 236.4}  # nominal -> actual height, cm
FRAME_DEPTHS = (35, 58)                 # cm

# Extra depth a sliding-door track adds in front of a 58 cm frame.
SLIDING_TOTAL_DEPTH = 66
SLIDING_FRAME_DEPTH = 58
# Sliding doors come as a pair covering a run of frames of exactly this width.
SLIDING_PAIR_WIDTHS = (150, 200)

# Hinged doors: 50 cm wide. A 50 cm frame takes one, a 100 cm frame two.
# There is no hinged door for the 75 cm frame (use it open or behind sliders).
HINGED_DOOR_WIDTH = 50
HINGED_DOORS_PER_FRAME = {50: 1, 100: 2}
HINGED_DOOR_HEIGHT = {201: 195, 236: 229}

# Space needed in front of a hinged door to open it and stand there.
HINGED_SWING_CLEARANCE = HINGED_DOOR_WIDTH + 10

# Example door styles (names only; availability varies by country).
HINGED_STYLES = ("FORSAND", "BERGSBO", "REINSVOLL", "VIKANES", "GRIMO")
SLIDING_STYLES = ("HASVIK", "AULI", "MEHAMN", "FARDAL")


def tilt_up_clearance(height_nominal: int, depth: int) -> float:
    """Ceiling height needed to stand a frame up after assembling it on the floor.

    PAX frames are built lying down and tilted up, so the ceiling must clear
    the frame's diagonal (the planner warns when the margin is under 3 cm).
    """
    return math.hypot(FRAME_HEIGHTS[height_nominal], depth)


TIGHT_TILT_MARGIN = 3.0


def fits_on_floor(length: float, width: float, room_a: float, room_b: float) -> bool:
    """Can a length x width rectangle (a frame lying flat) fit on an a x b floor, at any angle?"""
    for a, b in ((room_a, room_b), (room_b, room_a)):
        for deg in range(0, 91):
            t = math.radians(deg)
            if (length * math.cos(t) + width * math.sin(t) <= a and
                    length * math.sin(t) + width * math.cos(t) <= b):
                return True
    return False


# --- Interior templates (KOMPLEMENT fittings) -------------------------------
# Each template lists fittings per frame, by frame height.
# "needs_full_depth": drawers / pull-outs only come for 58 cm deep frames.
INTERIORS: dict[str, dict] = {
    "long_hang": {
        "label": "Long hanging (dresses, coats) + top shelf",
        "needs_full_depth": False,
        201: {"clothes rail": 1, "shelf": 1},
        236: {"clothes rail": 1, "shelf": 2},
    },
    "double_hang": {
        "label": "Double hanging (shirts, jackets) + top shelf",
        "needs_full_depth": False,
        201: {"clothes rail": 2, "shelf": 1},
        236: {"clothes rail": 2, "shelf": 1},
    },
    "hang_drawers": {
        "label": "Short hanging over drawers",
        "needs_full_depth": True,
        201: {"clothes rail": 1, "drawer": 2, "shelf": 1},
        236: {"clothes rail": 1, "drawer": 3, "shelf": 1},
    },
    "drawers": {
        "label": "Drawers + shelves (folded clothes)",
        "needs_full_depth": True,
        201: {"drawer": 3, "shelf": 3},
        236: {"drawer": 4, "shelf": 3},
    },
    "shelves": {
        "label": "Shelves only (folded, bins, linens)",
        "needs_full_depth": False,
        201: {"shelf": 5},
        236: {"shelf": 6},
    },
    "drawers_baskets": {
        "label": "Pull-out drawers + wire baskets (open, no doors)",
        "needs_full_depth": True,
        201: {"drawer": 2, "wire basket": 2, "shelf": 2},
        236: {"drawer": 2, "wire basket": 3, "shelf": 2},
    },
    "baskets": {
        "label": "Pull-out wire baskets + shelf",
        "needs_full_depth": True,
        201: {"wire basket": 4, "shelf": 2},
        236: {"wire basket": 5, "shelf": 2},
    },
    "shoes": {
        "label": "Pull-out shoe shelves + shelves",
        "needs_full_depth": True,
        201: {"pull-out shoe shelf": 3, "shelf": 2},
        236: {"pull-out shoe shelf": 4, "shelf": 2},
    },
}

FITTING_PRODUCT = {
    "clothes rail": "KOMPLEMENT clothes rail",
    "shelf": "KOMPLEMENT shelf",
    "drawer": "KOMPLEMENT drawer",
    "wire basket": "KOMPLEMENT pull-out wire basket",
    "pull-out shoe shelf": "KOMPLEMENT pull-out shoe shelf",
}

# Finishes (names as IKEA uses them; the range differs by country, so verify).
# Frames, shelves and drawers share wood-look finishes; wire baskets and rails
# come in fewer colours, so they get the closest neutral.
FINISHES = {
    "white": {"metal": "white"},
    "white stained oak effect": {"metal": "white"},
    "brown stained ash effect": {"metal": "dark grey"},
    "black-brown": {"metal": "dark grey"},
    "dark grey": {"metal": "dark grey"},
}
METAL_PARTS = ("clothes rail", "wire basket", "pull-out shoe shelf")

CM_PER_INCH = 2.54


def to_cm(value: float, unit: str) -> float:
    unit = unit.lower().strip()
    if unit in ("cm",):
        return float(value)
    if unit in ("mm",):
        return float(value) / 10
    if unit in ("in", "inch", "inches", '"'):
        return float(value) * CM_PER_INCH
    if unit in ("ft", "feet"):
        return float(value) * 12 * CM_PER_INCH
    raise ValueError(f"Unknown unit {unit!r}; use cm, mm, in or ft")


def fmt_len(cm: float) -> str:
    """'236 cm (93 in)' for user-facing text."""
    return f"{cm:.1f} cm ({cm / CM_PER_INCH:.1f} in)".replace(".0 cm", " cm")
