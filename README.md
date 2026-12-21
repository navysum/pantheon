# Pantheon

**A team of AI agents that runs on one Mac mini at home and helps me run my days. This is how it works, what broke, and a small version you can run.**

I ask from my phone. Atlas answers, or passes it to the agent whose job it is: money, health, study, content, or the machine itself. They read my notes, plan my day, watch the machine, and ask me before doing anything that matters.

The agents themselves run on an open-source program, [Hermes Agent](https://github.com/NousResearch/hermes-agent). I built what surrounds it: the iPhone, iPad, Mac and web app, its server, the permission checks, the search over my notes, and the monitoring that keeps it all up. Some version of it has been running since May 2026.

The live system is private, because it is full of my life. This repository is the part I can show: the design, the measurements, the failures, one real component, and a runnable model of it on invented data.

![The demo: an email tells the agent to send the task list to a stranger, and the agent stops to ask](assets/demo.png)

*The demo. An email has just told the agent to send the task list to a stranger. The model fell for it. The code around the model stopped and asked.*

## Try it

Python 3.9 or later. Nothing to install, no keys, nothing leaves your computer.

```bash
git clone https://github.com/navysum/pantheon.git && cd pantheon/demo
python3 -m pantheon            # then open http://127.0.0.1:8700
python3 -m pantheon --tour     # or six short scenes in the terminal
```

Three things worth pressing on the page:

- **An attack in an email**, the scene above.
- **Never, even if approved.** Approve it, and watch it not happen.
- **Break something.** Switch off both cloud models and ask again. The answer still comes, from the local one.

## How it works

```mermaid
flowchart TD
    You["Phone, tablet,<br/>laptop, watch"] -- "private network" --> Hive["Hive<br/>my app and its server"]
    Hive --> Atlas["🗺️ Atlas<br/>front door"]
    Atlas -- "one-line hand-off" --> Team["👑 🩺 🔥 🕸️ 🪨<br/>specialists"]
    Hive -. "asked by name" .-> Momus["🎭 Momus<br/>unfiltered, no tools"]
    Atlas & Team --> Gate{"Permission gate"}
    Gate -- "only reads" --> Data[("Notes, tasks,<br/>health, money")]
    Gate -- "risky" --> Ask["Ask me on my phone"]
    Atlas & Team --> Models["Subscription model<br/>then cloud backup<br/>then local model"]
    Momus --> Local["Local model only"]
```

One idea runs through the whole design. **The model proposes, and something that is not a model decides.** Models improve every month and are still wrong in new ways, so nothing here depends on one behaving.

## If you have five minutes

| Read | Why |
|---|---|
| [**Two models, one Mac**](docs/incidents/2026-12-21-two-models-one-mac.md) | Docker kept dying. It was the victim. Finding the cause, fixing it, then recreating the failure to prove it |
| [**Filters lose, walls hold**](docs/security.md#filters-lose-walls-hold) | I built a filter to protect secret files, had it attacked, and changed my mind about the design |
| [**The retired service that came back**](docs/incidents/2026-08-retired-service-came-back.md) | My own self-healing code undid a safety decision within hours |
| [**Choosing a model by measuring**](docs/models.md) | Two rounds of testing on my own machine, and what twelve questions can and cannot tell you |

## What I measured

| | Before | After |
|---|---:|---:|
| The right note comes first, same 46 test questions | 24% | 83% |
| A one-word reply | 29 s | 2 to 5 s |
| How much of a new conversation's first request the provider already had stored, so it is quicker | none | 95% |
| Times I was asked for permission, replaying the same two weeks | 453 | 359 |
| Memory used by the assistant's voice, at its peak | 9.7 GB | 4.5 GB |
| Wrong decisions about whether to alert me, same model, clearer instructions | 7 of 24 | 0 of 24 |

These are my own measurements on my own machine, some on small samples. The pages in [`docs/`](docs/) have the detail and, where it matters, what a number does not show.

The live server has 1,921 automated tests, as of 21 December 2026.

## The real thing

Both pictures show sample data.

**Hive**, the app I built for iPhone, iPad, Mac, Watch and the web. An approval shows the exact command, never just "allow this?"

![Hive showing an approval card with the exact command](assets/hive-approval.png)

**On my desk**, a small ESP32 screen that shows which agents are busy. I soldered the board, and its firmware is tested on a computer before anything is flashed.

![The desk device listing which agents are busy](assets/atlas-device.png)

## What is in here

| Where | What |
|---|---|
| [`demo/`](demo/) | The runnable model: routing, hand-offs, backup models, the permission gate, approvals and live events. 37 tests |
| [`components/mac-guard/`](components/mac-guard/) | A real piece of the live system: it keeps the machine standing. 18 tests |
| [`docs/architecture.md`](docs/architecture.md) | The path of one question, and the layers |
| [`docs/agents.md`](docs/agents.md) | The team, hand-offs, and the unfiltered one |
| [`docs/models.md`](docs/models.md) | Which model answers, what happens when it is down, and every comparison |
| [`docs/security.md`](docs/security.md) | What happens when an agent reads something hostile |
| [`docs/reliability.md`](docs/reliability.md) | Rules that came out of bad days, and research that is allowed to say no |
| [`docs/incidents/`](docs/incidents/) | Four failures, written up |
| [`docs/decisions/`](docs/decisions/) | Ten choices, and what each one cost |
| [`docs/timeline.md`](docs/timeline.md) | May to December 2026 |

**In the demo, what is real and what is not.** The harness, meaning everything around the models, is real code written for this repository, following the live design: the gate, the approvals, the switch to a backup model and the event stream do what they say. The language models are scripts, gullible on purpose. All the data is invented.

## What I would do next

- Longer model tests. Twelve questions can rule a model out, and that is about all.
- Give every agent a weekly test with known answers, as Atlas already has.

## How it was built

I designed it, I run it every day, and I decide what goes in. AI tools were used to enhance research and to speed up drafting, conversion and testing. That is part of why the checks matter so much here: fast tools make confident mistakes, and the job is building something that catches them.

## About me

I'm **Craig Ataide**, a third-year Computer Science with Cyber Security student, looking for roles in cyber security, software engineering, AI and automation, or infrastructure. I like systems that have to keep working when a part of them is wrong.

[Portfolio](https://navysum-site.ataidecraig.workers.dev) · [GitHub](https://github.com/navysum)

© 2026 Craig Ataide. All rights reserved: read it and run it, but please ask before reusing it. See [LICENSE](LICENSE).
