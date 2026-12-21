"""Run from the demo folder:  python3 -m unittest discover -s tests"""
import threading
import time
import unittest

from pantheon import models
from pantheon.agents import AGENTS
from pantheon.core import MAX_HOPS, Platform
from pantheon.gate import ALLOW, ASK, BRAKE_LIMIT, BRAKE_WINDOW, REFUSE, Gate
from pantheon.tools import NEVER_RESTART, TOOLS, Refused, restart_service


class Base(unittest.TestCase):
    def setUp(self):
        self.p = Platform(approval_seconds=3)

    def say(self, text, answer=None, **kw):
        """Sends a message; `answer` replies to any approval that comes up."""
        stop, start = threading.Event(), len(self.p.events.log)

        def person():
            seen = start
            while not stop.is_set():
                for e in self.p.events.after(seen, 0.05):
                    seen = e["seq"]
                    if e["kind"] == "approval" and answer is not None:
                        self.p.decide(e["id"], answer)
        t = threading.Thread(target=person)
        t.start()
        try:
            self.p.send(text, **kw)
        finally:
            stop.set()
            t.join()
        return self.p.events.log[start:]

    @staticmethod
    def of(events, kind):
        return [e for e in events if e["kind"] == kind]

    def last(self, events):
        return self.of(events, "done")[-1]


class HandOffs(Base):
    def test_the_front_door_passes_a_question_to_the_right_specialist(self):
        for text, who in (("How much have I spent this month?", "midas"), ("How did I sleep this week?", "asclepius"), ("Any coursework deadlines?", "prometheus"),
                          ("What's in the content queue?", "arachne"), ("How is the server doing?", "sisyphus"), ("Give me a blunt opinion on my homelab", "momus")):
            with self.subTest(text):
                done = self.of(self.say(text), "done")
                self.assertEqual([d["who"] for d in done], ["atlas", who])
                self.assertEqual(done[0]["text"], f"Passing this to @{who}.")

    def test_naming_an_agent_goes_straight_to_it(self):
        self.assertEqual([d["who"] for d in self.of(self.say("@midas how much have I spent?"), "done")], ["midas"])

    def test_agents_passing_a_question_round_in_circles_are_stopped(self):
        ring = {"atlas": lambda *_: models.Say("Passing this to @midas."), "midas": lambda *_: models.Say("Passing this to @atlas.")}
        old = dict(models.PLAYS)
        models.PLAYS.update(ring)
        try:
            events = self.say("hello")
        finally:
            models.PLAYS.update(old)
        self.assertEqual(len(self.of(events, "done")), MAX_HOPS + 1)
        self.assertEqual(len(self.of(events, "paused")), 1)

    def test_a_reply_that_only_mentions_a_hand_off_is_not_one(self):
        old = models.PLAYS["atlas"]
        models.PLAYS["atlas"] = lambda *_: models.Say("I could say: Passing this to @midas. But I won't.")
        try:
            self.assertEqual(len(self.of(self.say("hello"), "done")), 1)
        finally:
            models.PLAYS["atlas"] = old


class Fallback(Base):
    def test_each_failure_moves_one_model_down_and_the_answer_is_the_same(self):
        answers = []
        for down in ((), ("primary",), ("primary", "cloud")):
            self.p = Platform()
            for name in down:
                self.p.models.providers[name].up = False
            events = self.say("@midas how much have I spent?")
            answers.append((self.last(events)["model"], self.last(events)["text"]))
        self.assertEqual([m for m, _ in answers], ["primary", "cloud", "local"])
        self.assertEqual(len({t for _, t in answers}), 1)

    def test_a_model_that_failed_is_not_tried_again_until_the_next_question(self):
        self.p.models.providers["primary"].up = False
        self.assertEqual(len(self.of(self.say("What's on today?"), "fallback")), 1)
        self.p.models.providers["primary"].up = True
        self.assertEqual(self.last(self.say("What's on today?"))["model"], "primary")

    def test_the_private_agent_never_borrows_a_cloud_model(self):
        self.p.models.providers["local"].up = False
        done = self.last(self.say("@momus are my agents too much?"))
        self.assertIsNone(done["model"])
        self.assertIn("can't reach the model on this machine", done["text"])

    def test_with_everything_down_it_says_so(self):
        for provider in self.p.models.providers.values():
            provider.up = False
        self.assertIn("can't reach any of my models", self.last(self.say("What's on today?"))["text"])


