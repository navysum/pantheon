# The phone that went quiet

*19 December 2026. Notifications reached my tablet and not my phone. The server was throwing the phone away.*

## What happened

My app sends its own notifications through Apple. The phone had stopped getting them. The tablet, on the same build, was fine.

The server's log had the answer in it for days: Apple was replying `410 Unregistered` for the phone. The documented meaning is "this device is gone, forget it", so that is what my server did. Each time the phone registered, the server tried it, got a 410, and deleted it.

## The cause

Apple runs two separate push services, one for development builds and one for released ones, and a token works on only one of them. My app was guessing which, and guessing wrong. I had handled that case for the error Apple usually gives (`400 BadDeviceToken`). I had not expected the same mistake to come back as a 410.

So a correct reading of one error code was deleting a perfectly good phone.

There was a second problem underneath. The phone's token had itself gone stale, and reinstalling the app gave me the same stale one back. Restarting the phone produced a fresh token.

## The fix

When either error comes back, the server tries the other service once. If that works, it remembers which service this device uses and stops trusting the app's guess. Only a token that both services refuse is forgotten.

## What I took from it

**Before you act on "it is gone", check you asked in the right place.** Deleting is the one response you cannot retry.

**One device working is a clue, not a comfort.** Same build, same server, different result: whatever differed between them was the bug.
