"""Top-down floor plan of the walk-in closet options (assumptions noted on the drawing)."""
S = 3.0          # px per cm
L, W = 213.4, 180.3   # 84" deep (door wall -> back wall) x 71" wide
DOOR = 73.7      # 29" opening, assumed centered
RUN = 200        # 2 x 100 cm frames per side, pushed to the back corners


def plan(title, left_d, right_d, x0):
    g = [f'<g transform="translate({x0},60)">',
         f'<text x="0" y="-25" font-size="18" font-weight="600">{title}</text>',
         f'<rect x="0" y="0" width="{W*S}" height="{L*S}" fill="#f4f1ec" stroke="#333" stroke-width="3"/>']
    # back wall at top; crawl-space zone between the side runs (keep clear)
    hx0, hx1 = left_d, W - right_d
    g.append(f'<rect x="{hx0*S}" y="0" width="{(hx1-hx0)*S}" height="{60*S}" fill="#fde2e2" '
             f'stroke="#d33" stroke-dasharray="6 4"/>')
    g.append(f'<text x="{W*S/2}" y="{30*S}" text-anchor="middle" fill="#b00" font-size="13">crawl space (size assumed): keep clear</text>')
    g.append(f'<text x="{W*S/2}" y="{30*S+16}" text-anchor="middle" fill="#b00" font-size="12">{(hx1-hx0)/2.54:.0f}" wide gap</text>')
    for x, d, side in ((0, left_d, "L"), (W - right_d, right_d, "R")):
        g.append(f'<rect x="{x*S}" y="0" width="{d*S}" height="{RUN*S}" fill="#fff" stroke="#2a6fdb" stroke-width="2"/>')
        g.append(f'<line x1="{x*S}" y1="{100*S}" x2="{(x+d)*S}" y2="{100*S}" stroke="#2a6fdb"/>')
        g.append(f'<text x="{(x+d/2)*S}" y="{RUN*S/2}" text-anchor="middle" font-size="12" '
                 f'transform="rotate(-90 {(x+d/2)*S} {RUN*S/2})">PAX {d:.0f} cm deep · 2 x 100 cm</text>')
    aisle = W - left_d - right_d
    g.append(f'<line x1="{left_d*S}" y1="{150*S}" x2="{(W-right_d)*S}" y2="{150*S}" stroke="#333" marker-start="url(#a)" marker-end="url(#a)"/>')
    g.append(f'<text x="{(left_d+aisle/2)*S}" y="{150*S-8}" text-anchor="middle" font-size="14" font-weight="600">aisle {aisle/2.54:.0f}"</text>')
    # door opening in front wall (bottom)
    dx = (W - DOOR) / 2
    g.append(f'<line x1="{dx*S}" y1="{L*S}" x2="{(dx+DOOR)*S}" y2="{L*S}" stroke="#f4f1ec" stroke-width="6"/>')
    g.append(f'<text x="{W*S/2}" y="{L*S+22}" text-anchor="middle" font-size="13">door 29" (position/swing to confirm)</text>')
    g.append(f'<text x="{W*S+8}" y="12" font-size="12">back wall</text>')
    g.append('</g>')
    return "\n".join(g)


svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {2*W*S+260} {L*S+120}" font-family="system-ui,sans-serif">',
       '<defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z"/></marker></defs>',
       '<rect width="100%" height="100%" fill="#fff"/>',
       plan("A: both sides 58 cm (max hanging)", 58, 58, 30),
       plan("B: 58 cm left, 35 cm right (roomier)", 58, 35, W*S + 200),
       '</svg>']
open(__file__.replace("floorplan.py", "floorplan.svg"), "w").write("\n".join(svg))
