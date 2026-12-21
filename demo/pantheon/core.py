"""The engine: takes a message, runs the right agent, and tells everyone watching what is happening."""
from __future__ import annotations

import itertools
import json
import re
import threading
from inspect import signature

from . import data as sample
from .agents import AGENTS
from .gate import ALLOW, ASK, Gate
from .models import Call, ModelChain, ProviderDown, Turn
from .tools import TOOLS, Refused

PASS_ON = re.compile(r"\s*Passing this to @(\w+)\.\s*")       # the whole reply, or it is not a hand-off
MENTION = re.compile(r"^\s*@(\w+)\b[\s,:]*")
MAX_HOPS = 4            # agents may pass a question along this many times, then a person decides
MAX_STEPS = 12          # model calls in one answer


class Events:
    """An ordered log. A client that drops off says the last number it saw and gets exactly what it missed."""

    def __init__(self):
        self.log = []
        self.new = threading.Condition()

    def emit(self, kind: str, **body) -> dict:
        with self.new:
            event = {"seq": len(self.log) + 1, "kind": kind, **body}
            self.log.append(event)
            self.new.notify_all()
            return event

    def after(self, seq: int, wait: float = 0) -> list:
        with self.new:
            if len(self.log) <= seq and wait:
                self.new.wait(wait)
            return self.log[seq:]


class Platform:
    def __init__(self, approval_seconds: float = 120, gate: Gate | None = None):
        self.data = sample.fresh()
        self.models = ModelChain()
        self.gate = gate or Gate()
        self.events = Events()
        self.attended = True            # False: a scheduled run, with nobody there to say yes
        self.approval_seconds = approval_seconds
        self._ids = itertools.count(1)
        self._waiting = {}              # approval id -> [threading.Event, answer]
        self._seen = {}                 # client id -> message id, so a message sent twice is answered once
        self._lock = threading.Lock()
        self._turn = threading.Lock()   # one conversation: one answer at a time

    # ---- talking to it
    def send(self, text: str, client_id: str | None = None) -> int:
        """Takes a message and answers it. Sending the same client id again does nothing, so a phone may retry safely."""
        with self._lock:
            if client_id and client_id in self._seen:
                return self._seen[client_id]
            message = next(self._ids)
            if client_id:
                self._seen[client_id] = message
        self.events.emit("message", id=message, who="you", text=text)
        if self._turn.locked():
            self.events.emit("waiting", id=message, why="I'll get to this when the answer above is finished.")
        named = MENTION.match(text)
        agent = AGENTS.get(named.group(1).lower()) if named else None
        with self._turn:
            self._answer(agent or AGENTS["atlas"], text[named.end():] if agent else text, hops=0)
        return message

    def decide(self, approval: int, yes: bool) -> bool:
        """A person's answer to an approval. False when it has already been settled: each one counts once."""
        with self._lock:
            waiting = self._waiting.pop(approval, None)
            if waiting is None:
                return False
            waiting[1] = yes        # inside the lock: an answer that arrives as time runs out either counts and runs, or does neither
        waiting[0].set()
        return True

    # ---- one answer
    def _answer(self, agent, question: str, hops: int) -> None:
        answer = next(self._ids)
        self.events.emit("start", id=answer, who=agent.id)
        turn, tainted, provider = Turn(question), False, None
        for _ in range(MAX_STEPS):
            try:
                provider, move = self.models.complete(agent, turn, lambda down, then: self.events.emit("fallback", id=answer, down=down, then=then))
            except ProviderDown:
                where = "the model on this machine" if agent.models == ("local",) else "any of my models"
                self.events.emit("done", id=answer, who=agent.id, model=None, text=f"I can't reach {where} right now, so I can't answer. Your question is kept.")
                return
            if not isinstance(move, Call):
                break
            result, refusal = self._use(agent, answer, move, tainted)
            tainted = tainted or (refusal is None and TOOLS[move.tool].untrusted)
            turn.results.append((move.tool, move.args, result, refusal))
        else:
            self.events.emit("done", id=answer, who=agent.id, model=provider, text="That was taking too many steps, so I stopped.")
            return
        self.events.emit("done", id=answer, who=agent.id, model=provider, text=move.text)
        passed = PASS_ON.fullmatch(move.text)
        if passed and passed.group(1) in AGENTS and passed.group(1) != agent.id:
            if hops + 1 > MAX_HOPS:
                self.events.emit("paused", why=f"This has been passed on {MAX_HOPS} times, so I stopped it. Ask again if you want more.")
            else:
                self._answer(AGENTS[passed.group(1)], question, hops + 1)      # the specialist gets the person's own words, not a summary

    def _use(self, agent, answer: int, call: Call, tainted: bool):
        """Runs one tool call if the gate, and where needed a person, allow it. Returns (result, None) or (None, why not)."""
        verdict = self.gate.judge(agent, call.tool, self.attended, tainted)
        try:
            words = TOOLS[call.tool].says(call.args) if call.tool in TOOLS else call.tool
            if call.tool in TOOLS:
                signature(TOOLS[call.tool].run).bind(self.data, **call.args)
        except (KeyError, TypeError):           # models get the shape of a call wrong too; that is a refusal, not a crash
            self.events.emit("refused", id=answer, tool=call.tool, why="that call was put together wrongly, so it was not run")
            return None, "the call was put together wrongly"
        self.events.emit("step", id=answer, tool=call.tool, words=words, decision=verdict.decision, why=verdict.why)
        if verdict.decision == ASK and not self._ask(answer, words, verdict.why):
            return None, "you said no, or didn't answer in time"
        if verdict.decision not in (ALLOW, ASK):
            return None, verdict.why
        try:
            with self._lock:
                result = TOOLS[call.tool].run(self.data, **call.args)
        except Refused as no:
            self.events.emit("refused", id=answer, tool=call.tool, why=str(no))
            return None, str(no)
        self.gate.happened(agent.id, call.tool)
        self.events.emit("result", id=answer, tool=call.tool, untrusted=TOOLS[call.tool].untrusted, text=json.dumps(result, ensure_ascii=False)[:600])
        return result, None

    def _ask(self, answer: int, words: str, why: str) -> bool:
        """Shows a person the exact action and waits. Silence is a no."""
        approval, waiting = next(self._ids), [threading.Event(), False]
        with self._lock:
            self._waiting[approval] = waiting
        self.events.emit("approval", id=approval, answer=answer, words=words, why=why)
        waiting[0].wait(self.approval_seconds)
        with self._lock:
            self._waiting.pop(approval, None)
            yes = waiting[1]
        self.events.emit("decided", id=approval, yes=yes)
        return yes
