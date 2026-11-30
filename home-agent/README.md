# Home Improvement Agent

An AI assistant for home projects. It takes your measurements, does the fit
checks with real code (not LLM guesswork), and produces an order-ready plan.

**Project #1: IKEA PAX wardrobe.** You give it your wall, it designs the best PAX
layout and builds the shopping list with links to ikea.com.

## How it works

```
You ──► Claude (claude-opus-5-5) ──► tools
                                      ├─ home_recall / home_remember   room measurements kept between sessions
                                      ├─ pax_design                   deterministic planner + fit checks
                                      ├─ pax_render                   front-view SVG drawing
                                      ├─ pax_build_order              shopping list (Markdown + CSV + IKEA links)
                                      └─ web_search (ikea.com only)   current prices and stock
```

Claude interviews you, turns "I have lots of shirts and a few long coats" into
interior choices, and compares options. The planner (`home_agent/projects/pax/planner.py`)
guarantees the result fits:

| Check | Rule |
|---|---|
| Frame height | 236 cm frames only if the ceiling clears the frame's diagonal when tilting it up (~243.4 cm); otherwise 201 cm |
| Depth | 58 cm frames, or 35 cm shallow frames (no rails or drawers); baseboards subtracted |
| Doors | Hinged need ~60 cm free in front and use 50/100 cm frames; sliding need 66 cm depth and runs of exactly 150 or 200 cm |
| Width | Picks the frame combination that fills the most wall with the fewest frames; suggests a filler for the gap |
| Interiors | Drawers / shoe pull-outs only in 58 cm frames; warns when drawers sit by a wall behind a hinged door |

Prices and article numbers are **not** hard-coded (they change by country and month);
the agent looks them up live on ikea.com.

**It can't place the order or pay.** It hands you a checked list. Last step: enter the
layout in IKEA's PAX planner, add to cart, check out.

## Run it

```bash
cd home-agent
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...        # or: ant auth login
python -m home_agent                # chat with the agent
python -m home_agent --no-web       # no live price lookups
```

Files land in `output/pax/` (`design.svg`, `design-order.md`, `design-order.csv`).

### Without AI (no API key)

```bash
python -m home_agent.pax_cli --wall 250 --ceiling 260 --depth 70 --front 90
python -m home_agent.pax_cli --unit in --wall 98 --ceiling 96 --depth 26 --front 30 --doors sliding \
    --priorities double_hang,drawers,long_hang --country us
```

Interior types: `long_hang`, `double_hang`, `hang_drawers`, `drawers`, `shelves`, `shoes`.

### What to measure

1. **Wall width** at floor, middle and top; use the smallest.
2. **Ceiling height** at the wall, at the lowest point (beams, slopes, crown moulding).
3. **Available depth**: how far the wardrobe may stick out.
4. **Free floor in front** (to the bed, door or walkway), for door swing.
5. **Baseboard** depth and height, and any outlets, switches, vents or windows on that wall.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Adding the next project

Create `home_agent/projects/<name>/tools.py` exposing `PROMPT`, `TOOL_SCHEMAS` and
`handlers(out_dir)`, then register it in `home_agent/projects/__init__.py`.
Ideas: closet shelving, paint quantity, flooring, kitchen (METOD), shelving (BILLY/IVAR).
