"""Project registry.

Each project module exposes:
  PROMPT        - instructions appended to the agent's system prompt
  TOOL_SCHEMAS  - Claude tool definitions
  handlers(out) - name -> callable(**input) -> str
Add a new home-improvement project by creating a package and listing it here.
"""

from . import pax

PROJECTS = {
    "pax": pax.tools,
}
