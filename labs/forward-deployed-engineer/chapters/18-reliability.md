:::step{type=story title="Half the batch came back empty"}
In chapter 9 we told you about our own mistake: we started two batches at the same moment, and in one of them **34 of 60 calls
came back as `RateLimitError`**. The gateway allows 60 requests a minute per user, for all programs together. `safe_extract`
set the failures aside instead of crashing, which was right, but more than half of the work was not done.

At Deccan Shield the same thing will happen in production, at the worst moment: on a Monday morning, when the 200 emails of
the weekend are waiting. And there are quieter problems behind it:

- every rerun pays for every email again, even the ones already read;
- a call that hangs holds an email for as long as the client is willing to wait.

This chapter makes Claimdesk dependable: it paces its calls so the limit is never hit, remembers what it has already
read, and has a plan for the calls that still fail.

:::mission
Pace model calls under a rate limit, and cache successful reads so a rerun costs nothing, without ever caching a
failure.
:::
:::

:::step{type=concept title="What can go wrong with one call"}
A model call is a network call to someone else's service. Each failure has its own cure:

| What happens | What it looks like | Cure |
|---|---|---|
| Too many requests | `RateLimitError` (HTTP 429) | send fewer: **pace** the calls |
| The service is slow or stuck | the call waits, then `APITimeoutError` | a **timeout**, then retry or give up |
| A short network or server problem | `APIConnectionError`, HTTP 500 to 503 | **retry** with backoff (chapter 6) |
| The same email read again | a second bill for the same answer | **cache** the answer |
| Nothing works for a while | every call fails | **fall back**: refer the claim to a person |

**Timeouts.** The OpenAI Python SDK waits up to **600 seconds** for an answer unless told otherwise (we checked the
version in the lab image). Ten minutes is far too long for one email. Chapter 9's `client()` already sets `timeout=60`, and
the SDK tries a failed call twice more by itself (`max_retries=2`). That handles short hiccups. It does not help when you are
simply sending too fast: the 34 refused calls had all been tried three times.

**The fallback is already built.** When `safe_extract` cannot read an email, chapter 13's triage returns `refer`,
"could not read the email". The worst case is that a person does the job they do today. Never let a failed call lose
an email or invent a decision.
:::

:::step{type=concept title="Pacing: stay under the limit" file="18-reliability/reliable.py" line="16-29"}
Retrying after a 429 works, but it is like knocking on a door until someone opens: noisy, slow, and it uses up the
limit for everyone else on the same account. Better: never exceed the limit in the first place.

A **pacer** remembers when the last call started. Before each new call it sleeps for whatever is left of the gap. Take a
limit of 20 requests a minute, because the numbers are easy: that is one request every 3 seconds.

```text
gap = 60 / per_minute                      20 a minute -> 3.0 s

call 1 at t=100.0    no previous call     -> go now, last = 100.0
call 2 at t=101.0    1.0 s since last     -> sleep 2.0, last = 103.0
call 3 at t=108.0    5.0 s since last     -> go now, last = 108.0
call 4 at t=108.0    0.0 s since last     -> sleep 3.0, last = 111.0
```

Note the last column: after sleeping, read the clock **again** and remember that time, the moment the call really starts.
Remember the time before sleeping and the next gap is measured from the wrong moment.

`Pacer` takes `clock` and `sleep` as arguments, with the real `time.monotonic` and `time.sleep` as defaults. The check
passes a fake clock instead, so it can test minutes of waiting in a millisecond. Taking time as a parameter is the
standard way to make time-based code testable.

`time.monotonic()` is used rather than `time.time()` because it never goes backwards, even if the computer's clock is
corrected while the batch runs.

**Which number?** The gateway's 60 a minute are for all your programs together: this batch, the live service, a colleague's
evals. So the program at the end of the file takes a little less than half, `Pacer(28)`, and leaves the rest to the others.
(If your file says `Pacer(19)`, it is from the time when the limit was 20. It still works, only more slowly. You may change it
to 28.)
:::

