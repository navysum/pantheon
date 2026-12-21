"""The team. An agent is configuration, not code: a name, a job, the tools it may use and the models it may think with."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    emoji: str
    job: str
    tools: frozenset          # everything else does not exist for this agent
    models: tuple = ("primary", "cloud", "local")


def _agent(id, name, emoji, job, *tools, models=("primary", "cloud", "local")):
    return Agent(id, name, emoji, job, frozenset(tools), models)


AGENTS = {a.id: a for a in (
    _agent("atlas", "Atlas", "🗺️", "Front door: plans, tasks, notes, and passing questions on",
           "search_notes", "list_tasks", "calendar", "add_task", "complete_task", "read_inbox", "send_message", "run_command"),
    _agent("midas", "Midas", "👑", "Money", "search_notes", "spending", "paper_portfolio"),
    _agent("asclepius", "Asclepius", "🩺", "Health and habits", "search_notes", "sleep", "habits"),
    _agent("prometheus", "Prometheus", "🔥", "Study", "search_notes", "deadlines"),
    _agent("arachne", "Arachne", "🕸️", "Content", "search_notes", "content_queue"),
    _agent("sisyphus", "Sisyphus", "🪨", "Systems", "search_notes", "system_status", "restart_service"),
    # Unfiltered, so: no tools at all, and only the model that runs on this machine. If that is down he says so; he never borrows a cloud one.
    _agent("momus", "Momus", "🎭", "Unfiltered, private answers", models=("local",)),
)}

# What the front door listens for. The live system asks the model to decide; the outcome is the same one-line hand-off.
AREAS = {
    "midas": r"\b(spen[dt]\w*|money|budget|portfolio|invest\w*)\b",
    "asclepius": r"\b(sle(?:ep|pt)|recovery|habits?|training)\b",
    "prometheus": r"\b(coursework|deadlines?|modules?|revis\w+|exam)\b",
    "arachne": r"\b(caption|posts?|instagram|content)\b",
    "sisyphus": r"\b(disk|memory|services?|restart|server)\b",
    "momus": r"\b(blunt(?:ly)?|unfiltered|straight answer|no lectur\w+)\b",
}
