"""Front-elevation SVG of a PAX design (doors shown as dashed outlines)."""

from __future__ import annotations

from . import catalog as C
from .planner import Design

SCALE = 2.0  # px per cm
PAD = 50


def render_svg(d: Design) -> str:
    m = d.measurements
    wall_w = m["wall_width"]
    ceil = m["ceiling_height"]
    W = wall_w * SCALE + 2 * PAD
    H = ceil * SCALE + 2 * PAD + 30
    floor_y = PAD + ceil * SCALE
    fh = C.FRAME_HEIGHTS[d.height]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" '
        f'font-family="system-ui, sans-serif" font-size="12">',
        '<rect width="100%" height="100%" fill="#fff"/>',
        # wall outline
        f'<rect x="{PAD}" y="{PAD}" width="{wall_w * SCALE:.1f}" height="{ceil * SCALE:.1f}" '
        f'fill="#f4f1ec" stroke="#888"/>',
    ]
    x = PAD + (m["side_gap"] + d.leftover / 2) * SCALE
    top = floor_y - fh * SCALE
    for f in d.frames:
        w = f.width * SCALE
        out.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{w:.1f}" height="{fh * SCALE:.1f}" '
                   f'fill="#fff" stroke="#333" stroke-width="2"/>')
        out += _interior(f.fittings, x, top, w, fh * SCALE)
        if d.door_mode == "hinged":
            for k in range(f.doors):
                dw = w / f.doors
                out.append(f'<rect x="{x + k * dw + 2:.1f}" y="{top + 2:.1f}" width="{dw - 4:.1f}" '
                           f'height="{fh * SCALE - 4:.1f}" fill="none" stroke="#2a6fdb" '
                           f'stroke-dasharray="6 4"/>')
        out.append(f'<text x="{x + w / 2:.1f}" y="{floor_y + 18:.1f}" text-anchor="middle">'
                   f'{f.index}: {f.width} cm</text>')
        x += w
    if d.door_mode == "sliding":
        x0 = PAD + (m["side_gap"] + d.leftover / 2) * SCALE
        for g in d.sliding_groups:
            gw = sum(d.frames[i].width for i in g) * SCALE
            out.append(f'<rect x="{x0 + 2:.1f}" y="{top + 2:.1f}" width="{gw - 4:.1f}" '
                       f'height="{fh * SCALE - 4:.1f}" fill="none" stroke="#2a6fdb" '
                       f'stroke-width="2" stroke-dasharray="10 5"/>')
            x0 += gw
    out.append(f'<text x="{PAD}" y="{PAD - 18}" font-size="14" font-weight="600">'
               f'{d.summary()}</text>')
    out.append(f'<text x="{PAD}" y="{H - 8:.0f}" fill="#666">Wall {C.fmt_len(wall_w)} x '
               f'ceiling {C.fmt_len(ceil)}.' + (' Blue dashed = doors.' if d.door_mode != 'open' else ' Open frames, no doors. Dotted = pull-out wire baskets.') + '</text>')
    out.append("</svg>")
    return "\n".join(out)


def _interior(fit: dict[str, int], x: float, top: float, w: float, h: float) -> list[str]:
    """Rough interior sketch: drawers at the bottom, then shoe shelves, shelves on top, rails."""
    els = []
    y = top + h
    for _ in range(fit.get("drawer", 0)):
        y -= 18 * SCALE
        els.append(f'<rect x="{x + 6:.1f}" y="{y:.1f}" width="{w - 12:.1f}" height="{16 * SCALE:.1f}" '
                   f'fill="#e7dccb" stroke="#a98f6a"/>')
    for _ in range(fit.get("wire basket", 0)):
        y -= 22 * SCALE
        els.append(f'<rect x="{x + 6:.1f}" y="{y:.1f}" width="{w - 12:.1f}" height="{18 * SCALE:.1f}" '
                   f'fill="none" stroke="#777" stroke-dasharray="2 3"/>')
    for _ in range(fit.get("pull-out shoe shelf", 0)):
        y -= 22 * SCALE
        els.append(f'<line x1="{x + 6:.1f}" y1="{y:.1f}" x2="{x + w - 6:.1f}" y2="{y + 8:.1f}" '
                   f'stroke="#a98f6a" stroke-width="3"/>')
    rails = fit.get("clothes rail", 0)
    shelves = fit.get("shelf", 0)
    if rails:
        # top shelves, then rails evenly below
        for s in range(shelves):
            sy = top + (30 + s * 30) * SCALE
            els.append(_shelf(x, sy, w))
        zone_top = top + (30 * max(shelves, 1)) * SCALE
        zone = y - zone_top
        for r in range(rails):
            ry = zone_top + 8 * SCALE + r * zone / rails
            els.append(f'<line x1="{x + 6:.1f}" y1="{ry:.1f}" x2="{x + w - 6:.1f}" y2="{ry:.1f}" '
                       f'stroke="#555" stroke-width="3"/>')
    else:
        for s in range(shelves):
            sy = top + (y - top) * (s + 1) / (shelves + 1)
            els.append(_shelf(x, sy, w))
    return els


def _shelf(x: float, y: float, w: float) -> str:
    return (f'<line x1="{x + 2:.1f}" y1="{y:.1f}" x2="{x + w - 2:.1f}" y2="{y:.1f}" '
            f'stroke="#999" stroke-width="2"/>')
