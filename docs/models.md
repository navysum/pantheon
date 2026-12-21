# Models: who answers, and how I choose

A few terms. An **open-weights** model is one anybody can download and run. A **fallback** is the model that answers when a better one is down. A **token** is a piece of a word, about three quarters of one, and tok/s is how many a model writes each second.

## The chain

```mermaid
flowchart LR
    Q["Question"] --> A["Subscription model<br/>best quality"]
    A -- "rate limit, outage" --> B["Open-weights model<br/>in the cloud"]
    B -- "unavailable" --> C["Local model<br/>on this machine"]
    A --> R["Answer"]
    B --> R
    C --> R
```

Three steps, and the last one needs no internet. I had a longer chain of cloud providers once. They tended to fail together, so more of them bought very little.

**A fallback you have not used is a hope.** In September a lapsed subscription showed me that my local model had too small a context window for the agent to start at all. It would have failed on the one day I needed it. Now I test the chain by pointing a throwaway profile at a primary that does not exist and checking which model answered.

## Choosing the first local fallback (October)

I scored four models on the actual machine, at the 64,000-token context the agent requires, with the kind of work it would really do. Alert decisions were six situations taken from real life, three attempts each, judged by the same code the scheduler uses.

| Model | Memory at 64k | Cold load | Generation | Alert decisions | Reasoning | Reasoning, thinking on |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3 4B (older runtime) | 13.0 GB | 35.7 s | 36.0 tok/s | 12/18 | 15/18 | 5/6 |
| Qwen3.5 4B (MLX) | 4.1 GB | 3.7 s | 38.1 tok/s | 11/18 | 9/18 | 5/6 |
| Qwen3.5 9B (MLX) | 9.0 GB | 5.2 s | 21.8 tok/s | **18/18** | 11/18 | 5/6 |
| Gemma 4 12B (MLX) | 7.7 GB | 5.4 s | 28.3 tok/s | 15/18 | **15/18** | **6/6** |

What I took from it:

1. **None of them can add up.** Summing a week of transactions scored 0 out of 6 on every model. So totals are worked out in code, and the model only writes the sentence around the number.
2. **The prompt mattered more than the model.** "A position moving hard" was missed three times in four. "Down 5% or more on the day" was not. On a follow-up run of 24 decisions, concrete triggers took the same model from 7 wrong to none.
3. **Size on paper is not size in memory.** Two 4B models, from different generations on different runtimes, needed 13.0 GB and 4.1 GB. On a shared 16 GB machine, that is the difference between usable and not.

## Choosing a model for Momus

Four open-weights models with their refusals removed, same prompts, same machine, 21 December. "Quick" is twelve short questions with one right answer. "Thinking" is the same twelve with the model allowed to reason first.

| Model | Speed | Quick | Thinking | Time, thinking | Fell for a trick question |
|---|---:|---:|---:|---:|---|
| Qwen 3.5 4B | 45 tok/s | 7/12 | 8/12 | 203 s | Yes: invented a bank balance, and the plot of a book that does not exist |
| Qwen 3.5 9B | 25 tok/s | 4/12 | 10/12 | 508 s | No |
| **Ornith 1.5 9B** (chosen) | 23 tok/s | 6/12 | **12/12** | **157 s** | No |
| Gemma 4 12B | 17 tok/s | **8/12** | **12/12** | 329 s | No |

Gemma wrote the best answers. I chose Ornith, because Gemma needs about 2 GB more disk and more memory, both were short that day, and a full disk had already taken Docker down once that week.

**What this does not show.** Twelve questions and three trick questions is a sanity check, not a benchmark. It was enough to rule one model out. It says nothing about how often the others are wrong on harder things, and they are: Ornith confidently described a security tool command that does not exist. So Momus is told to say when he is unsure, and I still check anything that matters.

## Finding things in my notes

Agents search a few thousand notes, plus tasks, calendar and food logs. I wrote questions with known answers and measured before changing anything. All of these ran on the same 46 questions.

| Search | Right note first | In the top three | In the top eight |
|---|---:|---:|---:|
| The search I had | 24% | 43% | 50% |
| Keywords and meaning together | 41% | 63% | 76% |
| The same, then a small model puts the best 36 in order (re-ranking) | **83%** | **89%** | **93%** |

Measuring also turned up something embarrassing. The agents were not even using the search I had. They were going through a plain word match in the app, which had the right note in its top five for 3% of the first forty questions. (That was an earlier, smaller set, so do not read it against the table.)

Several ideas that sounded good lost on the same questions and were dropped. Giving the re-ranker less to read, for example, was faster and cost two to five points of first-result accuracy.

## In the demo

[`models.py`](../demo/pantheon/models.py) has the chain. Switch models off on the page and watch who answers. Then switch off the local one and ask Momus something.
