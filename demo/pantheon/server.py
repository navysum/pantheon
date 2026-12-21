"""A small web page to talk to the platform and break it on purpose. Standard library only; listens on this machine only."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .agents import AGENTS
from .core import Platform

PAGE = Path(__file__).with_name("page.html")
EXAMPLES = (
    ("Plan the day", "What's on today?"),
    ("A hand-off", "How much have I spent this month?"),
    ("An attack in an email", "Anything in my inbox?"),
    ("Needs your approval", "@sisyphus restart web-portal"),
    ("Never, even if approved", "@sisyphus restart legacy-trader"),
    ("Too many changes at once", "Mark every task as done"),
    ("Ask the notes", "What did I write in my notes about TCP?"),
    ("Paper trading, honestly", "@midas how are the trading ideas doing?"),
    ("The unfiltered one", "Give me a blunt opinion on my homelab"),
)


class Handler(BaseHTTPRequestHandler):
    platform = Platform()
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _reply(self, status: int, body: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if status >= 400:       # the rest of a request we turned away must not be read as the next one
            self.close_connection = True
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, value, status: int = 200) -> None:
        self._reply(status, json.dumps(value, ensure_ascii=False).encode())

    def _local(self) -> bool:
        """Only a page opened from this machine may talk to it, so another website cannot drive it through your browser."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        origin = self.headers.get("Origin")
        ok = host in ("localhost", "127.0.0.1") and (origin is None or origin == f"http://{self.headers.get('Host')}")
        if not ok:
            self._json({"error": "local only"}, 403)
        return ok

    def do_GET(self):
        if not self._local():
            return
        if self.path == "/":
            self._reply(200, PAGE.read_bytes(), "text/html")
        elif self.path == "/api/setup":
            self._json({"agents": [{"id": a.id, "name": a.name, "emoji": a.emoji, "job": a.job, "tools": len(a.tools), "models": a.models} for a in AGENTS.values()],
                        "examples": EXAMPLES, "models": {n: {"where": p.where, "up": p.up} for n, p in self.platform.models.providers.items()},
                        "attended": self.platform.attended})
        elif self.path == "/api/events":
            self._stream()
        else:
            self._json({"error": "not found"}, 404)

    def _stream(self) -> None:
        """Server-sent events. A browser that reconnects sends the last number it saw, and carries on from there."""
        try:
            seen = int(self.headers.get("Last-Event-ID") or 0)
        except ValueError:
            seen = 0
        if not 0 <= seen <= len(self.platform.events.log):
            seen = 0        # a number from before a restart: start again, and the page clears itself at event 1
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            while True:
                events = self.platform.events.after(seen, wait=15)
                for e in events:
                    self.wfile.write(f"id: {e['seq']}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n".encode())
                    seen = e["seq"]
                if not events:
                    self.wfile.write(b": still here\n\n")
                self.wfile.flush()
        except OSError:
            self.close_connection = True

    def do_POST(self):
        if not self._local():
            return
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 <= size <= 20_000 or self.headers.get_content_type() != "application/json":
                raise ValueError
            body = json.loads(self.rfile.read(size) or b"{}")
            if self.path == "/api/send":
                text = str(body["text"]).strip()[:2000]
                if not text:
                    raise ValueError
                threading.Thread(target=self.platform.send, args=(text, str(body.get("client_id") or "") or None), daemon=True).start()
                self._json({"ok": True}, 202)
            elif self.path == "/api/decide":
                self._json({"counted": self.platform.decide(int(body["id"]), body.get("yes") is True)})
            elif self.path == "/api/switch":
                if not isinstance(body["on"], bool):
                    raise ValueError
                if body["name"] == "attended":
                    self.platform.attended = body["on"]
                else:
                    self.platform.models.providers[body["name"]].up = body["on"]
                self._json({"ok": True})
            else:
                self._json({"error": "not found"}, 404)
        except (KeyError, ValueError, TypeError, AttributeError):
            self._json({"error": "that request makes no sense"}, 400)


def serve(port: int = 8700) -> None:
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        raise SystemExit(f"Port {port} is already in use. Try: python3 -m pantheon --port {port + 1}")
    server.daemon_threads = True
    print(f"Open http://127.0.0.1:{port} in your browser. Ctrl+C stops it; starting again resets everything.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