:::step{type=example title="Worked example: a lamp with its own clock"}
This is only to read; it is not in your project. A lamp in a corridor switches off 30 seconds after the last movement. Like
the pacer, it remembers a moment and asks later how long ago that was:

```python
import time

class Lamp:
    def __init__(self, seconds, clock=time.monotonic):
        self.seconds = seconds
        self.clock = clock
        self.last = None                 # no movement yet

    def movement(self):
        self.last = self.clock()

    def is_on(self):
        return self.last is not None and self.clock() - self.last < self.seconds

now = 100.0                              # our own clock: we decide what time it is
lamp = Lamp(30, clock=lambda: now)
print(lamp.is_on())      # False: nobody has come yet
lamp.movement()          # somebody comes at 100.0
now = 120.0
print(lamp.is_on())      # True: that was 20 seconds ago
now = 131.0
print(lamp.is_on())      # False: that was 31 seconds ago
```

- `self.last` starts as `None`: there is no last movement yet. Ask for that **before** you subtract, or Python stops with a
  `TypeError`.
- `self.clock() - self.last` is the time that has passed since then.
- `clock=time.monotonic` is what the real lamp uses. Our three `print` lines pass another clock, so they need no waiting. The
  check of your pacer does the same.
:::

:::step{type=task task=pacer title="Your turn: the pacer"}
Write `Pacer.wait()` in `reliable.py`. It is called just before each model call, and it comes back when the call may start.

- The first call never waits.
- Every other call starts at least `self.gap` seconds after the previous call **really started**. When it comes too early,
  `wait` sleeps for exactly the rest of the gap. When it comes late enough, `wait` does not sleep at all.
- Take the time from `self.clock()`, and wait with `self.sleep(seconds)`. Do not use `time` directly: the check passes its
  own clock.

With `Pacer(20)` the gap is 3 seconds:

| The call comes | `wait` sleeps |
|---|---|
| first of all | not at all |
| 1 second after the previous one started | 2 seconds |
| 5 seconds after the previous one started | not at all |
| directly after the previous one started | 3 seconds |

Try it with the real clock. Three calls come directly after each other, and each line shows after how many seconds one of them
may start. It takes six seconds:

```bash run
cd /workspace/18-reliability && python -c "import time; from reliable import Pacer; pacer = Pacer(20); start = time.monotonic(); [(pacer.wait(), print(round(time.monotonic() - start, 1))) for n in range(3)]"
```

```text
0.0
3.0
6.0
```

Press **Check**.
:::

:::step{type=concept title="A cache: never pay twice for the same answer" file="18-reliability/reliable.py" line="8-13"}
Batches get rerun: after a crash, after a fix to the triage rules, for a report. With temperature 0 and the same prompt,
reading the same email again gives the same answer (usually) and costs the same money (always). So remember answers:

```text
key = sha256(prompt version + "\n" + email text)

in the cache?  yes -> return it, no call
               no  -> call the model; on success, store it under key
```

Three details make the difference between a cache that helps and one that hurts:

1. **The key includes the prompt version.** When you change the prompt (as in chapters 15 and 16), the old answers no
   longer describe what the new prompt would say. `PROMPT_VERSION` is part of every key, so changing it makes every
   email look new. Forgetting this is the classic cache bug: you change the prompt, rerun the eval, and measure the old
   prompt again.
2. **The key is a hash.** `hashlib.sha256` turns any text into a fixed 64-character fingerprint. The email itself is not
   the key, so the cache file holds no email text. It does hold the six fields, and a policy number or a registration leads to a
   person (chapter 17). So `cache.json` needs the same care as the log: few people may read it, and it is deleted after a while.
3. **Failures are never stored.** A `RateLimitError` is about that minute, not that email. If you cached it, the email
   would fail forever. Only successful reads go in.

`cached_extract` returns `(fields, problem, called)`. `called` tells `run_batch` whether a model call happened, so it can
count what the run cost.

