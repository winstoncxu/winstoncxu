import json
from types import SimpleNamespace

import pytest

from home_agent.projects.pax import catalog as C
from home_agent.projects.pax import tools
from home_agent.projects.pax.order import build_items
from home_agent.projects.pax.planner import Measurements, PlanError, plan


def M(**kw):
    base = dict(wall_width=250, ceiling_height=260, available_depth=70, front_clearance=100)
    base.update(kw)
    return Measurements(**base)


def test_fills_wall_and_never_overflows():
    for width in range(60, 500, 7):
        d = plan(M(wall_width=width))
        assert d.used_width <= width - 2 * d.measurements["side_gap"]
        assert d.leftover < 50  # 50 cm frames always fit into a bigger gap


def test_hinged_layout_has_no_75cm_frames_and_counts_doors():
    d = plan(M(wall_width=330), door_mode="hinged")
    assert all(f.width in (50, 100) for f in d.frames)
    assert sum(f.doors for f in d.frames) == sum(f.width for f in d.frames) // 50


def test_tall_frames_only_when_they_can_tilt_up():
    assert plan(M(ceiling_height=243.8)).height == 236   # 8 ft ceiling: tight but OK
    d = plan(M(ceiling_height=243.0))
    assert d.height == 201
    with pytest.raises(PlanError):
        plan(M(ceiling_height=205))


def test_narrow_front_space_picks_sliding_doors_in_runs_of_150_or_200():
    d = plan(M(wall_width=360, front_clearance=40))
    assert d.door_mode == "sliding"
    runs = [sum(d.frames[i].width for i in g) for g in d.sliding_groups]
    assert all(r in C.SLIDING_PAIR_WIDTHS for r in runs)
    assert sum(runs) == d.used_width == 350


def test_sliding_needs_66cm_depth():
    with pytest.raises(PlanError, match="66"):
        plan(M(available_depth=60), door_mode="sliding")


def test_shallow_space_uses_35cm_frames_without_drawers():
    d = plan(M(available_depth=45))
    assert d.depth == 35
    assert all("drawer" not in f.fittings and "clothes rail" not in f.fittings for f in d.frames)


def test_baseboard_reduces_usable_depth():
    assert plan(M(available_depth=60, baseboard_depth=3)).depth == 35


def test_forced_widths_validated():
    with pytest.raises(PlanError):
        plan(M(wall_width=200), frame_widths=[100, 100, 50])
    with pytest.raises(PlanError):
        plan(M(), door_mode="sliding", frame_widths=[100, 75])


def test_drawers_by_wall_behind_hinged_door_warns():
    d = plan(M(wall_width=210), door_mode="hinged", interiors=["drawers", "shelves"],
             frame_widths=[100, 100])
    assert any("drawers next to a wall" in w for w in d.warnings)


def test_inches_are_converted():
    m = Measurements.from_units("in", wall_width=100, ceiling_height=96,
                                available_depth=26, front_clearance=30)
    assert m.wall_width == pytest.approx(254)


def test_order_quantities_match_design():
    d = plan(M(wall_width=330), door_mode="hinged")
    items = {i.product: i for i in build_items(d, "us")}
    assert items["PAX wardrobe frame"].qty == len(d.frames)
    assert items[f"{d.door_style} door"].qty == sum(f.doors for f in d.frames)
    assert all(i.url.startswith("https://www.ikea.com/us/en/search/") for i in items.values() if i.url)


def test_tools_end_to_end(tmp_path):
    res = json.loads(tools.pax_design(98, 96, 26, 30, unit="in", name="t"))
    assert res["ok"]
    assert json.loads(tools.pax_render("t", out=tmp_path))["ok"]
    order = json.loads(tools.pax_build_order("t", "gb", out=tmp_path))
    assert "gb/en" in order["items"][0]["link"]
    assert (tmp_path / "pax" / "t.svg").read_text().startswith("<svg")
    bad = json.loads(tools.pax_design(100, 190, 60, 100, unit="cm"))
    assert not bad["ok"] and "too low" in bad["error"]


def test_agent_loop_runs_tools(tmp_path, monkeypatch):
    """The agent loop executes a tool call and feeds the result back, without the network."""
    monkeypatch.setenv("HOME_AGENT_PROFILE", str(tmp_path / "p.json"))
    from home_agent.agent import HomeAgent

    calls = []

    def create(**kw):
        calls.append(kw)
        if len(calls) == 1:
            block = SimpleNamespace(type="tool_use", id="t1", name="pax_design",
                                    input={"wall_width": 250, "ceiling_height": 260,
                                           "available_depth": 70, "front_clearance": 100, "unit": "cm"})
            return SimpleNamespace(stop_reason="tool_use", content=[block])
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Done")])

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    agent = HomeAgent(tmp_path, web=False, client=client)
    out = []
    agent.send("design it", on_text=out.append)
    assert out == ["Done"]
    result = agent.messages[2]["content"][0]  # user turn, assistant tool_use, tool results
    assert result["type"] == "tool_result" and json.loads(result["content"])["ok"]
    assert calls[0]["model"] == "claude-opus-5-5"


def test_small_room_forces_short_frames():
    # 84" x 71" walk-in closet: a 236 cm frame can't be laid flat to assemble it.
    d = plan(M(wall_width=213, ceiling_height=244, room_length=213.4, room_width=180.3))
    assert d.height == 201
    assert any("assembled lying flat" in n for n in d.notes)
    with pytest.raises(PlanError, match="assembled"):
        plan(M(wall_width=150, room_length=150, room_width=150))


def test_finish_applies_to_wood_parts_only():
    d = plan(M(wall_width=210), door_mode="open", frame_widths=[100, 100],
             interiors=["drawers_baskets", "double_hang"])
    names = [i.product for i in build_items(d, "us", "white stained oak effect")]
    assert "PAX wardrobe frame, white stained oak effect" in names
    assert "KOMPLEMENT drawer, white stained oak effect" in names
    assert "KOMPLEMENT pull-out wire basket, white" in names
    with pytest.raises(ValueError):
        build_items(d, "us", "walnut")
