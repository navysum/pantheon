# One failure, eight messages

*13 October 2026. A backup stopped itself for no good reason, and my monitoring made it eight times worse.*

## The failure

A nightly job pushes a filtered backup to a private repository. Before it does, it writes a list of exactly which files it is about to send, and checks the staged files against the list. The list includes itself.

At 02:37 the check failed. "The list is missing."

Git only stages a file whose contents have changed. That night, by coincidence, the same set of files had changed as the night before. So the list came out identical, git did not stage it, and the check could not find it. It had worked every other night because the lists had happened to differ.

The fix was to count the list as present when it has not changed, and to **keep comparing every other file exactly as strictly**. The tempting fix, loosening the check until it stopped complaining, would have removed the reason for having it.

## The noise

That one failure reached me eight times, in four channels:

- the job's own alert
- an agent summarising the situation
- a daily maintenance report
- five repeats from a health check that ran every two hours

Every layer was right by itself. Together they were teaching me not to read them.

I went through three days of error messages. 55 of them came from about a dozen causes.

| Pattern | Fix |
|---|---|
| The same problem announced again and again | An unchanged list of problems is posted once every 12 hours |
| A one-minute network blip reported as a failure | A job counts as failed only after 25 minutes; most heal on their next run |
| Two monitors reporting the same thing | One owner for each class of problem |

A dead gateway is never held back. Neither is any other problem that will not heal by itself.

## What I took from it

**When a safety check fires wrongly, fix its logic without weakening what it protects,** and add a test for the case that fooled it.

**An assistant that cries wolf gets muted, and a muted one is worse than none.**