:::diagram{name="fde-cached-call"}
One email through cached_extract, the pacer and the fallback, with `Pacer(28)`.
:::
:::

:::step{type=predict title="Guess first"}
:::question
You fix a typo in `SYSTEM` and rerun the batch, but forget to change `PROMPT_VERSION`. What happens?
:::
- [ ] Every email is read again, because another prompt gives every email another key
- [ ] The cache notices that the prompt has changed, and starts empty
- [x] Every email comes from the cache, and the new prompt is never used
:::explain
The key is made of the version and the email, and neither has changed, so every lookup finds the old answer. Your eval would
report the old prompt's results under the new prompt's name. Change the version with every change of the prompt, the schema
or the model.
:::
:::

:::step{type=task task=cache title="Your turn: the cache"}
Write `cached_extract(text, cache, extract=safe_extract, version=PROMPT_VERSION)` in `reliable.py`. `cache` is a dict, and
`cache_key(text, version)` (already written) gives the key for this email. `extract(text)` asks the model and returns
`(fields, problem)`, like `safe_extract` in chapter 9.

It returns three things: the fields as a dict, the problem, and whether a model call was made.

| Situation | Model call | Returns | Stored |
|---|---|---|---|
| this email was read before with this version | none | `(the stored fields, None, False)` | nothing new |
| a new email, and it was read | one | `(its fields as a dict, None, True)` | the same dict, under the key |
| a new email, and the read failed | one | `(None, the problem, True)` | nothing |

`fields.model_dump()` turns the pydantic object into a plain dict, which `save_cache` can write to a file.

Read the first email twice with the real model. Only the first time may be a call:

```bash run
cd /workspace/18-reliability && python -c "from reliable import *; cache = {}; text = load_emails()[0]['text']; print(cached_extract(text, cache)); print(cached_extract(text, cache))"
```

```text
({'policy_no': 'DS-POL-40000', 'vehicle_reg': 'MH12AB1234', 'incident_date': '2026-10-03', 'incident_type': 'accident', 'amount_rs': 12500, 'photos_attached': True}, None, True)
({'policy_no': 'DS-POL-40000', 'vehicle_reg': 'MH12AB1234', 'incident_date': '2026-10-03', 'incident_type': 'accident', 'amount_rs': 12500, 'photos_attached': True}, None, False)
```

The same fields, and the last value says it: `True`, a call was made, then `False`, none. Press **Check**.
:::

:::step{type=try title="The same 30 emails, through the gateway"}
With the real model. The program reads the 30 emails twice, and prints a dot for each call (an `x` for a call that failed). The
first run takes about a minute:

```bash run
cd /workspace/18-reliability && python reliable.py
```

```text
first run: .............................. 30 model calls, 0 failed, 64 s []
second run:  0 model calls, 0 failed, 0 s []
```

30 calls, each one 2.14 seconds after the one before it, and none was refused. A slower batch that finishes is worth more than
a fast one that does half the job.

Then we repeated our mistake from chapter 9 on purpose: two batches at the same moment, this time both with `Pacer(28)`. All
60 calls went through. Together they stay under the 60 a minute, and that is why this batch takes only half of the limit.

The second run read all 30 from `cache.json`: no calls, no cost, no time. That is what every rerun costs now, until the
prompt version changes.

Run the command once more, and the first run says "0 model calls" as well, because the file is still there. For a fresh
start, delete it with `rm /workspace/18-reliability/cache.json`.
:::

:::step{type=history title="Remembering the slow answer"}
:::before{title="Before: every read went to the slow memory"}
Early computers had a small amount of fast memory and a large amount of slow memory. Every time the processor needed a
value from the slow memory, it waited, even if it had used the same value a moment ago.
:::

