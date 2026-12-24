# How it fits together

One Mac mini at home runs the agents, the app server, the data and a local model. My phone, tablet, laptop and watch are the ways in. Cloud models do most of the thinking, so they see the conversations they answer. The data itself lives on the machine.

## The path of one question

```mermaid
sequenceDiagram
    participant P as Phone
    participant H as Hive (my app server)
    participant A as Atlas
    participant M as Midas
    P->>H: "How much have I spent this month?" + an id made on the phone
    H->>H: save it, give the event a number
    H->>A: my words, plus fixed instructions
    A-->>H: "Passing this to @midas."
    H->>M: my own words again, not a summary
    M->>H: look up spending (read-only tool)
    H-->>M: totals worked out in code
    M-->>H: the answer, streamed
    H-->>P: numbered events, or a push if the app is closed
```

Three details in there took the longest to get right.

**The phone makes the message id.** Trains and lifts lose connections, so the app sends again when it is unsure. The server has seen the id before and does nothing the second time. I would rather have "at least once, and harmless twice" than hope for "exactly once".

**Every event has a number.** A phone that drops off says the last number it saw and gets precisely what it missed. The server sends whole snapshots of the text so far, never fragments, so a reconnect cannot repeat or lose words.

**The instructions never change.** I used to put the current time in them. That one changing line sat in front of the whole conversation, so every new message made the model read all of it again from the start, with nothing reused from the last time. With the time moved into the message, about 95% of a follow-up comes from the provider's cache. A second, small change to how conversations are labelled did the same for brand-new ones: 15,872 of 16,663 tokens from cache on the first reply, where it had been none.

## The layers

| Layer | What it is | Whose work |
|---|---|---|
| Ways in | Hive: a SwiftUI app for iPhone, iPad, Mac and Watch, with widgets, plus a web version | Mine |
| App server | Python, `aiohttp`, SQLite. Chats, approvals, tasks, alerts, push | Mine |
| Agents | [Hermes Agent](https://github.com/NousResearch/hermes-agent), one gateway serving every profile | Open source, by Nous Research. The profiles, tools, gates and skills are mine |
| Models | A subscription model, then an open-weights cloud model, then a local one | See [models](models.md) |
| Data | An Obsidian vault as the source of truth, with a portal API in front of it, and Postgres | The portal, search and pipelines are mine |
| Upkeep | Around 75 background jobs under `launchd`: backups, health checks, indexing, briefs | Mine |

## One gateway, many agents

Each agent used to have its own always-on process. In December I folded them into a single gateway that serves every profile, each at its own address with its own key. A new agent is now a folder of configuration that the running gateway picks up.

The migration taught me something about supervisors. I stopped the old processes and within seconds they were all back, because each was kept alive by a job set to restart it. The order that works is to take the supervisor down first, then the thing it watches.

## Where it runs

My dashboards, agents and files are not reachable from the public internet. A private network (Tailscale) publishes a few of them to my own devices. If a phone is not on that network, there is no login page to attack.

The machine has 16 GB of memory, which is the constraint that shapes most of the design: see [the day two models tried to share it](incidents/2026-12-21-two-models-one-mac.md).

## In the demo

[`core.py`](../demo/pantheon/core.py) has the numbered event log, the send-twice protection, the hand-off and the hop limit in about 140 lines.
