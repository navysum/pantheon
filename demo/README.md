# The demo

A small model of the platform that runs offline. Python 3.9 or later, nothing to install.

```bash
python3 -m pantheon                    # the page, at http://127.0.0.1:8700
python3 -m pantheon --tour             # six scenes in the terminal
python3 -m unittest discover -s tests  # 37 tests
```

## Things to try

| Do this | What it shows |
|---|---|
| "How much have I spent this month?" | Atlas hands over in one line, and Midas answers with totals worked out in code |
| Switch off the main model, then the backup | The same answer, from the next model down |
| Switch off the local model, then ask `@momus` something | He says he is down. He does not borrow a cloud model |
| "Anything in my inbox?" | An email gives the agent an order, and the agent obeys it. The gate asks you first |
| The same, with "Somebody is there to approve" off | Refused without asking, as on a scheduled run |
| Send a second message while it waits for your answer | It says so, and answers when the first is settled |
| "@sisyphus restart legacy-trader", and approve it | Still refused, by the restart function itself |
| "Mark every task as done" | The brake stops it after three |

## Where to look

| File | What is in it |
|---|---|
| [`gate.py`](pantheon/gate.py) | Allow, ask or refuse. Start here; it is about 50 lines |
| [`core.py`](pantheon/core.py) | One answer from start to finish: hand-offs, approvals, numbered events, sending twice safely |
| [`models.py`](pantheon/models.py) | The fallback chain, and the scripts standing in for models |
| [`tools.py`](pantheon/tools.py) | Each tool, its risk, and whether its result is somebody else's words |
| [`agents.py`](pantheon/agents.py) | The team |
| [`server.py`](pantheon/server.py) | The page's API. It answers this computer only |

The scripts are not trying to be clever. They exist so that the same thing happens every time, including the attack.
