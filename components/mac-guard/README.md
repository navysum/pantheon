# mac-guard

Keeps a small Mac server standing. One file, standard library only.

It watches three things: **memory** (big AI models take turns instead of piling up), **disk** (a warning while there is still time), and **Docker** (restarted when it stops answering, unless the disk is full or it keeps happening).

This is the program that runs on my machine, with my paths and my messaging replaced by settings. [Why it exists](../../docs/incidents/2026-12-21-two-models-one-mac.md).

```bash
python3 mac_guard.py --status            # one look, changes nothing (macOS)
python3 -m unittest test_mac_guard       # 20 tests, on any system; they touch nothing real
```

The settings are at the top of [`mac_guard.py`](mac_guard.py). The limits are chosen for 16 GB of memory.

Some choices worth a look:

- It asks the container engine directly over its socket, with a time limit. The `docker` command can wait for ever when the engine is stuck.
- It never cuts off a voice that is speaking.
- It does not restart Docker while the disk is nearly full, gives up after three tries in six hours and says so once, then tries again when those tries are behind it.
- It acts on heavy swap as well as on macOS's own warning, because the warning never came before two real crashes.
- Memory checks carry on in the background while Docker is restarting.
