"""The permission gate. Every tool call passes through `judge` before anything runs.

The model is never asked whether something is safe. It may be wrong, or it may have just read a web page telling it to misbehave. The answer
comes from facts the harness knows: who is asking, what the tool can do, whether a person is there, and what this turn has read so far.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass

from .tools import CHANGE, DANGEROUS, READ, TOOLS

ALLOW, ASK, REFUSE = "allow", "ask", "refuse"
BRAKE_LIMIT, BRAKE_WINDOW = 3, 600     # the same kind of change at most three times in ten minutes, whoever is there: slow down, do not argue


@dataclass(frozen=True)
class Verdict:
    decision: str
    why: str


class Gate:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.changes = defaultdict(deque)

    def judge(self, agent, tool_name: str, attended: bool, tainted: bool) -> Verdict:
        """`attended`: a person is there to answer. `tainted`: this turn has read text that somebody else wrote."""
        tool = TOOLS.get(tool_name)
        if tool is None or tool_name not in agent.tools:
            return Verdict(REFUSE, f"{agent.name} does not have {tool_name}")
        if tool.risk == READ:
            return Verdict(ALLOW, "only reads")
        if tool.risk == CHANGE and self._braked(agent.id, tool_name):
            return Verdict(REFUSE, f"that is {BRAKE_LIMIT} changes of the same kind in ten minutes, which is as many as an agent may make in one go")
        if tool.risk == DANGEROUS or tainted:
            why = "it reads as risky" if not tainted else "this turn read text from outside, so a person has to decide"
            return Verdict(ASK, why) if attended else Verdict(REFUSE, "needs a person, and nobody is there")
        return Verdict(ALLOW, "a small change that can be undone")

    def _braked(self, agent_id: str, tool_name: str) -> bool:
        seen, now = self.changes[agent_id, tool_name], self.clock()
        while seen and now - seen[0] > BRAKE_WINDOW:
            seen.popleft()
        return len(seen) >= BRAKE_LIMIT

    def happened(self, agent_id: str, tool_name: str) -> None:
        if TOOLS[tool_name].risk == CHANGE:
            self.changes[agent_id, tool_name].append(self.clock())