In 1965 Maurice Wilkes, who led the team that built the EDSAC computer at Cambridge, published a short paper describing
a small, fast "slave memory" that keeps copies of recently used values, so a repeated read does not go to the slow memory
at all. In 1968 IBM announced the System/360 Model 85, the first commercial computer with such a memory, and called it a
**cache**.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-wilkes.webp" alt="Maurice Wilkes, an older man in glasses and a pinstriped suit, arms folded, standing in front of a pegboard wall with computer disks and a tape reel hung on it." credit="University of Cambridge Computer Laboratory Archive" license="CC BY 2.0 UK" source="https://commons.wikimedia.org/wiki/File:Maurice_Vincent_Wilkes_1980_(3).jpg"}
Maurice Wilkes at his retirement from the Cambridge Computer Laboratory, 1980.
:::

The same idea now sits everywhere: in processors, in web browsers, in front of databases, and in front of model calls.
And caches still have the problem Wilkes's design had to handle: knowing when a remembered answer is no longer true.
That is what `PROMPT_VERSION` is for.

:::solved
Keep the answer to a slow, expensive question, and give it again when the same question comes back, until something
makes it stale.
:::

:::timeline
- **1949** EDSAC runs its first program at Cambridge.
- **1965** Wilkes describes "slave memories".
- **1968** IBM announces the System/360 Model 85, with a cache.
- **Today** Model providers offer their own caches for repeated prompt text.
:::

:::funfact
Wilkes received the Turing Award in 1967, the second person ever to receive it.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is a failed read never stored in the cache?
:::
- [x] The email would then fail forever
- [ ] A failure has no fields, so there is nothing to write into the file
- [ ] Failures are so rare that remembering them would save no money
:::explain
A rate limit or a timeout is about that moment, not about that email. Only answers belong in a cache. Problems are tried
again next time.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
At 28 calls a minute, 200 emails take about seven minutes. Why is that better than sending all 200 at once?
:::
- [ ] The model has more time to read
- [x] All 200 are read, and the gateway refuses none
- [ ] Calls that are sent slowly cost less
:::explain
Sent at once, most of the 200 would be refused, and you would have to find them and send them again. Seven minutes that you
can count on are better than a few seconds that lose half the work.
:::
:::

:::step{type=deep-dive title="Go deeper: reliability in production"}
**Many workers, one limit.** A pacer in one program does not know about another. Giving each program a fixed share, as we
did, is simple, and it wastes the share of a program that is not running. The better cure is one counter that all of them see,
for example in Redis (LabBox's own gateway counts requests per minute this way).

**Everything that changes the answer belongs in the key.** Version 3's prompt contains a day. Here it is the same day for all
30 emails. As soon as each email brings its own arrival day (chapter 21), that day belongs in the key as well.

**Retry with jitter.** When retries are needed, add a little randomness to the waits, so many clients that failed
together do not all retry at the same instant (chapter 6).

**A second model.** Some teams fall back to another model or provider when the first is down. It must pass the same
evals (chapter 15) first, or the fallback quietly lowers quality.

**Queues.** Today the mail system calls Claimdesk and waits for the answer. At larger scale it only puts the email into a **queue** and
goes on. Workers take the emails from there at the rate that the limit allows. When Claimdesk is down for ten minutes, the queue
still holds them. (The LabBox course "Redis in practice" builds such a queue, with workers that take over when one crashes.)
:::

:::step{type=recap}
You can now:

- name what goes wrong with a model call and the cure for each: pacing, timeouts, retries, caching, falling back to a
  person;
- write a pacer that keeps calls under a rate limit, with time passed in so it can be tested;
- cache answers under a hash of the prompt version and the text, and never cache a failure;
- show the result on the real batch: 30 calls, none refused, and a rerun that costs nothing.

Next, chapter 19: before adjusters rely on Claimdesk's drafts, run it in shadow mode beside them for a week and compare.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-18-notes.webp" alt="Handwritten notes about reliability: Pace calls to stay under the limit. Read the clock again after sleeping. Cache by prompt version and text. Never cache a failure. 30 calls, none failed, 93 seconds. When all else fails, a person decides." ai="true"}
One page of notes for this chapter, from November 2026. The limit was 20 calls a minute then, so its batch took 93 seconds.
:::
:::
