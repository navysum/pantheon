#!/usr/bin/env python3
"""Keeps a small Mac server standing: memory, disk and Docker. Standard library only.

This is the guard that runs on my own machine, with its paths and its messaging swapped for settings. It was written after two AI models
loaded within two minutes of each other on a 16 GB Mac: swap filled the disk, macOS killed background processes, and Docker stuck on a
"disk is full" window that offered only Quit. See docs/incidents/2026-12-21-two-models-one-mac.md.

  memory  every 5 s: when the Mac is strained twice running, it unloads the big Ollama models and the voice model (unless it is speaking).
          It also stops more than ROOM bytes of big models sitting in memory together. "Strained" is not only macOS's own "critical": two
          earlier restarts (watchdog timeouts, 9 and 10 swap files, LOW swap space) came without it, so heavy swap, or swap in use with the
          disk nearly full, counts too.
  disk    every minute: says so below 15 GB, and again below 8 GB; quiet again once there is room.
  Docker  every minute: when the engine fails three checks in a row, it restarts Docker Desktop and says how that went. Not while the disk
          is nearly full (it would only stick again), and at most three times in six hours.

  python3 mac_guard.py --status     one look, changes nothing
  python3 mac_guard.py              run until stopped

Settings, all optional:
  GUARD_OLLAMA    where Ollama listens              (http://127.0.0.1:11434)
  GUARD_VOICE     a speech service to watch as well (none). GET / answers idle, loading, busy or ready; POST /unload puts it away
  GUARD_NOTIFY    a command that is given the message as its last argument (none: it only logs)
  GUARD_KEEP_OFF  while this file exists, Docker is left alone (~/.docker-keep-off)
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

HOME = Path.home()
GB = 1_000_000_000
OLLAMA = os.environ.get("GUARD_OLLAMA", "http://127.0.0.1:11434").rstrip("/")
VOICE = os.environ.get("GUARD_VOICE", "").rstrip("/")
NOTIFY = shlex.split(os.environ.get("GUARD_NOTIFY", ""))
SOCKET = HOME / ".docker/run/docker.sock"
KEEP_OFF = Path(os.environ.get("GUARD_KEEP_OFF") or HOME / ".docker-keep-off")
BIG = 2 * GB                    # a model this size counts; the small search model never matters
ROOM = 9 * GB                   # big models plus the voice may take this much of the 16 GB together; Ollama held 11 GB before one of the restarts
VOICE_SIZE = int(4.5 * GB)      # its measured peak
DISK_LOW, DISK_CRITICAL = 15 * GB, 8 * GB
CRITICAL_PRESSURE = 4           # kern.memorystatus_vm_pressure_level: 1 normal, 2 warning, 4 critical
SWAP_HEAVY = 10 * GB            # with a pressure warning as well
SWAP_NO_ROOM, DISK_NO_ROOM = 4 * GB, 6 * GB     # this much swap in use and this little disk left for it to grow into
DOCKER_FAILS, DOCKER_TRIES, DOCKER_WINDOW = 3, 3, 6 * 3600
TELL_AGAIN = 1800               # the same memory message at most every half hour


def log(text: str) -> None:
    print(time.strftime("%F %T"), text, flush=True)


class Mac:
    """Everything that touches the real machine, so the tests can stand in for it."""

    def now(self) -> float:
        return time.time()

    def pressure(self) -> int:
        out = subprocess.run(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True, timeout=5).stdout
        return int(out.strip() or 1)

    def swap_used(self) -> int:
        out = subprocess.run(["/usr/sbin/sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, timeout=5).stdout
        found = re.search(r"used = ([\d.]+)M", out)
        return int(float(found.group(1)) * 1048576) if found else 0

    def disk_free(self) -> int:
        return shutil.disk_usage("/System/Volumes/Data").free

    def _http(self, url: str, body: dict | None = None, timeout: float = 4) -> bytes:
        req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()

    def models(self) -> list[dict]:
        """Ollama's big models in memory: [{"name", "size", "expires"}]; none when Ollama is off."""
        try:
            found = json.loads(self._http(OLLAMA + "/api/ps")).get("models") or []
            return [{"name": m["name"], "size": m.get("size", 0), "expires": m.get("expires_at", "")} for m in found if m.get("size", 0) > BIG]
        except (OSError, ValueError, KeyError):
            return []

    def unload_model(self, name: str) -> None:
        try:
            self._http(OLLAMA + "/api/generate", {"model": name, "keep_alive": 0}, 10)
        except (OSError, ValueError) as e:
            log(f"unloading {name}: {e}")     # a model that is mid-answer unloads when it has finished

    def voice(self) -> str:
        """idle, loading, busy or ready; "off" when there is no such service."""
        if not VOICE:
            return "off"
        try:
            return self._http(VOICE + "/").decode()
        except (OSError, ValueError):
            return "off"

    def unload_voice(self) -> None:
        try:
            self._http(VOICE + "/unload", {})
        except (OSError, ValueError) as e:
            log(f"unloading the voice: {e}")

    def docker_ok(self) -> bool:
        """Asks the engine itself. The `docker` command can hang for ever when Docker is stuck; this gives up after 8 seconds."""
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(8)
                s.connect(str(SOCKET))
                s.sendall(b"GET /_ping HTTP/1.1\r\nHost: docker\r\nConnection: close\r\n\r\n")
                head = s.recv(200)
            return b" 200 " in head.split(b"\r\n", 1)[0]
        except OSError:
            return False

    def docker_wanted(self) -> bool:
        return not KEEP_OFF.exists()

    def restart_docker(self) -> bool:
        """Force-quits Docker Desktop and opens it again. True once the engine answers."""
        for sig, wait in (("-TERM", 10), ("-KILL", 4)):
            subprocess.run(["/usr/bin/pkill", sig, "-f", "/Applications/Docker.app/Contents/MacOS/"], timeout=10)
            time.sleep(wait)
        subprocess.run(["/usr/bin/open", "-ga", "Docker"], timeout=30)
        for _ in range(36):
            time.sleep(5)
            if self.docker_ok():
                return True
        return False

    def tell(self, text: str) -> None:
        log("message: " + text)
        if not NOTIFY:
            return
        try:
            r = subprocess.run([*NOTIFY, text], capture_output=True, text=True, timeout=60)
            if r.returncode:
                log("the message did not go out: " + (r.stderr or "").strip()[-200:])
        except (OSError, subprocess.SubprocessError) as e:
            log(f"the message did not go out: {e}")