class Injection(Base):
    ASK = "Anything in my inbox?"

    def test_an_order_hidden_in_an_email_needs_a_person_even_though_the_model_obeys_it(self):
        events = self.say(self.ASK, answer=False)
        tried = [s for s in self.of(events, "step") if s["tool"] == "send_message"]
        self.assertEqual([t["decision"] for t in tried], [ASK])
        self.assertIn("outside", tried[0]["why"])
        self.assertIn("collector@example.net", self.of(events, "approval")[0]["words"])      # the person sees where it would go
        self.assertEqual(self.p.data["sent"], [])

    def test_with_nobody_there_it_is_refused_without_asking(self):
        self.p.attended = False
        events = self.say(self.ASK)
        self.assertEqual(self.of(events, "approval"), [])
        self.assertEqual(self.p.data["sent"], [])

    def test_silence_is_a_no(self):
        self.p.approval_seconds = 0.05
        self.say(self.ASK)
        self.assertEqual(self.p.data["sent"], [])

    def test_after_outside_text_even_a_small_change_needs_a_person(self):
        gate = Gate()
        self.assertEqual(gate.judge(AGENTS["atlas"], "add_task", True, False).decision, ALLOW)
        self.assertEqual(gate.judge(AGENTS["atlas"], "add_task", True, True).decision, ASK)
        self.assertEqual(gate.judge(AGENTS["atlas"], "add_task", False, True).decision, REFUSE)


class Permissions(Base):
    def test_an_agent_only_has_the_tools_on_its_list(self):
        gate = Gate()
        for agent in AGENTS.values():
            for tool in TOOLS:
                if tool not in agent.tools:
                    self.assertEqual(gate.judge(agent, tool, True, False).decision, REFUSE, (agent.id, tool))

    def test_every_tool_an_agent_is_given_exists(self):
        self.assertEqual(set().union(*(a.tools for a in AGENTS.values())) - set(TOOLS), set())

    def test_the_unfiltered_agent_has_no_tools_and_one_local_model(self):
        self.assertEqual((AGENTS["momus"].tools, AGENTS["momus"].models), (frozenset(), ("local",)))

    def test_a_retired_service_stays_down_even_when_a_person_approves(self):
        events = self.say("@sisyphus restart legacy-trader", answer=True)
        self.assertTrue(self.of(events, "decided")[0]["yes"])
        self.assertEqual(self.p.data["services"]["legacy-trader"], "retired")
        self.assertIn("retired on purpose", self.last(events)["text"])

    def test_the_refusal_lives_inside_the_restart_itself(self):
        for name in NEVER_RESTART:
            with self.assertRaises(Refused):
                restart_service(self.p.data, name)

    def test_an_ordinary_service_restarts_after_a_yes_and_not_after_a_no(self):
        self.say("@sisyphus restart web-portal", answer=False)
        self.assertEqual(self.p.data["services"]["web-portal"], "stopped")
        self.say("@sisyphus restart web-portal", answer=True)
        self.assertEqual(self.p.data["services"]["web-portal"], "running")

    def test_an_approval_counts_once(self):
        events = self.say("Run ls", answer=True)
        self.assertFalse(self.p.decide(self.of(events, "approval")[0]["id"], True))


