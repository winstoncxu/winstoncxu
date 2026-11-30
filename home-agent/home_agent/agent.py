"""Home improvement agent: an interactive Claude loop with project tools.

Run:  python -m home_agent            (chat)
      python -m home_agent --no-web   (no live price lookups)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import anthropic

from . import profile
from .projects import PROJECTS

MODEL = "claude-opus-5-5"

BASE_PROMPT = """\
You are a practical home-improvement assistant. You help the user plan projects,
pick products, check that things physically fit, and produce order-ready lists.

How you work:
- Measurements are the foundation. Ask for exactly what you need, in one message,
  and say how to measure it (e.g. "measure width at floor, middle and top; give me
  the smallest"). Accept the user's units.
- Use the project tools for all geometry and quantities. Don't compute fit by hand.
- Be honest about limits: you can't see the room, and you can't place orders or
  pay. You prepare everything up to checkout.
- Keep replies short and skimmable: the recommendation first, then the key numbers,
  then anything the user must double-check.
"""

WEB_SEARCH_TOOL = {
    "type": "web_search_20260209",
    "name": "web_search",
    "max_uses": 8,
    "allowed_domains": ["ikea.com"],
}


def build_system() -> str:
    parts = [BASE_PROMPT, profile.PROMPT]
    parts += [p.PROMPT for p in PROJECTS.values()]
    return "\n\n".join(parts)


class HomeAgent:
    def __init__(self, out_dir: Path, web: bool = True, client: anthropic.Anthropic | None = None):
        self.client = client or anthropic.Anthropic()
        self.out_dir = out_dir
        self.system = build_system()
        self.tools: list[dict] = list(profile.TOOL_SCHEMAS)
        self.handlers = dict(profile.handlers())
        for proj in PROJECTS.values():
            self.tools += proj.TOOL_SCHEMAS
            self.handlers.update(proj.handlers(out_dir))
        if web:
            self.tools.append(WEB_SEARCH_TOOL)
        self.messages: list = []

    def _run_tool(self, name: str, args: dict) -> tuple[str, bool]:
        fn = self.handlers.get(name)
        if fn is None:
            return f"Unknown tool {name}", True
        try:
            return fn(**args), False
        except TypeError as e:  # bad/missing arguments
            return f"Invalid arguments for {name}: {e}", True
        except Exception as e:  # keep the conversation alive; let Claude recover
            return f"{type(e).__name__}: {e}", True

    def send(self, user_text: str, on_text=print, on_tool=None) -> None:
        """One user turn: loop until Claude stops calling tools."""
        self.messages.append({"role": "user", "content": user_text})
        while True:
            response = self.client.beta.messages.create(
                model=MODEL,
                max_tokens=16000,
                system=self.system,
                tools=self.tools,
                messages=self.messages,
                thinking={"type": "adaptive"},
                output_config={"effort": "high"},
                # If a safety classifier declines, retry on a fallback model in the same call.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            # Keep the full content (thinking, tool_use, search results) for the next request.
            self.messages.append({"role": "assistant", "content": response.content})

            for block in response.content:
                if block.type == "text" and block.text.strip():
                    on_text(block.text)

            if response.stop_reason == "pause_turn":  # long server-side web search; continue it
                continue
            if response.stop_reason == "refusal":
                on_text("(The model declined this request.)")
                return
            if response.stop_reason == "max_tokens":
                on_text("(Reply was cut off; ask me to continue.)")
                return
            if response.stop_reason != "tool_use":
                return

            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                if on_tool:
                    on_tool(block.name, block.input)
                content, is_error = self._run_tool(block.name, dict(block.input or {}))
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": content, "is_error": is_error})
            self.messages.append({"role": "user", "content": results})


def main() -> None:
    ap = argparse.ArgumentParser(description="Home improvement agent")
    ap.add_argument("--out", default="output", help="Folder for designs and shopping lists")
    ap.add_argument("--no-web", action="store_true", help="Disable live ikea.com lookups")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    agent = HomeAgent(out, web=not args.no_web)

    def show_tool(name, inp):
        print(f"  [tool] {name} {json.dumps(inp)[:160]}")

    print("Home improvement agent. First project: IKEA PAX wardrobe. Type 'quit' to exit.\n")
    agent.send("Hi! I'd like to design and order an IKEA PAX wardrobe.",
               on_text=lambda t: print(f"\nAgent: {t}\n"), on_tool=show_tool)
    while True:
        try:
            text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text.lower() in {"quit", "exit"}:
            break
        if text:
            agent.send(text, on_text=lambda t: print(f"\nAgent: {t}\n"), on_tool=show_tool)
    print(f"Files are in {out.resolve()}")


if __name__ == "__main__":
    main()
