# The team

An agent here is configuration: a character, a job, a short list of tools, and the models it may think with. The names come from Greek myth, mostly the ones who were punished. Atlas holding everything up seemed right for the one who does the most.

| Agent | Job | What it can touch |
|---|---|---|
| 🗺️ **Atlas** | The front door. Plans, tasks, calendar, notes, and work on the machine itself | The most tools, and the most questions back to me |
| 👑 **Midas** | Money | Reads spending and trading results. Cannot place, change or cancel anything |
| 🩺 **Asclepius** | Health, food, training, sleep and habits | Reads. Sends medical worries to an actual doctor |
| 🔥 **Prometheus** | University modules and security study | Reads deadlines and notes. Asks one question at a time |
| 🕸️ **Arachne** | Captions and ideas for a photo account | Drafts only. Nothing is posted without a yes from me |
| 🪨 **Sisyphus** | The machine, its services and its alerts | Reads status. Restarts need approval, and some are never allowed |
| 🎭 **Momus** | Blunt answers other assistants dodge | Nothing at all, and only the local model |

## Why several small agents

One agent with every tool is simpler to build and worse to live with. Its instructions grow until nothing in them is followed reliably, and any mistake can reach everything. A money agent that can only read money has a ceiling on the damage it can do, and its instructions fit on a page.

## The hand-off

When a question belongs wholly to one specialist, Atlas's entire reply is one line:

> Passing this to @midas.

The app recognises that line and starts Midas in the same conversation, with my own words. Not Atlas's summary of them, because a summary is where detail goes missing.

It has to be the whole reply. An agent that says "I could pass this to @midas, but…" has not handed anything over. That rule is a single full-match pattern, and it removed a class of accidental hand-offs.

Agents can also pull each other in. Two polite agents will thank each other until the budget runs out, so every conversation has one: four passes or 150,000 tokens, after which it pauses and asks me whether to carry on. (The demo simply stops.)

## Momus, the unfiltered one

I sometimes want a straight answer about health, risk or my own bad ideas, and get a lecture. Momus runs on an open-weights model whose built-in refusals have been removed. That sounds like the riskiest agent of the lot, so his design starts from the risk:

- **No tools.** He cannot read my data, change anything, or reach the internet. A model that never says no should never be able to act.
- **One model, on this machine.** If it is down, he says so, and never falls back to the cloud. Asked by name, the question stays here. Atlas can pass him a question too, but then Atlas's cloud model has read it first, so I go to him directly for anything private.
- **Told to admit ignorance.** Small models invent things. When I tested candidates, one gave me a bank balance it had made up. The one I chose declined all three of my trick questions. [How I picked it](models.md#choosing-a-model-for-momus).

## In the demo

[`agents.py`](../demo/pantheon/agents.py) is the whole team. A test checks that Momus still has no tools, so nobody can add one by accident.
