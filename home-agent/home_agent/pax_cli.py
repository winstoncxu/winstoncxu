"""Plan a PAX wardrobe without the AI (no API key needed).

  python -m home_agent.pax_cli --wall 250 --ceiling 260 --depth 70 --front 90
  python -m home_agent.pax_cli --unit in --wall 98 --ceiling 96 --depth 26 --front 30 --doors sliding
"""

import argparse
import json
from pathlib import Path

from .projects.pax import tools


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--unit", default="cm", choices=["cm", "mm", "in", "ft"])
    ap.add_argument("--wall", type=float, required=True, help="usable wall width")
    ap.add_argument("--ceiling", type=float, required=True, help="floor-to-ceiling height")
    ap.add_argument("--depth", type=float, required=True, help="available depth from the wall")
    ap.add_argument("--front", type=float, required=True, help="free floor in front")
    ap.add_argument("--baseboard", type=float, default=0, help="baseboard depth if it stays")
    ap.add_argument("--doors", default="auto", choices=["auto", "hinged", "sliding", "open"])
    ap.add_argument("--priorities", default="", help="comma list, e.g. double_hang,drawers,long_hang")
    ap.add_argument("--country", default="us")
    ap.add_argument("--out", default="output")
    a = ap.parse_args()

    res = json.loads(tools.pax_design(
        a.wall, a.ceiling, a.depth, a.front, unit=a.unit, baseboard_depth=a.baseboard,
        door_mode=a.doors, priorities=[p for p in a.priorities.split(",") if p] or None,
    ))
    if not res["ok"]:
        raise SystemExit(f"Can't fit: {res['error']}")
    out = Path(a.out)
    svg = json.loads(tools.pax_render(out=out))["file"]
    files = json.loads(tools.pax_build_order(country=a.country, out=out))["files"]
    print(Path(files[0]).read_text())
    print(f"Drawing: {svg}\nCSV: {files[1]}")


if __name__ == "__main__":
    main()
