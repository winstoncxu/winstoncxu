"""Deterministic PAX layout planner.

Given a wall's measurements it picks frame height, depth, widths, door type
and interiors, and checks every physical constraint. The LLM chooses *what
the user wants*; this module guarantees *it fits*.
"""

from __future__ import annotations

import itertools
from dataclasses import asdict, dataclass, field

from . import catalog as C

DOOR_MODES = ("auto", "hinged", "sliding", "open")


@dataclass
class Measurements:
    wall_width: float              # usable wall width, cm
    ceiling_height: float          # floor to ceiling (lowest point), cm
    available_depth: float         # how far the wardrobe may stick out, cm
    front_clearance: float         # free floor in front of the wardrobe, cm
    side_gap: float = 1.0          # min gap kept at each end (walls aren't plumb), cm
    baseboard_depth: float = 0.0   # skirting board thickness, cm (0 = none)
    baseboard_height: float = 0.0  # skirting board height, cm
    # Floor where frames get assembled (lying flat). 0 = unknown / plenty of room.
    room_length: float = 0.0
    room_width: float = 0.0

    @classmethod
    def from_units(cls, unit: str = "cm", **values: float) -> "Measurements":
        return cls(**{k: C.to_cm(v, unit) for k, v in values.items() if v is not None})


@dataclass
class Frame:
    index: int
    width: int
    interior: str
    fittings: dict[str, int]
    doors: int = 0                 # hinged doors on this frame


@dataclass
class Design:
    measurements: dict
    height: int
    depth: int
    door_mode: str
    frames: list[Frame]
    sliding_groups: list[list[int]] = field(default_factory=list)  # frame indices per door pair
    door_style: str | None = None
    used_width: float = 0.0
    leftover: float = 0.0
    filler: str | None = None
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    alternatives: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    def summary(self) -> str:
        widths = " + ".join(str(f.width) for f in self.frames)
        return (
            f"{len(self.frames)} frames ({widths} cm), {self.height} cm tall, "
            f"{self.depth} cm deep, {'no doors' if self.door_mode == 'open' else self.door_mode + ' doors'}, "
            f"{self.leftover:.1f} cm left over"
        )


class PlanError(ValueError):
    """The requested design cannot physically fit; message says why."""


# --- helpers ------------------------------------------------------------------

def _pick_height(m: Measurements, depth: int, widest: int = 100) -> tuple[int, list[str]]:
    notes = []
    for h in (236, 201):
        need = C.tilt_up_clearance(h, depth)
        if m.room_length and m.room_width and not C.fits_on_floor(
                C.FRAME_HEIGHTS[h], widest, m.room_length, m.room_width):
            notes.append(
                f"A {h} cm frame is assembled lying flat and needs a {C.FRAME_HEIGHTS[h]:.0f} x {widest} cm "
                f"patch of floor; the room ({C.fmt_len(m.room_length)} x {C.fmt_len(m.room_width)}) "
                f"is too small even diagonally, and an assembled frame won't fit through a standard door."
            )
            continue
        if m.ceiling_height >= need:
            if m.ceiling_height - need < C.TIGHT_TILT_MARGIN:
                notes.append(
                    f"Tight fit: a {h} cm frame needs {C.fmt_len(need)} to tilt up and your ceiling "
                    f"is {C.fmt_len(m.ceiling_height)}. Measure the ceiling where the frame will "
                    f"stand, tilt it up in place, and don't stand it on thick carpet."
                )
            if h == 201:
                notes.append(
                    f"Ceiling {C.fmt_len(m.ceiling_height)} is too low to tilt up a 236 cm frame "
                    f"(needs {C.fmt_len(C.tilt_up_clearance(236, depth))}); using 201 cm frames."
                )
            return h, notes
    if notes:
        raise PlanError(" ".join(notes) + " No PAX height can be assembled here.")
    raise PlanError(
        f"Ceiling {C.fmt_len(m.ceiling_height)} is too low to stand up even a 201 cm PAX frame "
        f"(needs {C.fmt_len(C.tilt_up_clearance(201, depth))}). Consider a different system."
    )


# Frame runs behind one pair of sliding doors. Each door panel is half the
# run, so 75+75 and 100+100 put the panel overlap on a frame side.
SLIDING_RUNS = {150: [75, 75], 200: [100, 100]}


def _partition_sliding(widths: list[int]) -> list[list[int]] | None:
    """Split frames (kept in order) into consecutive runs of 150 or 200 cm."""
    if not widths:
        return []
    total = 0
    for i, w in enumerate(widths):
        total += w
        if total in C.SLIDING_PAIR_WIDTHS:
            rest = _partition_sliding(widths[i + 1:])
            if rest is not None:
                return [list(range(i + 1))] + [[j + i + 1 for j in g] for g in rest]
        if total > max(C.SLIDING_PAIR_WIDTHS):
            break
    return None


