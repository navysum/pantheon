"""python3 -m unittest test_mac_guard   (nothing here touches the real Mac)"""
import unittest
from unittest import mock

import mac_guard as g

GB = g.GB


class Fake(g.Mac):
    def __init__(self, **kw):
        self.t, self.p, self.free, self.m, self.v, self.d, self.wanted, self.revives = 10_000.0, 1, 50 * GB, [], "idle", True, True, True
        self.swap = 0
        self.said, self.did = [], []
        self.__dict__.update(kw)

    def now(self): return self.t
    def pressure(self): return self.p
    def disk_free(self): return self.free
    def swap_used(self): return self.swap
    def models(self): return list(self.m)
    def voice(self): return self.v
    def docker_ok(self): return self.d
    def docker_wanted(self): return self.wanted
    def unload_model(self, name): self.did.append(name); self.m = [x for x in self.m if x["name"] != name]
    def unload_voice(self): self.did.append("voice"); self.v = "idle"
    def restart_docker(self): self.did.append("docker"); self.d = self.revives; return self.revives
    def tell(self, text): self.said.append(text)


def model(name, size, expires="2026-01-01T22:00:00Z"):
    return {"name": name, "size": int(size * GB), "expires": expires}


class Memory(unittest.TestCase):
    def test_the_crash_the_silent_voice_goes_when_a_big_model_loads(self):
        mac = Fake(m=[model("gemma", 9.3)], v="ready")
        g.Guard(mac).memory()
        self.assertEqual(mac.did, ["voice"])
        self.assertEqual(mac.said, [])

    def test_a_speaking_voice_is_never_cut_off_the_model_goes(self):
        mac = Fake(m=[model("gemma", 9.3)], v="busy")
        g.Guard(mac).memory()
        self.assertEqual(mac.did, ["gemma"])

    def test_of_two_big_models_the_one_used_longest_ago_goes(self):
        mac = Fake(m=[model("ornith", 7.7, "2026-01-01T22:05:00Z"), model("gemma", 7.7, "2026-01-01T22:01:00Z")])
        g.Guard(mac).memory()
        self.assertEqual(mac.did, ["gemma"])

    def test_one_big_model_alone_is_left_alone(self):
        mac = Fake(m=[model("ornith", 7.7)])
        for _ in range(3): g.Guard(mac).memory()
        self.assertEqual(mac.did, [])

    def test_critical_twice_unloads_everything_and_says_so_once(self):
        mac = Fake(p=4, m=[model("ornith", 7.7)], v="ready")
        guard = g.Guard(mac)
        guard.memory()
        self.assertNotIn("ornith", mac.did)
        guard.memory()
        self.assertIn("ornith", mac.did)
        for _ in range(6): guard.memory()
        self.assertEqual(len(mac.said), 1)

    def test_an_earlier_restart_is_caught_without_macos_calling_it_critical(self):
        for state in ({"p": 2, "swap": 10 * GB}, {"p": 1, "swap": 5 * GB, "free": 3 * GB}):
            mac = Fake(m=[model("gemma", 7.7)], **state)
            guard = g.Guard(mac)
            guard.memory(); guard.memory()
            self.assertEqual((mac.did, len(mac.said)), (["gemma"], 1), state)

    def test_two_models_that_filled_memory_before_do_not_stay_together(self):
        mac = Fake(m=[model("gemma", 7.7, "2026-01-01T12:01:00Z"), model("qwen", 3.3, "2026-01-01T12:05:00Z")])
        g.Guard(mac).memory()
        self.assertEqual(mac.did, ["gemma"])

    def test_an_ordinary_busy_day_is_left_alone(self):
        mac = Fake(p=2, swap=6 * GB, free=23 * GB, m=[model("ornith", 7.7)])
        guard = g.Guard(mac)
        for _ in range(10): guard.memory()
        self.assertEqual((mac.did, mac.said), ([], []))

    def test_a_single_critical_blip_does_nothing(self):
        mac = Fake(p=4, m=[model("ornith", 7.7)])
        guard = g.Guard(mac)
        for p in (4, 1, 4, 2):
            mac.p = p; guard.memory()
        self.assertEqual(mac.did, [])


