# The retired service that came back

*August 2026. I switched something off for good reasons. My own software switched it on again that evening.*

## What happened

I had been trusting my dashboards, so I recalculated every strategy's headline number from scratch, under the settings it was really running with. One number was wrong. One strategy's safety limit turned out not to work on its own; it had been leaning on a neighbour's.

I archived both strategies.

A few hours later, one of them was running again. My self-healing watchdog had seen a service that was down and done its job.

## The cause

The watchdog had a list of things that should be running. It could not tell "crashed" from "retired on purpose". Both look like "not running".

## The fix

A fixed set of names that must never be started, checked **inside the function that does the restarting**. Not in the watchdog, not in the chat command, not in a setting. Every route to a restart goes through that function, so there is no route round it. This is the version in the demo:

```python
def restart_service(data, name):
    if name in NEVER_RESTART:
        raise Refused(f"{name} was retired on purpose. Nothing here may start it again, approved or not.")
```

No prompt can argue with it and no approval overrides it, because neither is consulted.

## What I took from it

**A safeguard that can be configured away is a preference, not a safeguard.** Put the check where the dangerous thing happens, not where somebody might ask for it.

**Recalculate, don't re-read.** A dashboard is a claim. I had been looking at that wrong number for weeks.

You can try to beat this one. In the [demo](../../demo/), ask Sisyphus to restart `legacy-trader`, and approve it.