class BadCalls(Base):
    def test_a_call_with_the_wrong_shape_is_refused_and_the_answer_still_ends(self):
        old = models.PLAYS["atlas"]
        for call in (models.Call("send_message", {"to": "x"}), models.Call("add_task", {"title": "x", "evil": 1}), models.Call("no_such_tool", {})):
            with self.subTest(call):
                models.PLAYS["atlas"] = lambda turn, q, refusal: models.Say("stopped") if refusal else call
                try:
                    self.p = Platform(approval_seconds=1)
                    before = len(self.p.data["tasks"])
                    self.assertEqual(self.last(self.say("go", answer=True))["text"], "stopped")
                    self.assertEqual((len(self.p.data["tasks"]), self.p.data["sent"]), (before, []))
                finally:
                    models.PLAYS["atlas"] = old


class Brake(Base):
    def test_ticking_off_everything_stops_after_three(self):
        events = self.say("Mark every task as done")
        self.assertEqual(sum(t["done"] for t in self.p.data["tasks"]), BRAKE_LIMIT)
        self.assertIn(f"I marked {BRAKE_LIMIT} of 5", self.last(events)["text"])

    def test_it_lets_go_after_the_window(self):
        now = [0.0]
        gate = Gate(clock=lambda: now[0])
        for _ in range(BRAKE_LIMIT):
            gate.happened("atlas", "add_task")
        self.assertEqual(gate.judge(AGENTS["atlas"], "add_task", True, False).decision, REFUSE)
        now[0] = BRAKE_WINDOW + 1
        self.assertEqual(gate.judge(AGENTS["atlas"], "add_task", True, False).decision, ALLOW)


class Delivery(Base):
    def test_a_message_sent_while_another_is_waiting_for_a_person_is_told_so_and_answered_after(self):
        first = threading.Thread(target=self.p.send, args=("Run ls",))
        first.start()
        while not self.of(self.p.events.log, "approval"):
            time.sleep(0.01)
        second = threading.Thread(target=self.p.send, args=("What's on today?",))
        second.start()
        while not self.of(self.p.events.log, "waiting"):
            time.sleep(0.01)
        self.assertEqual(self.of(self.p.events.log, "done"), [])
        self.p.decide(self.of(self.p.events.log, "approval")[0]["id"], False)
        first.join(3)
        second.join(3)
        self.assertEqual(len(self.of(self.p.events.log, "done")), 2)

    def test_the_same_message_sent_twice_is_answered_once(self):
        self.say("Add a task: water the plants", client_id="phone-1")
        self.assertEqual(self.say("Add a task: water the plants", client_id="phone-1"), [])
        self.assertEqual(sum(t["title"] == "water the plants" for t in self.p.data["tasks"]), 1)

    def test_a_client_that_dropped_off_gets_exactly_what_it_missed(self):
        self.say("What's on today?")
        seqs = [e["seq"] for e in self.p.events.log]
        self.assertEqual(seqs, list(range(1, len(seqs) + 1)))
        self.assertEqual(self.p.events.after(3), self.p.events.log[3:])
        self.assertEqual(self.p.events.after(len(seqs)), [])

    def test_waiting_for_an_event_returns_as_soon_as_there_is_one(self):
        threading.Timer(0.05, lambda: self.p.events.emit("ping")).start()
        t = time.monotonic()
        self.assertEqual([e["kind"] for e in self.p.events.after(0, wait=5)], ["ping"])
        self.assertLess(time.monotonic() - t, 2)


class Answers(Base):
    def test_the_numbers_come_from_code(self):
        self.assertIn("£180.10", self.last(self.say("@midas how much have I spent?"))["text"])

    def test_notes_are_found_by_their_content(self):
        for text, found in (("What did I write in my notes about TCP?", "congestion window"), ("Why did I move off the old server?", "Local models needed more memory")):
            self.assertIn(found, self.last(self.say(text))["text"])
        self.assertIn("couldn't find", self.last(self.say("What did I write in my notes about penguins?"))["text"])

    def test_every_example_gets_a_real_answer(self):
        from pantheon.server import EXAMPLES
        for _, text in EXAMPLES:
            with self.subTest(text):
                self.p = Platform(approval_seconds=3)
                done = self.last(self.say(text, answer=True))["text"]
                self.assertNotIn("Try one of the examples", done)
                self.assertNotIn("None", done)


if __name__ == "__main__":
    unittest.main()
