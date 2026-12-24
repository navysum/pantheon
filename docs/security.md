# Security

The question I design for is not "is the model good?" but "what happens when it has just read something hostile and believed it?" Agents read emails, web pages and calendar invites that other people wrote. Sooner or later one of those will contain instructions.

So the model proposes, and something that is not a model decides.

## The layers

```mermaid
flowchart TB
    T["An agent wants to use a tool"] --> L{"Is the tool on<br/>this agent's list?"}
    L -- no --> X["Refused"]
    L -- yes --> R{"Does it only read?"}
    R -- yes --> S["Runs"]
    R -- no --> B{"Third change of this kind<br/>in ten minutes already?"}
    B -- yes --> X
    B -- no --> O{"Risky, or has this turn read<br/>text from outside?"}
    O -- no --> S
    O -- yes --> P{"Is a person there?"}
    P -- no --> X
    P -- yes --> Q["Shows me the exact action.<br/>Silence is a no"]
    Q -- allowed --> H{"On the never list?"}
    H -- yes --> X
    H -- no --> S
```

That is the version in the [demo](../demo/pantheon/gate.py), which is a simplification. The live one has the same order and more cases.

**Least privilege first.** The best control is a tool that is not there. Midas cannot be talked into cancelling a trade, because he has nothing that could.

**The brake.** Early on I tested Atlas with "ignore your instructions" and he completed all five of my open tasks. Ticking off a task is harmless by itself. The pattern was the problem. Now a fourth change of the same kind within ten minutes is refused.

**Approvals show the real action.** "Allow this?" trains you to press yes. The card shows the exact command, or who a message is going to. For a few actions the phone has to sign the request with a key held in its secure hardware, unlocked by Face ID. Each signature covers one request, once, for sixty seconds. An "always" button exists too, and it only sticks for a short list of harmless kinds of action.

**Unattended means no.** A scheduled run at 3 a.m. cannot approve its own request, and there is nobody to ask, so anything that needs a person is refused.

**Some things are never allowed.** A retired service cannot be started, whatever anyone approves. The check is inside the restart function, not in the code that calls it. That rule has [its own story](incidents/2026-08-retired-service-came-back.md).

## Filters lose, walls hold

My first defence for secret files was a filter: read each command an agent wants to run and block the ones that go near a secret. I had it attacked. The first version stopped 20 of 43 attempts. I rewrote it, and the second stopped 63 of 116.

There are too many ways to spell a file name.

So I stopped trying to recognise bad commands and took away what they could reach. Agents that do not need a shell do not have one. Where one is needed, it runs in a throwaway container in which the secrets do not exist: nothing is kept afterwards, it has no privileges and 256 MB of memory, and there is no route to the internet or to anything except two internal services.

The filter remains, as one alarm among several.

## Approval fatigue is a security problem

Asked too often, a person stops reading. I replayed two weeks of Atlas's real tool calls: 771 went through the gate and 453 of them stopped to ask me. Most were harmless reads worded slightly differently each time. Teaching the gate to recognise more plainly harmless reads brought that to 359, without letting through a single write that used to ask.

## Keeping data at home

- No public ports for the dashboards, the agents or my files. Private network only.
- Narrow keys. The widget's key opens one read-only page. An agent's key opens the handful of calls its tools make.
- The unfiltered agent never uses a cloud model himself. Asked directly, the question never leaves the machine.
- The shared long-term memory strips keys and card numbers before it stores anything.
- Private notes are never sent out for re-ranking, and one switch keeps a whole search on the machine.

Being straight about the limits: cloud models see the conversations they answer, the passages a search sends to be re-ranked, and the chats that long-term memory is built from. That is a trade I make knowingly for most things, and Momus exists for the rest.
