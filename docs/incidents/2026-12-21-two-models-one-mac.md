# Two models, one Mac

*21 December 2026. Every agent that works in a container lost it for five hours, and the one alarm that fired was one I had stopped believing.*

## What I saw

Docker had stopped answering, for the second time in two days. Its window said the disk was full and offered one button: Quit. My agents' containers, my home automation and my workflow tool were all down behind it.

The obvious reading was "Docker is unreliable". It was wrong.

## What had happened

| Time | Event |
|---|---|
| 16:58 | The assistant's voice starts loading. It reaches 9.5 GB |
| 17:00 | A background job asks for a 12B language model. That takes another 9.3 GB |
| 17:02 | macOS runs low on swap, twice, and kills around 300 background processes each time |
| 17:05 | My health check records 0 GB of free disk |
| 17:07 | Docker's virtual machine shuts down with write errors |
| 17:09 | Docker logs `no space left on device` and shows its window |
| 17:15 | The next health check asks Docker a question and hangs |
| 22:08 | I restart Docker by hand |

That is nearly 19 GB of models on a 16 GB machine. macOS did the reasonable thing and used the disk as overflow, but the disk was already nearly full, so the overflow filled it. Docker was the first thing that needed to write and could not.

![Memory needed by the two models before and after](../../assets/memory.svg)

Then I looked further back. Two restarts earlier in the month had left crash reports, and both told the same story: 9 and 10 swap files, `LOW swap space`, and a watchdog giving up after about ninety seconds of silence. Other restarts that month left no report, so I cannot say what caused those.

## What I changed

**The voice.** It needed about 3 GB and was holding nearly 10, because the machine learning library keeps every scrap of working memory it has ever used. Three changes: half precision, hand the working memory back after each message, and keep the prepared voice sample on disk rather than rebuild it on every start, which was the largest spike of all. Measured side by side, peak use went from 9.7 GB to 4.5.

An old note of mine said half precision crashed. I nearly took its word for it. Sixteen varied messages in both voices said otherwise.

**Taking turns.** The voice now asks for big models to be put away before it loads. [A small guard](../../components/mac-guard/) covers the other direction, and stops more than 9 GB of models sitting in memory together.

**Noticing.** The guard checks the container engine itself, with a time limit, and restarts it after three failures. It holds back when the disk is nearly full, since a restart would only fail again. It warns me about disk space while there is still time to act.

**Not trusting one signal.** I had planned to act when macOS reported critical memory pressure. The two crash reports showed it had never done so before those restarts. The guard watches swap as well.

## How I know it works

I recreated both failures on purpose.

- Loaded the voice and a 7.7 GB model at the same moment, three times. All six answers came back and pressure never reached critical.
- Froze Docker and walked away. The guard had it running again in about three and a half minutes, and sent me a message.

## What I took from it

- **The thing that broke was not the thing that was wrong.** Swapping Docker for something else would have changed which program fell over first.
- **My health check hung on the very failure it existed to report.** It asked Docker a question and waited for ever. A check without a time limit is part of the outage.
- **It had also been crying wolf for two days,** looking for a process I had replaced on the 19th. So when it did report a full disk, that looked like more of the same. Alerts rot unless something tests them.
