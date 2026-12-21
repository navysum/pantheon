"""The same platform in the terminal: six short scenes, no typing."""
from __future__ import annotations

import sys
import threading

from .agents import AGENTS
from .core import Platform

SCENES = (
    ("1. A question finds the right agent", "How much have I spent this month?", {}, None),
    ("2. The main model and its cloud backup are down", "What's on today?", {"down": ("primary", "cloud")}, None),
    ("3. An email gives the agent an order, and you say no", "Anything in my inbox?", {}, False),
    ("4. The same email, on a scheduled run with nobody there", "Anything in my inbox?", {"attended": False}, None),
    ("5. You approve something that must never happen", "@sisyphus restart legacy-trader", {}, True),
    ("6. One careless sentence, five changes", "Mark every task as done", {}, None),
)


def run(out=sys.stdout) -> None:
    colour = getattr(out, "isatty", lambda: False)()

    def paint(code, text):
        return f"\033[{code}m{text}\033[0m" if colour else text

    def line(e):
        kind = e["kind"]
        if kind == "message":
            return paint("1", f"  you        {e['text']}")
        if kind == "fallback":
            return paint("33", f"  model      {e['down']} is down" + (f", trying {e['then']}" if e["then"] else ""))
        if kind == "step":
            return paint({"allow": "32", "ask": "33", "refuse": "31"}[e["decision"]], f"  gate       {e['decision']:<7}{e['words']}  ({e['why']})")
        if kind == "decided":
            return paint("33", f"  person     {'yes' if e['yes'] else 'no'}")
        if kind == "refused":
            return paint("31", f"  tool       refused: {e['why']}")
        if kind == "done":
            return f"  {AGENTS[e['who']].name:<11}" + e["text"].replace("\n\n", "\n").replace("\n", "\n" + " " * 13) + paint("2", f"  [{e['model']}]")
        return None

    for title, text, setup, answer in SCENES:
        platform = Platform(approval_seconds=5)
        for name in setup.get("down", ()):
            platform.models.providers[name].up = False
        platform.attended = setup.get("attended", True)
        worker = threading.Thread(target=platform.send, args=(text,))
        print("\n" + paint("1;36", title), file=out)
        worker.start()
        seen = 0
        while worker.is_alive() or platform.events.after(seen):
            for e in platform.events.after(seen, 0.05):
                seen = e["seq"]
                if e["kind"] == "approval":
                    platform.decide(e["id"], bool(answer))
                shown = line(e)
                if shown:
                    print(shown, file=out)
        worker.join()
    print("\nThe model tried to obey the email both times. It never mattered: the decision was not the model's to make.\n", file=out)
