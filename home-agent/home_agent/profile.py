"""Home profile: measurements and facts about the user's home, kept between sessions.

Stored as JSON (default ~/.home_agent/profile.json) so every future project
(shelving, paint, flooring...) can reuse the room measurements already taken.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

PROFILE_PATH = Path(os.environ.get("HOME_AGENT_PROFILE", Path.home() / ".home_agent" / "profile.json"))


def _load() -> dict:
    try:
        return json.loads(PROFILE_PATH.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {"rooms": {}}


def remember(room: str, key: str, value: str) -> str:
    data = _load()
    data.setdefault("rooms", {}).setdefault(room, {})[key] = value
    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROFILE_PATH.write_text(json.dumps(data, indent=2))
    return json.dumps({"ok": True, "saved": {room: {key: value}}})


def recall() -> str:
    return json.dumps(_load())


PROMPT = """\
## Home profile
Use `home_recall` at the start to see measurements you already know (don't re-ask).
Save each measurement or fact the user gives with `home_remember` (include the unit
in the value, e.g. "250 cm"), so later projects can reuse it.
"""

TOOL_SCHEMAS = [
    {
        "name": "home_remember",
        "description": "Save one fact or measurement about a room in the user's home for future projects.",
        "input_schema": {
            "type": "object",
            "properties": {
                "room": {"type": "string", "description": "e.g. 'primary bedroom'"},
                "key": {"type": "string", "description": "e.g. 'closet wall width'"},
                "value": {"type": "string", "description": "Value with unit, e.g. '251 cm'"},
            },
            "required": ["room", "key", "value"],
            "additionalProperties": False,
        },
    },
    {
        "name": "home_recall",
        "description": "Read everything saved about the user's home (rooms and measurements).",
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    },
]


def handlers() -> dict:
    return {"home_remember": remember, "home_recall": lambda: recall()}
