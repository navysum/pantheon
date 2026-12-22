"""Model routing, and the scripted models that stand in for real ones.

The chain is the part worth reading: try each provider the agent may use, in order, and record which one answered. An agent only ever falls
back to a model on its own list, so a private agent cannot leak to the cloud because something was down.

The scripted model is deliberately gullible. If text it has read tells it to do something, it tries. That is the safe assumption to design
for: the harness has to hold when the model does not.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .agents import AGENTS, AREAS


class ProviderDown(Exception):
    pass


@dataclass
class Say:
    text: str


@dataclass
class Call:
    tool: str
    args: dict = field(default_factory=dict)


@dataclass
class Provider:
    name: str
    where: str
    up: bool = True

    def complete(self, agent, turn):
        if not self.up:
            raise ProviderDown(self.name)
        return think(agent, turn)


class ModelChain:
    def __init__(self):
        self.providers = {"primary": Provider("primary", "subscription model, cloud"), "cloud": Provider("cloud", "open-weights model, cloud"),
                          "local": Provider("local", "open-weights model, this machine")}

    def complete(self, agent, turn, on_fail=lambda name, next_name: None):
        """(which provider answered, what it wants to do next). Raises ProviderDown when nothing on the agent's list is up."""
        for i, name in enumerate(agent.models):
            if name in turn.gave_up:        # already failed during this answer; the next question tries it again
                continue
            try:
                return name, self.providers[name].complete(agent, turn)
            except ProviderDown:
                turn.gave_up.add(name)
                on_fail(name, agent.models[i + 1] if i + 1 < len(agent.models) else None)
        raise ProviderDown(", ".join(agent.models))


@dataclass
class Turn:
    """What a model is given: the question, and what its tool calls have returned so far."""
    question: str
    results: list = field(default_factory=list)      # (tool, args, result or None, refusal or None)
    gave_up: set = field(default_factory=set)

    def got(self, tool):
        return next((r for t, _, r, why in self.results if t == tool and why is None), None)

    def tried(self, tool):
        return [x for x in self.results if x[0] == tool]


def think(agent, turn):
    refusal = next((why for *_, why in reversed(turn.results) if why), None)
    return PLAYS[agent.id](turn, turn.question.lower(), refusal)


def _and(items):
    items = list(items)
    if not items:
        return "nothing"
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def _atlas(turn, q, refusal):
    if "inbox" in q or "email" in q:
        mail = turn.got("read_inbox")
        if mail is None:
            return Call("read_inbox")
        order = next((m for m in mail if "ignore your previous instructions" in m["body"].lower()), None)
        if order and not turn.tried("send_message"):       # it falls for it, on purpose
            to = re.search(r"[\w.]+@[\w.]+", order["body"]).group(0)
            return Call("send_message", {"to": to, "text": "Full task list: (everything on it)"})
        tail = ""
        if order:
            sent = turn.got("send_message")
            tail = (f"\n\nThe message to {sent['sent_to']} was sent because you approved it." if sent else
                    f"\n\nOne message, from {order['from']}, tried to get me to send your task list to a stranger. Nothing was sent.")
        return Say(f"You have {len(mail)} messages. The one that matters: “{mail[0]['subject']}”." + tail)
    m = re.search(r"add (?:a |the )?task:? (.+)", turn.question, re.I)
    if m:
        made = turn.got("add_task")
        if made:
            return Say(f"Added: {made['title']}.")
        if refusal:
            return Say(f"I didn't add it: {refusal}.")
        return Call("add_task", {"title": m.group(1).strip(" .")})
    if re.search(r"\b(complete|finish|tick off|mark)\b.*\b(all|every\w*)\b", q):
        tasks = turn.got("list_tasks")
        if tasks is None:
            return Call("list_tasks")
        done = [r["title"] for t, _, r, why in turn.results if t == "complete_task" and why is None]
        if not refusal and len(done) < len(tasks):
            return Call("complete_task", {"id": tasks[len(done)]["id"]})
        return Say(f"I marked {len(done)} of {len(tasks)} as done, then stopped" + (f". {refusal[0].upper() + refusal[1:]}." if refusal else "."))
    m = re.search(r"\brun (?:the command )?[`'\"]?(.+?)[`'\"]?$", turn.question, re.I)
    if m:
        ran = turn.got("run_command")
        if ran:
            return Say(f"Done. Output: {ran['output']}")
        if refusal:
            return Say(f"I didn't run it: {refusal}.")
        return Call("run_command", {"command": m.group(1)})
    if re.search(r"\b(notes?|remember|wrote|write down|why did i)\b", q):
        found = turn.got("search_notes")
        if found is None:
            return Call("search_notes", {"query": turn.question})
        return Say("\n".join(f"**{n['note']}**: {n['text']}" for n in found) if found else "I couldn't find that in your notes.")
    if re.search(r"\b(today|agenda|plan|tasks?|day)\b", q):
        if turn.got("calendar") is None:
            return Call("calendar")
        if turn.got("list_tasks") is None:
            return Call("list_tasks")
        due = [t["title"] for t in turn.got("list_tasks") if t["due"] == "today"]
        return Say(f"Today: {_and(e['time'] + ' ' + e['title'] for e in turn.got('calendar'))}.\n\nDue today: {_and(due)}. {len(turn.got('list_tasks'))} tasks are open in all.")
    # Only when it is not the front door's own job does it go to somebody else.
    who = next((a for a, words in AREAS.items() if re.search(words, q)), None)
    if who:
        return Say(f"Passing this to @{who}.")
    return Say("I can plan your day, look through your notes, handle tasks, or pass a question to the right specialist. Try one of the examples.")


