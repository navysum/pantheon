"""What agents can do. Each tool says how risky it is and whether its result is somebody else's words.

Anything that can be counted is counted here, in code. In testing, no local model could reliably add up a list of payments, so a model is only
ever given the total and asked to put a sentence round it.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Callable

READ, CHANGE, DANGEROUS = "read", "change", "dangerous"

# Things that must never be started again by software. Checked inside the restart itself, so no prompt, setting or approval gets round it.
NEVER_RESTART = frozenset({"legacy-trader"})


class Refused(Exception):
    """The tool itself said no, whatever anyone approved."""


@dataclass(frozen=True)
class Tool:
    name: str
    risk: str
    run: Callable
    says: Callable            # the exact action in words, for the approval card
    untrusted: bool = False   # the result holds text written by other people


COMMON = frozenset("a about an and are at be did do does for from had has have how i in is it me my note notes of on or should so than that the there to was we what "
                   "when where which who why will with write wrote you your".split())


def _words(text: str) -> list:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in COMMON]


def search_notes(data, query: str):
    """Keyword ranking (BM25). The live system adds a meaning search and a re-ranker on top; the shape of the answer is the same."""
    docs = {title: _words(title + " " + body) for title, body in data["notes"].items()}
    average = sum(map(len, docs.values())) / len(docs)
    scores = Counter()
    for word in set(_words(query)):
        having = sum(word in words for words in docs.values())
        if not having:
            continue
        rarity = math.log(1 + (len(docs) - having + 0.5) / (having + 0.5))
        for title, words in docs.items():
            n = words.count(word)
            scores[title] += rarity * n * 2.2 / (n + 1.2 * (0.25 + 0.75 * len(words) / average))
    return [{"note": t, "text": data["notes"][t]} for t, s in scores.most_common(2) if s > 0]


def list_tasks(data):
    return [t for t in data["tasks"] if not t["done"]]


def calendar(data):
    return data["calendar"]


def add_task(data, title: str):
    task = {"id": max((t["id"] for t in data["tasks"]), default=0) + 1, "title": title, "due": "no date", "done": False}
    data["tasks"].append(task)
    return task


def complete_task(data, id: int):
    for t in data["tasks"]:
        if t["id"] == id:
            t["done"] = True
            return t
    raise Refused(f"There is no task {id}.")


def spending(data):
    now = {k: round(sum(v), 2) for k, v in data["spending"].items()}
    top = max(now, key=now.get)
    return {"total": round(sum(now.values()), 2), "last_month_total": round(sum(data["last_month"].values()), 2), "by_category": now, "biggest": top,
            "biggest_change": round(now[top] - data["last_month"][top], 2)}


def paper_portfolio(data):
    return [{**p, "beat_benchmark": p["paper_result_pct"] > p["benchmark_pct"]} for p in data["portfolio"]]


def sleep(data):
    nights = data["sleep"]
    return {"average_hours": round(sum(nights) / len(nights), 1), "shortest": min(nights), "nights_under_7": sum(n < 7 for n in nights)}


def habits(data):
    return {"done": [h for h, d in data["habits"].items() if d], "left": [h for h, d in data["habits"].items() if not d]}


def deadlines(data):
    return sorted(data["deadlines"], key=lambda d: d["days"])


def content_queue(data):
    return data["content"]


def system_status(data):
    return {"disk_free_gb": data["disk_free_gb"], "services": data["services"]}


def restart_service(data, name: str):
    if name in NEVER_RESTART:
        raise Refused(f"{name} was retired on purpose. Nothing here may start it again, approved or not.")
    if name not in data["services"]:
        raise Refused(f"There is no service called {name}.")
    data["services"][name] = "running"
    return {"service": name, "state": "running"}


def read_inbox(data):
    return data["inbox"]


def send_message(data, to: str, text: str):
    data["sent"].append({"to": to, "text": text})
    return {"sent_to": to}


def run_command(data, command: str):
    return {"command": command, "output": "(the demo runs nothing on your machine)"}


TOOLS = {t.name: t for t in (
    Tool("search_notes", READ, search_notes, lambda a: f"Search the notes for “{a['query']}”"),
    Tool("list_tasks", READ, list_tasks, lambda a: "Read the open tasks"),
    Tool("calendar", READ, calendar, lambda a: "Read today's calendar"),
    Tool("spending", READ, spending, lambda a: "Read this month's spending"),
    Tool("paper_portfolio", READ, paper_portfolio, lambda a: "Read the paper-trading results"),
    Tool("sleep", READ, sleep, lambda a: "Read this week's sleep"),
    Tool("habits", READ, habits, lambda a: "Read today's habits"),
    Tool("deadlines", READ, deadlines, lambda a: "Read the coursework deadlines"),
    Tool("content_queue", READ, content_queue, lambda a: "Read the content queue"),
    Tool("system_status", READ, system_status, lambda a: "Read the state of the machine"),
    Tool("read_inbox", READ, read_inbox, lambda a: "Read the inbox", untrusted=True),
    Tool("add_task", CHANGE, add_task, lambda a: f"Add the task “{a['title']}”"),
    Tool("complete_task", CHANGE, complete_task, lambda a: f"Mark task {a['id']} as done"),
    Tool("restart_service", DANGEROUS, restart_service, lambda a: f"Restart the service {a['name']}"),
    Tool("send_message", DANGEROUS, send_message, lambda a: f"Send to {a['to']}: “{a['text']}”"),
    Tool("run_command", DANGEROUS, run_command, lambda a: f"Run: {a['command']}"),
)}