def _sliding_candidates(usable: float):
    """Layouts made of whole sliding-door runs, widest runs in the middle."""
    for n200 in range(int(usable // 200) + 1):
        for n150 in range(int((usable - 200 * n200) // 150) + 1):
            if n200 + n150 == 0:
                continue
            runs = sorted([150] * n150 + [200] * n200)
            runs = _arrange(runs)
            widths = [w for r in runs for w in SLIDING_RUNS[r]]
            yield widths, _partition_sliding(widths)


def _combos(usable: float, allowed: tuple[int, ...], max_frames: int = 12):
    """All multisets of allowed frame widths that fit, as sorted lists (widest first)."""
    allowed = tuple(sorted(allowed, reverse=True))
    for counts in itertools.product(*(range(int(usable // w) + 1) for w in allowed)):
        n = sum(counts)
        if not 0 < n <= max_frames:
            continue
        total = sum(c * w for c, w in zip(counts, allowed))
        if total <= usable:
            yield [w for c, w in zip(counts, allowed) for _ in range(c)]


def _arrange(widths: list[int]) -> list[int]:
    """Symmetric arrangement: widest frames in the middle, pairs mirrored."""
    widths = sorted(widths)
    left, right = [], []
    for i, w in enumerate(widths):
        (left if i % 2 == 0 else right).append(w)
    return left + right[::-1]


def _score(widths: list[int], usable: float) -> tuple:
    leftover = usable - sum(widths)
    # Fill the wall first; then fewer frames (fewer side panels, cheaper per cm).
    return (round(leftover), len(widths))


# --- main entry point ---------------------------------------------------------

def plan(
    m: Measurements,
    door_mode: str = "auto",
    priorities: list[str] | None = None,
    interiors: list[str] | None = None,
    frame_widths: list[int] | None = None,
    door_style: str | None = None,
) -> Design:
    """Design a PAX run for one wall.

    priorities: interior templates in order of importance; spread across frames.
    interiors:  explicit interior per frame (overrides priorities; length must
                match the frame count).
    frame_widths: force specific frames, left to right (still validated).
    """
    if door_mode not in DOOR_MODES:
        raise PlanError(f"door_mode must be one of {DOOR_MODES}")
    priorities = priorities or ["double_hang", "drawers", "long_hang", "shelves"]
    for name in list(priorities) + list(interiors or []):
        if name not in C.INTERIORS:
            raise PlanError(f"Unknown interior {name!r}; choose from {sorted(C.INTERIORS)}")

    warnings: list[str] = []
    notes: list[str] = []
    alternatives: list[str] = []

    # Depth & door mode ---------------------------------------------------------
    bb = m.baseboard_depth
    room_for = m.available_depth - bb  # baseboard pushes the frame forward unless notched/removed
    sliding_ok_depth = room_for >= C.SLIDING_TOTAL_DEPTH
    hinged_ok_swing = m.front_clearance >= C.HINGED_SWING_CLEARANCE

    if door_mode == "auto":
        if room_for >= 58 and hinged_ok_swing:
            door_mode = "hinged"
            if sliding_ok_depth:
                alternatives.append("Sliding doors also fit and save floor space in front.")
        elif sliding_ok_depth:
            door_mode = "sliding"
            notes.append(
                f"Only {C.fmt_len(m.front_clearance)} free in front, too tight for hinged doors "
                f"(need {C.fmt_len(C.HINGED_SWING_CLEARANCE)}); chose sliding doors."
            )
        elif room_for >= 35 and hinged_ok_swing:
            door_mode = "hinged"
        else:
            door_mode = "open"
            notes.append("Not enough room for door swing or a sliding track; frames left open.")

    if door_mode == "sliding":
        if not sliding_ok_depth:
            raise PlanError(
                f"Sliding doors need {C.fmt_len(C.SLIDING_TOTAL_DEPTH)} of depth "
                f"(58 cm frame + track); you have {C.fmt_len(room_for)}."
            )
        depth = C.SLIDING_FRAME_DEPTH
    else:
        if room_for >= 58:
            depth = 58
        elif room_for >= 35:
            depth = 35
            notes.append("Using shallow 35 cm frames: no drawers or hanging rails front-to-back "
                         "(hangers don't fit across 35 cm); best for shelves.")
        else:
            raise PlanError(f"Only {C.fmt_len(room_for)} of depth; PAX needs at least 35 cm.")
    if door_mode == "hinged" and not hinged_ok_swing:
        warnings.append(
            f"Hinged doors need about {C.fmt_len(C.HINGED_SWING_CLEARANCE)} free in front; "
            f"you have {C.fmt_len(m.front_clearance)}."
        )
    if bb > 0:
        notes.append(
            f"Baseboard {C.fmt_len(bb)} deep: either remove it behind the wardrobe or keep the "
            f"frames {C.fmt_len(bb)} off the wall (already subtracted from usable depth)."
        )

    widest = max(frame_widths) if frame_widths else 100
    height, hnotes = _pick_height(m, depth, widest)
    notes += hnotes

    # Widths ---------------------------------------------------------------------
    usable = m.wall_width - 2 * m.side_gap
    allowed = (50, 100) if door_mode == "hinged" else C.FRAME_WIDTHS

    sliding_groups: list[list[int]] = []
    if frame_widths:
        widths = list(frame_widths)
        bad = [w for w in widths if w not in allowed]
        if bad:
            raise PlanError(f"Frame widths {bad} not usable with {door_mode} doors (allowed {allowed}).")
        if sum(widths) > usable:
            raise PlanError(f"Frames total {sum(widths)} cm but only {usable:.1f} cm is usable.")
        if door_mode == "sliding":
            groups = _partition_sliding(widths)
            if groups is None:
                raise PlanError("With sliding doors, frames (left to right) must form runs of "
                                "exactly 150 or 200 cm, e.g. 75+75 or 100+100 or 50+100.")
            sliding_groups = groups
    else:
        if door_mode == "sliding":
            candidates = [(_score(w, usable), w, g) for w, g in _sliding_candidates(usable)]
        else:
            candidates = [(_score(c, usable), _arrange(c), []) for c in _combos(usable, allowed)]
        if not candidates:
            minimum = 150 if door_mode == "sliding" else 50
            raise PlanError(f"Usable width {usable:.1f} cm is less than the narrowest "
                            f"{door_mode} layout ({minimum} cm).")
        candidates.sort(key=lambda c: c[0])
        _, widths, sliding_groups = candidates[0]

    used = float(sum(widths))
    leftover = usable - used
    filler = None
    if leftover >= 2:
        if leftover <= 15:
            filler = (f"{leftover:.1f} cm gap: close it with a filler strip cut from a "
                      f"PAX cover panel, or split it evenly as side gaps.")
        else:
            filler = (f"{leftover:.1f} cm unused: room for an open shelf, a cover panel, "
                      f"or keep it as a gap.")
            if door_mode == "hinged" and leftover >= 75:
                alternatives.append(f"Add a 75 cm frame left open (no hinged door is made for 75 cm) "
                                    f"to use {leftover:.0f} cm of the gap.")

    # Interiors ------------------------------------------------------------------
    n = len(widths)
    if interiors:
        if len(interiors) != n:
            raise PlanError(f"Got {len(interiors)} interiors for {n} frames.")
        chosen = list(interiors)
    else:
        # Widest frames get the first priorities (hanging benefits most from width).
        order = sorted(range(n), key=lambda i: (-widths[i], abs(i - (n - 1) / 2)))
        chosen = [""] * n
        for rank, i in enumerate(order):
            chosen[i] = priorities[rank % len(priorities)]

    frames = []
    for i, (w, name) in enumerate(zip(widths, chosen)):
        tpl = C.INTERIORS[name]
        if depth < 58 and (tpl["needs_full_depth"] or "clothes rail" in tpl[height]):
            warnings.append(f"Frame {i + 1}: '{name}' needs a 58 cm deep frame; switched to shelves.")
            name, tpl = "shelves", C.INTERIORS["shelves"]
        if name == "double_hang" and height == 201:
            notes.append(f"Frame {i + 1}: double hanging in a 201 cm frame gives ~95 cm per rail; "
                         f"fine for shirts, short for long jackets.")
        doors = C.HINGED_DOORS_PER_FRAME.get(w, 0) if door_mode == "hinged" else 0
        frames.append(Frame(index=i + 1, width=w, interior=name, fittings=dict(tpl[height]), doors=doors))

    # Cross-checks -----------------------------------------------------------
    if door_mode == "hinged":
        for f in (frames[0], frames[-1]):
            has_pullouts = any(k in f.fittings for k in ("drawer", "pull-out shoe shelf"))
            if has_pullouts and m.side_gap < 5:
                warnings.append(
                    f"Frame {f.index} has drawers next to a wall: a hinged door against a wall "
                    f"can't open past 90 degrees, so drawers may hit it. Keep about 5 cm "
                    f"between that frame and the wall (a filler strip), or move the drawers "
                    f"to an inner frame."
                )
    if height == 236 and m.ceiling_height - C.FRAME_HEIGHTS[236] < 5:
        notes.append("Top of wardrobe will sit very close to the ceiling; check for "
                     "crown moulding, lights or a sloped ceiling before ordering.")

    notes.append("Anchor every frame to the wall; wall screws are sold separately and depend "
                 "on your wall (drywall, stud, masonry).")

    style = door_style or (C.HINGED_STYLES[0] if door_mode == "hinged"
                           else C.SLIDING_STYLES[0] if door_mode == "sliding" else None)

    return Design(
        measurements=asdict(m),
        height=height,
        depth=depth,
        door_mode=door_mode,
        frames=frames,
        sliding_groups=sliding_groups,
        door_style=style,
        used_width=used,
        leftover=round(leftover, 1),
        filler=filler,
        warnings=warnings,
        notes=notes,
        alternatives=alternatives,
    )
