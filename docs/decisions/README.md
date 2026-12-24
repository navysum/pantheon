# Decisions

Short records of choices that shaped the system: what I chose, what I gave up, and when I would think again.

### 1. An agent is configuration, not code

A character, a job, a list of tools and a list of models. One gateway serves them all.
**Gave up:** agents with their own special behaviour in code. **Gained:** a new one takes minutes, and every agent goes through the same gate.
**Think again if** two agents ever need to run at different trust levels inside one process.

### 2. Handing over is one exact line

The front door says "Passing this to @midas." and nothing else, and the specialist gets my own words.
**Gave up:** richer hand-offs with context attached. **Gained:** something I can test with one pattern, and no detail lost in a summary.

### 3. A short chain of models that ends at home

Best model, one cloud backup, one local model. Not six providers.
**Gave up:** a little availability on paper. **Gained:** a chain short enough to test for real, whose last link needs no internet.

### 4. Containers over filters

Agents that do not need a shell do not have one, and a shell that is needed runs in a container where the secrets are absent. That beats a filter that looks for secrets being read.
**Gave up:** convenience. Those agents cannot edit files on the machine or install anything. **Why:** [I had the filter attacked](../security.md#filters-lose-walls-hold).

### 5. Approvals show the exact action, and silence is a no

**Gave up:** jobs that finish by themselves overnight when they need permission. **Gained:** a yes that means something.
**Watch for:** asking too often. The number of questions is measured, not guessed.

### 6. Hard refusals live inside the function

If something must never happen, the code that would do it refuses. Not the code that calls it. [Why](../incidents/2026-08-retired-service-came-back.md).

### 7. Numbers come from code

No local model I tested could add up a week of payments. Totals, counts and dates are computed, and the model writes the sentence.

### 8. The unfiltered agent gets no tools

A model that never refuses should never be able to act. Momus can talk, and only from this machine.
**Gave up:** a more useful Momus. He cannot look anything up. **Think again if** a local model becomes good enough to be trusted with read-only search.

### 9. Private network only

The dashboards and agents have no public ports, so no login page on the internet.
**Gave up:** opening anything from a borrowed computer. **Gained:** a whole category of attack I do not have to think about.

### 10. Rules for a test are fixed before the data

The rule for trading research, where it is easiest to fool yourself, and the aim everywhere else. If the bar moves after I have seen the result, I say so next to the result.