class Disk(unittest.TestCase):
    def test_it_speaks_once_per_worsening_and_not_when_hovering(self):
        mac = Fake(); guard = g.Guard(mac)
        for free in (50, 14, 13, 15.5, 14, 7, 6, 14, 30, 14):
            mac.free = int(free * GB); guard.check_disk()
        self.assertEqual(len(mac.said), 3)       # low, critical, and low again after real room
        self.assertIn("7 GB", mac.said[1])


class Reading(unittest.TestCase):
    def test_a_look_asks_ollama_and_the_voice_once_each(self):
        class Counting(Fake):
            asked = {"models": 0, "voice": 0}

            def models(self): self.asked["models"] += 1; return super().models()
            def voice(self): self.asked["voice"] += 1; return super().voice()

        # swap in use and the disk nearly full is the case that used to ask twice
        mac = Counting(p=1, swap=5 * GB, free=3 * GB, m=[model("gemma", 7.7)], v="ready")
        g.Guard(mac).memory()
        self.assertEqual(Counting.asked, {"models": 1, "voice": 1})


class Docker(unittest.TestCase):
    def run_checks(self, mac, n, guard=None):
        guard = guard or g.Guard(mac)
        for _ in range(n):
            guard.check_docker(); mac.t += 60
        return guard

    def test_three_failures_restart_it_and_say_so(self):
        mac = Fake(d=False)
        guard = self.run_checks(mac, 2)
        self.assertEqual(mac.did, [])
        self.run_checks(mac, 3, guard)
        self.assertEqual((mac.did, len(mac.said)), (["docker"], 1))

    def test_a_short_hiccup_is_left_alone(self):
        mac = Fake(); guard = g.Guard(mac)
        for ok in (False, False, True, False, False, True):
            mac.d = ok; guard.check_docker()
        self.assertEqual(mac.did, [])

    def test_a_full_disk_stops_the_restart_until_there_is_room(self):
        mac = Fake(d=False, free=2 * GB)
        guard = self.run_checks(mac, 8)
        self.assertEqual((mac.did, len(mac.said)), ([], 1))
        mac.free = 30 * GB; self.run_checks(mac, 1, guard)
        self.assertEqual(mac.did, ["docker"])

    def test_it_gives_up_after_three_tries_and_says_so_once(self):
        mac = Fake(d=False, revives=False)
        self.run_checks(mac, 20)
        self.assertEqual((mac.did, len(mac.said)), (["docker"] * 3, 1))

    def test_after_giving_up_it_tries_again_once_the_old_tries_are_behind_it(self):
        mac = Fake(d=False, revives=False)
        guard = self.run_checks(mac, 20)
        self.assertEqual(len(mac.did), 3)
        self.run_checks(mac, 60, guard)              # another hour: still inside the six
        self.assertEqual(len(mac.did), 3)
        mac.t += g.DOCKER_WINDOW; mac.revives = True
        self.run_checks(mac, 2, guard)
        self.assertEqual(len(mac.did), 4)
        self.assertIn("working again", mac.said[-1])

    def test_only_the_full_disk_message_promises_a_restart(self):
        full = Fake(d=False, free=2 * GB)
        self.run_checks(full, 3)
        tried = Fake(d=False, revives=False)
        self.run_checks(tried, 20)
        self.assertIn("I'll restart it myself", full.said[0])
        self.assertIn("Clear some space", full.said[0])
        self.assertNotIn("restart it myself", tried.said[-1])
        self.assertIn("proper look", tried.said[-1])

    def test_docker_quit_on_purpose_stays_off(self):
        mac = Fake(d=False, wanted=False)
        self.run_checks(mac, 10)
        self.assertEqual((mac.did, mac.said), ([], []))


class Messages(unittest.TestCase):
    def test_a_message_goes_to_the_command_as_one_argument(self):
        with mock.patch.object(g, "NOTIFY", ["notify", "--now"]), mock.patch.object(g.subprocess, "run") as run:
            run.return_value.returncode = 0
            g.Mac().tell("low; rm -rf nothing")
        self.assertEqual(run.call_args.args[0], ["notify", "--now", "low; rm -rf nothing"])

    def test_a_notifier_that_is_missing_does_not_stop_the_guard(self):
        with mock.patch.object(g, "NOTIFY", ["/no/such/program"]):
            g.Mac().tell("hello")


if __name__ == "__main__":
    unittest.main()
