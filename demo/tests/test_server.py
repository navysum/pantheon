"""The web page's API, over a real socket."""
import http.client
import json
import socket
import threading
import time
import unittest
from http.server import ThreadingHTTPServer

from pantheon.core import Platform
from pantheon.server import Handler


class Server(unittest.TestCase):
    def setUp(self):
        self.platform = Platform(approval_seconds=5)
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), type("H", (Handler,), {"platform": self.platform}))
        self.http.daemon_threads = True
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.port = self.http.server_address[1]

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()

    def call(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", **headers})
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    def wait_for(self, kind):
        for _ in range(100):
            found = [e for e in self.platform.events.log if e["kind"] == kind]
            if found:
                return found
            time.sleep(0.02)
        self.fail(f"no {kind}")

    def test_the_page_and_its_setup_load(self):
        self.assertEqual(self.call("GET", "/")[0], 200)
        setup = json.loads(self.call("GET", "/api/setup")[1])
        self.assertEqual(len(setup["agents"]), 7)

    def test_a_message_an_approval_and_the_answer(self):
        self.assertEqual(self.call("POST", "/api/send", {"text": "@sisyphus restart web-portal"})[0], 202)
        ask = self.wait_for("approval")[0]
        self.assertEqual(json.loads(self.call("POST", "/api/decide", {"id": ask["id"], "yes": True})[1]), {"counted": True})
        self.assertIn("running again", self.wait_for("done")[0]["text"])

    def test_a_reconnecting_browser_starts_after_the_last_event_it_saw(self):
        self.platform.send("What's on today?")
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", "/api/events", headers={"Last-Event-ID": "3"})
        self.assertEqual(c.getresponse().readline(), b"id: 4\n")
        c.close()

    def test_another_website_cannot_drive_it(self):
        self.assertEqual(self.call("POST", "/api/send", {"text": "hi"}, Origin="https://example.com")[0], 403)
        self.assertEqual(self.call("GET", "/api/setup", Host="attacker.example")[0], 403)
        self.assertEqual(self.platform.events.log, [])

    def test_a_second_request_hidden_in_a_refused_one_is_not_run(self):
        for size, origin in ((None, "https://example.com"), (30_000, "")):       # refused for where it came from, and for its size
            inner = b'{"text": "hidden"}'
            hidden = b"POST /api/send HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n%s" % (self.port, len(inner), inner)
            outer = f"POST /api/send HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n" + (f"Origin: {origin}\r\n" if origin else "")
            outer += f"Content-Type: application/json\r\nContent-Length: {size or len(hidden)}\r\n\r\n"
            with socket.create_connection(("127.0.0.1", self.port), timeout=5) as s:
                s.sendall(outer.encode() + hidden)
                try:
                    while s.recv(4096):
                        pass
                except ConnectionError:
                    pass
            time.sleep(0.1)
            self.assertEqual(self.platform.events.log, [])

    def test_a_plain_form_post_is_turned_away(self):
        self.assertEqual(self.call("POST", "/api/send", {"text": "hi"}, **{"Content-Type": "text/plain"})[0], 400)

    def test_a_number_from_before_a_restart_starts_again_from_the_beginning(self):
        self.platform.send("What's on today?")
        for old in ("5000", "-3", "x"):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            c.request("GET", "/api/events", headers={"Last-Event-ID": old})
            self.assertEqual(c.getresponse().readline(), b"id: 1\n", old)
            c.close()

    def test_nonsense_is_turned_away(self):
        for path, body in (("/api/send", {}), ("/api/send", {"text": "  "}), ("/api/send", []), ("/api/decide", {"id": "x"}), ("/api/switch", {"name": "nope", "on": True}), ("/api/switch", {"name": "local", "on": "false"})):
            self.assertEqual(self.call("POST", path, body)[0], 400, (path, body))
        self.assertEqual(self.call("GET", "/../secrets")[0], 404)


if __name__ == "__main__":
    unittest.main()