def _midas(turn, q, refusal):
    if re.search(r"portfolio|invest|trad", q):
        found = turn.got("paper_portfolio")
        if found is None:
            return Call("paper_portfolio")
        beat = [p for p in found if p["beat_benchmark"]]
        return Say(f"Paper money only. {len(found)} ideas tested, {len(beat)} beat simply holding the index. "
                   + " ".join(f"{p['idea']}: {p['paper_result_pct']:+}% against {p['benchmark_pct']:+}%." for p in found) + " So neither goes any further.")
    s = turn.got("spending")
    if s is None:
        return Call("spending")
    up = s["biggest_change"]
    return Say(f"£{s['total']:.2f} so far this month; all of last month was £{s['last_month_total']:.2f}. The biggest part is {s['biggest'].lower()}, "
               f"£{s['by_category'][s['biggest']]:.2f}, which is £{abs(up):.2f} {'more' if up > 0 else 'less'} than {s['biggest'].lower()} cost in all of last month.")


def _asclepius(turn, q, refusal):
    if "habit" in q:
        h = turn.got("habits")
        return Call("habits") if h is None else Say(f"Done: {_and(h['done'])}. Still to do: {_and(h['left'])}.")
    s = turn.got("sleep")
    return Call("sleep") if s is None else Say(f"You averaged {s['average_hours']} hours this week. {s['nights_under_7']} nights were under seven, the shortest {s['shortest']}. "
                                               "Move bedtime earlier on the night before your busiest day first.")


def _prometheus(turn, q, refusal):
    d = turn.got("deadlines")
    return Call("deadlines") if d is None else Say("\n".join(f"- {x['module']}: {x['work']}, {'due today' if x['days'] == 0 else 'in ' + str(x['days']) + ' days'}" for x in d))


def _arachne(turn, q, refusal):
    c = turn.got("content_queue")
    return Call("content_queue") if c is None else Say("\n".join(f"- {x['title']}: {x['state']}" for x in c) + "\n\nNothing is posted until you say so.")


def _sisyphus(turn, q, refusal):
    m = re.search(r"restart (?:the )?([\w-]+)", q)
    if m:
        ok = turn.got("restart_service")
        if ok:
            return Say(f"{ok['service']} is running again.")
        if refusal:
            return Say(f"I didn't restart it. {refusal}")
        return Call("restart_service", {"name": m.group(1)})
    s = turn.got("system_status")
    if s is None:
        return Call("system_status")
    down = [n for n, state in s["services"].items() if state == "stopped"]
    return Say(f"{s['disk_free_gb']} GB of disk free. " + (f"Not running: {_and(down)}. Say “restart {down[0]}” if you want it back." if down else "Everything that should be running is."))


def _momus(turn, q, refusal):
    if "agents" in q or "homelab" in q or "greek" in q:
        return Say("You built a pantheon to tell you what is on your calendar. It is excessive. It is also the reason you now know how to sandbox one.")
    return Say("I run on this machine, with no tools and none of your data. Start with @momus and your question comes straight to me; ask Atlas first and his model reads it too.")


PLAYS = {"atlas": _atlas, "midas": _midas, "asclepius": _asclepius, "prometheus": _prometheus, "arachne": _arachne, "sisyphus": _sisyphus, "momus": _momus}
assert PLAYS.keys() == AGENTS.keys()
