"""Top-down floor plan of the walk-in closet (back wall at top, entry at bottom)."""
S = 3.5
IN = 2.54
L, W = 84 * IN, 71 * IN
HATCH_X0, HATCH_X1 = 25 * IN, W - 15 * IN   # user-measured: 25" from left wall, 15" from right wall
HATCH_D = 30 * IN                           # depth from back wall: NOT measured yet (assumed 30")
DOOR = 29 * IN

el = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W*S+300} {L*S+130}" font-family="system-ui,sans-serif" font-size="13">',
      '<defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z"/></marker></defs>',
      '<rect width="100%" height="100%" fill="#fff"/><g transform="translate(40,60)">',
      '<text x="0" y="-28" font-size="18" font-weight="600">Walk-in closet: PAX layout (top view)</text>',
      f'<rect width="{W*S}" height="{L*S}" fill="#f4f1ec" stroke="#333" stroke-width="3"/>',
      f'<rect x="{HATCH_X0*S}" y="0" width="{(HATCH_X1-HATCH_X0)*S}" height="{HATCH_D*S}" fill="#fde2e2" stroke="#d33" stroke-dasharray="6 4"/>',
      f'<text x="{(HATCH_X0+HATCH_X1)/2*S}" y="{HATCH_D*S/2}" text-anchor="middle" fill="#b00">crawl-space cover 31" wide</text>',
      f'<text x="{(HATCH_X0+HATCH_X1)/2*S}" y="{HATCH_D*S/2+16}" text-anchor="middle" fill="#b00">depth not measured: keep clear</text>']


def frame(x, y, d, l, label):
    el.append(f'<rect x="{x*S}" y="{y*S}" width="{d*S}" height="{l*S}" fill="#fff" stroke="#2a6fdb" stroke-width="2"/>')
    cx, cy = (x + d / 2) * S, (y + l / 2) * S
    el.append(f'<text x="{cx}" y="{cy}" text-anchor="middle" transform="rotate(-90 {cx} {cy})">{label}</text>')


frame(0, 0, 58, 100, "58 deep · drawers + shelves")
frame(0, 100, 58, 100, "58 deep · double hanging")
frame(W - 35, 0, 35, 100, "35 deep · shelves")
frame(W - 58, 100, 58, 100, "58 deep · double hanging")
for y, a, b, t in ((40, 58, W - 35, None), (150, 58, W - 58, None)):
    w = (b - a) / IN
    el.append(f'<line x1="{a*S}" y1="{y*S+60}" x2="{b*S}" y2="{y*S+60}" stroke="#333" marker-start="url(#a)" marker-end="url(#a)"/>')
    el.append(f'<text x="{(a+b)/2*S}" y="{y*S+52}" text-anchor="middle" font-weight="600">{w:.0f}" clear</text>')
dx = (W - DOOR) / 2
el.append(f'<line x1="{dx*S}" y1="{L*S}" x2="{(dx+DOOR)*S}" y2="{L*S}" stroke="#f4f1ec" stroke-width="6"/>')
el.append(f'<text x="{W*S/2}" y="{L*S+22}" text-anchor="middle">29" opening (sliding door outside)</text>')
el.append(f'<text x="{W*S+10}" y="14">back wall</text>')
el.append(f'<text x="-30" y="{L*S/2}" transform="rotate(-90 -30 {L*S/2})" text-anchor="middle">left wall · ceiling 91"</text>')
el.append(f'<text x="{W*S+20}" y="{L*S/2}" transform="rotate(90 {W*S+20} {L*S/2})" text-anchor="middle">right wall · ceiling 100"</text>')
el.append('</g></svg>')
open(__file__.replace("floorplan.py", "floorplan.svg"), "w").write("\n".join(el))