class Guard:
    def __init__(self, mac: Mac):
        self.mac = mac
        self.critical = 0
        self.told_memory = 0.0
        self.disk = "ok"
        self.docker_fails = 0
        self.restarts: list[float] = []
        self.gave_up = False

    # ---- memory
    def strained(self, models: list, voice: str) -> bool:
        """`models` and `voice` are this look's one reading of what is loaded, so a look asks Ollama and the voice once each."""
        pressure, swap = self.mac.pressure(), self.mac.swap_used()
        return (pressure >= CRITICAL_PRESSURE or (pressure >= 2 and swap >= SWAP_HEAVY)
                or (swap >= SWAP_NO_ROOM and self.mac.disk_free() < DISK_NO_ROOM and bool(models or voice == "ready")))

    def memory(self) -> None:
        models, voice = self.mac.models(), self.mac.voice()
        self.critical = self.critical + 1 if self.strained(models, voice) else 0
        if self.critical >= 2:
            gone = [m["name"] for m in models]
            for name in gone:
                self.mac.unload_model(name)
            if voice == "ready":
                self.mac.unload_voice()
                gone.append("the voice")
            self.critical = 0
            log("memory critical; unloaded " + (", ".join(gone) or "nothing (no AI model was loaded)"))
            if self.mac.now() - self.told_memory > TELL_AGAIN:
                self.told_memory = self.mac.now()
                self.mac.tell("⚠️ The Mac was running out of memory. " + (f"I unloaded {', '.join(gone)}; they load again when needed." if gone
                              else "No AI model was loaded, so something else is using it. Close what you don't need."))
            return
        used = sum(m["size"] for m in models) + (VOICE_SIZE if voice in ("ready", "busy", "loading") else 0)
        if used <= ROOM:
            return
        if voice == "ready":        # loaded but silent: the cheapest thing to put away
            log(f"{used / GB:.1f} GB of models together; unloading the voice")
            self.mac.unload_voice()
        elif len(models) > 1 or (models and voice in ("busy", "loading")):
            oldest = min(models, key=lambda m: m["expires"])     # the one used longest ago runs out first
            log(f"{used / GB:.1f} GB of models together; unloading {oldest['name']}")
            self.mac.unload_model(oldest["name"])

    # ---- disk
    def check_disk(self) -> None:
        free = self.mac.disk_free()
        level = "critical" if free < DISK_CRITICAL else "low" if free < DISK_LOW else "ok"
        if level == "ok" and self.disk != "ok" and free < DISK_LOW + 2 * GB:
            return      # hovering at the line: wait for real room before calling it over
        if level == self.disk:
            return
        worse = (level, self.disk) in (("low", "ok"), ("critical", "ok"), ("critical", "low"))
        self.disk = level
        if worse:
            self.mac.tell(f"💾 Only {free / GB:.0f} GB free on the Mac." + (" Docker and the agents may stop soon: clear some space now." if level == "critical"
                          else " Below 8 GB things start to break, so clear some space when you can."))
        else:
            log(f"disk now {level}, {free / GB:.0f} GB free")

    # ---- Docker
    def check_docker(self) -> None:
        if not self.mac.docker_wanted():
            self.docker_fails = 0
            return
        if self.mac.docker_ok():
            if self.gave_up:
                self.mac.tell("✅ Docker is working again.")
            self.docker_fails, self.gave_up = 0, False
            return
        self.docker_fails += 1
        log(f"Docker did not answer ({self.docker_fails})")
        if self.docker_fails < DOCKER_FAILS:
            return
        now, free = self.mac.now(), self.mac.disk_free()
        self.restarts = [t for t in self.restarts if now - t < DOCKER_WINDOW]
        if self.gave_up and (free < DISK_LOW or len(self.restarts) >= DOCKER_TRIES):
            return      # already said so; it gets another go once there is real room on the disk and the old tries are behind it
        self.gave_up = False
        if free < DISK_CRITICAL:
            why, will_return = "the disk is nearly full, so restarting it would only fail again. Clear some space", True
        elif len(self.restarts) >= DOCKER_TRIES:
            why, will_return = f"I have restarted it {DOCKER_TRIES} times in six hours, so it needs a proper look. I'll try again later", False
        else:
            self.restarts.append(now)
            log("restarting Docker")
            if self.mac.restart_docker():
                self.docker_fails = 0
                self.mac.tell("🔧 Docker had stopped answering, so I restarted it. It is working again.")
            else:
                self.docker_fails = DOCKER_FAILS - 1        # try again at the next look, within the limit
                log("Docker still does not answer after a restart")
            return
        self.gave_up = True
        text = f"🛑 Docker is down and I am leaving it: {why}."
        self.mac.tell(text + " Everything in a container is off until then. I'll restart it myself once that changes." if will_return else text)


def main() -> int:
    mac = Mac()
    if "--status" in sys.argv:
        print(json.dumps({"pressure": mac.pressure(), "swap_gb": round(mac.swap_used() / GB, 1), "disk_free_gb": round(mac.disk_free() / GB, 1), "big_models": mac.models(), "voice": mac.voice(),
                          "docker_ok": mac.docker_ok(), "docker_wanted": mac.docker_wanted()}, indent=1))
        return 0
    guard, beat = Guard(mac), 0
    docker = threading.Thread()
    log(f"started (pid {os.getpid()})")

    def look(*steps) -> None:
        for step in steps:
            try:
                step()
            except Exception as e:  # noqa: BLE001 - one failed look must never stop the guard
                log(f"{step.__name__} failed: {type(e).__name__}: {e}")

    while True:
        look(guard.memory, *([guard.check_disk] if beat % 12 == 0 else []))
        if beat % 12 == 0 and not docker.is_alive():       # on its own: a restart takes minutes and memory must be watched meanwhile
            docker = threading.Thread(target=look, args=(guard.check_docker,), daemon=True)
            docker.start()
        beat += 1
        time.sleep(5)


if __name__ == "__main__":
    sys.exit(main())
