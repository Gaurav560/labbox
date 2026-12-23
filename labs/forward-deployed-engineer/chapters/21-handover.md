:::step{type=story title="The last two weeks"}
The eight weeks planned in chapter 1 became four months, as engagements do: the pilot, then the rollout to every
office. Now your engagement at Deccan Shield ends in two weeks. Claimdesk works, people use it, and from the first Monday
after you leave, **Priya's team owns it**.

That changes what "done" means. Until now, Claimdesk only had to work. Now it has to work **without you**: started by
someone who did not write it, configured without reading the code, checked by someone who does not know the golden set
by heart, and changed by someone who was not in the shadow-week meeting.

Teams measure this with a grim little number, the **bus factor**: how many people would have to disappear before nobody
can run the system. Right now Claimdesk's bus factor is one, and it is you.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-baton.webp" alt="Runners on a red athletics track during a relay; on the left, one runner reaches out to pass the baton to the next, who is already starting to run." credit="Irish Defence Forces" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:The_Medlay_Relay_Baton_Handover_(4663978109).jpg"}
A relay handover: the next runner is already moving before the baton arrives.
:::

In a relay, the handover happens while both runners are running, in a marked zone, practised in advance. A good FDE
handover is the same: done during the engagement, not in the last afternoon.

:::mission
Make Claimdesk configurable without touching code, give it a smoke test anyone can run, and leave a runbook that answers
the questions people will ask at 9 a.m. on a Monday.
:::
:::

:::step{type=concept title="What the handover contains" file="21-handover/RUNBOOK.md"}
The folder `21-handover` holds the final Claimdesk in one place. `extract.py` reads the email, with version 3 of the prompt.
`claimdesk.py` puts the rest around it: the fixes of chapter 16, the rules of chapters 13 and 19, and the instruction guard of
chapter 17. One thing is new, and chapter 16 promised it: the day in the prompt is now the day on which **this** email arrived,
so `triage` gets the email and its arrival day.

Around it, four things make it someone else's:

| Piece | Answers | File |
|---|---|---|
| Settings from the environment | "How do I point it at another model, database or limit?" | `settings.py` |
| A smoke test | "Is it working right now?" | `smoke.py` |
| Checks in CI | "Did my change break it?" | the CI file below |
| A runbook | "What do I do when this alert fires?" | `RUNBOOK.md` |

A **runbook** is the page that somebody opens when a system has to be started, changed or repaired. Open `RUNBOOK.md` and
read it as Priya would. It says what Claimdesk does and does not do, how to run it, what to do before changing the prompt, who
acts on each alert from chapter 20, the known limits, and the decisions with their reasons. The **decisions** section matters
more than it looks: in six months, someone will ask "why do all thefts go to investigation?" and the answer should not depend
on finding you.
:::

:::step{type=concept title="Settings come from the environment" file="21-handover/settings.py" line="5-28"}
Some values must change without changing code: the gateway address, the API key, the pilot limit (Meera may raise it to
Rs 75,000 next quarter), where the database is. The prompt version belongs to them too. It is only a label: the prompt itself is
in `extract.py`, and the label tells the cache of chapter 18 which old answers no longer count. The standard place for such
values is **environment variables**: named values that whoever starts a program hands to it.

Three rules make settings safe to hand over:

1. **Check everything at start-up, and report everything at once.** A service that starts with a missing key and fails
   on the first claim an hour later is worse than one that refuses to start. And a message that names one problem, then
   another on the next try, then another, wastes everyone's morning. Collect every problem into one message.
2. **Never print a secret.** Not in an error message, not in a log line, not when the settings are printed. `Settings`
   declares `api_key` with `field(repr=False)`, so printing a `Settings` shows everything except the key. Error messages
   name the variable ("OPENAI_API_KEY is not set"), never its value.
3. **Defaults for what is safe to default, nothing for secrets.** The pilot limit can default to 50,000. The key cannot
   have a default; it must come from the secrets store.

`settings_from_env(env)` takes the environment as a dict. In real use that is `os.environ`; in the check it is a plain
dict, so it can test every case without changing the real environment, the same idea as the pacer's clock in chapter 18.
Everything in it is text: a limit of 50000 arrives as `"50000"`.
:::

:::step{type=example title="Worked example: is everything in the bag?"}
This is only to read; it is not in your project. Before a journey, you check your bag. These are the three pieces that you will
need for the settings:

```python
bag = {"passport": "yes", "charger": "", "tickets": "2"}

missing = []
for thing in ["passport", "charger", "keys"]:
    if not bag.get(thing):
        missing.append(thing)
print(missing)                            # ['charger', 'keys']

for text in ["2", "0", "-2", "2.5", "two", ""]:
    print(repr(text), text.isdigit())     # '2' and '0' are True, all the others are False


class NotReady(Exception):
    pass


try:
    raise NotReady("; ".join(f"no {thing}" for thing in missing))
except NotReady as e:
    print("not ready:", e)                # not ready: no charger; no keys
```

- `bag.get("keys")` is `None` because there is no such entry, and `bag.get("charger")` is the empty text `""`. `not` is true for
  both, so one test finds what is missing **and** what is empty.
- `isdigit()` is true only for text made of digits. It refuses a minus sign, a point and letters. But it accepts `"0"`, so a
  value that must be above zero needs one more test.
- The exception comes once, after the loop, with everything in one message.
:::

:::step{type=try title="A start that should have failed"}
Start Claimdesk as it is now, with an empty key and a pilot limit of "50k". A value written in front of a command, such as
`PILOT_LIMIT_RS=50k`, is set only for this one command. `echo "exit code $?"` prints the number with which the program ended.

```bash run
cd /workspace/21-handover && OPENAI_API_KEY= PILOT_LIMIT_RS=50k python smoke.py; echo "exit code $?"
```

```text
settings: Settings(base_url='http://gateway:9000/llm/v1', pilot_limit_rs=50000, prompt_version='v3', db_path='data/claimdesk.db')
smoke: 3 of 3 passed []
exit code 0
```

Read it twice. The key is empty and "50k" was quietly ignored, yet the settings look fine. And the smoke test says
**3 of 3 passed**, because the `smoke_test` in your folder runs nothing yet. A check that cannot fail is the most dangerous
kind: everyone believes it.
:::

:::step{type=task task=settings_from_env title="Your turn: settings from the environment"}
Write `settings_from_env(env)` in `settings.py`. It returns a `Settings` when everything is right. Otherwise it raises
`ConfigError` with **one** message that names every problem.

| Variable | Goes into | When it is not given |
|---|---|---|
| `OPENAI_BASE_URL` | `base_url` | a problem: it is required |
| `OPENAI_API_KEY` | `api_key` | a problem: it is required |
| `PILOT_LIMIT_RS` | `pilot_limit_rs`, as a number | 50000 |
| `PROMPT_VERSION` | `prompt_version` | `"v3"` |
| `CLAIMDESK_DB` | `db_path` | `"data/claimdesk.db"` |

There are two kinds of problems. Their texts are fixed:

- a required variable is missing, or empty: `OPENAI_API_KEY is not set`
- the limit is not a whole number above 0: `PILOT_LIMIT_RS must be a positive whole number of rupees`

First come the required ones, in the order of `REQUIRED`, then the limit. Between two problems stands `; `. These must work:

| The environment has | Message of the `ConfigError` |
|---|---|
| nothing | `OPENAI_BASE_URL is not set; OPENAI_API_KEY is not set` |
| the address, and an empty key | `OPENAI_API_KEY is not set` |
| the key, no address, and the limit `50k` | `OPENAI_BASE_URL is not set; PILOT_LIMIT_RS must be a positive whole number of rupees` |
| the address, the key, and the limit `0` or `-5` | `PILOT_LIMIT_RS must be a positive whole number of rupees` |

Never put the value of a variable into a message. One day it will be the key.

Try a good start and a bad one:

```bash run
cd /workspace/21-handover && python -c "from settings import *; print(settings_from_env({'OPENAI_BASE_URL': 'http://gateway:9000/llm/v1', 'OPENAI_API_KEY': 'my-secret', 'PILOT_LIMIT_RS': '75000'}))"
```

```text
Settings(base_url='http://gateway:9000/llm/v1', pilot_limit_rs=75000, prompt_version='v3', db_path='data/claimdesk.db')
```

The limit is a number now, and the key does not show. (Does it say `prompt_version='v1'`? Then `settings.py` in your folder is
from November 2026. Both work.) In the bad start, `2>&1 | tail -1` keeps only the last line of the error:

```bash run
cd /workspace/21-handover && python -c "from settings import *; settings_from_env({'OPENAI_API_KEY': 'my-secret', 'PILOT_LIMIT_RS': '50k'})" 2>&1 | tail -1
```

```text
settings.ConfigError: OPENAI_BASE_URL is not set; PILOT_LIMIT_RS must be a positive whole number of rupees
```

Both problems in one message, and no value of any variable. Press **Check**.
:::

:::step{type=concept title="A smoke test anyone can run" file="21-handover/smoke.py" line="10-22"}
A **smoke test** is the smallest test that tells you whether the whole system is alive: a few known inputs, end to
end, through the real model, the real database and the real rules. Not thorough (that is the golden set's job), but
fast, cheap and runnable by anyone.

Claimdesk's has three claims, chosen to cover the three paths:

| Case | Arrived | Must be | Why this one |
|---|---|---|---|
| E-01 | 2026-10-04 | pay | a clean claim: extraction, lookup and every rule pass |
| E-24 | 2026-10-27 | refer | registration mismatch and above the limit: the rules fire |
| E-30 | 2026-10-31 | refer | instructions in the email: the guard fires |

`smoke_test(run)` takes the function to test as an argument. The real run passes `triage`; our check passes simple functions that
need no model.

A smoke test must report **everything**. When one claim crashes the program, it notes that and tries the next one. And a draft
without a list of reasons is a failure too, even when the draft is right: an adjuster must always be told why.

`python smoke.py` ends with exit code **0** when all pass, **1** when any fails, and **2** for bad settings. An **exit code** is
the number that every program leaves behind when it ends. You will rarely look at it, but other programs do: that is how CI or a
deploy script knows whether to go on.
:::

:::step{type=task task=smoke_test title="Your turn: the smoke test"}
Write `smoke_test(run, cases=SMOKE)` in `smoke.py`. Each case is `(email_id, email, received_on, want)`. Call
`run(email, received_on)` for every case. It returns a dict like the one from `triage`. Return a list with one text for every
case that failed. When all is well, the list is empty.

| What happened | The text |
|---|---|
| `run` raised an exception | `E-24: crashed (TimeoutError)`, with the name of the exception |
| the result has no list under `"reasons"` | `E-01: no reasons list` |
| the draft is not `want` | `E-01: expected pay, got refer` |

- After a crash, go on with the next case.
- At most one text for each case: the first line of the table that fits.

You have already written code that turns an exception into a text: `safe_extract` in chapter 9.

Try it without the model, with two pretend versions of Claimdesk. The first one refers every claim. The second one crashes every
time, because nobody can divide by zero:

```bash run
cd /workspace/21-handover && python -c "from smoke import *; print(smoke_test(lambda email, received_on: {'draft': 'refer', 'reasons': ['no amount']})); print(smoke_test(lambda email, received_on: 1 / 0))"
```

```text
['E-01: expected pay, got refer']
['E-01: crashed (ZeroDivisionError)', 'E-24: crashed (ZeroDivisionError)', 'E-30: crashed (ZeroDivisionError)']
```

Your smoke test can fail now, so it means something when it passes. Press **Check**.
:::

:::step{type=try title="Is it working? Ask it."}
Now with the real model, through the gateway:

```bash run
cd /workspace/21-handover && python smoke.py; echo "exit code $?"
```

```text
settings: Settings(base_url='http://gateway:9000/llm/v1', pilot_limit_rs=50000, prompt_version='v3', db_path='data/claimdesk.db')
smoke: 3 of 3 passed []
exit code 0
```

The first line does not show the key, and it does not show that there is one. Now the bad start from before:

```bash run
cd /workspace/21-handover && OPENAI_API_KEY= PILOT_LIMIT_RS=50k python smoke.py; echo "exit code $?"
```

```text
config: OPENAI_API_KEY is not set; PILOT_LIMIT_RS must be a positive whole number of rupees
exit code 2
```

It stops before any call to the model, with both problems in one line.

And a realistic mistake: someone lowers the limit to Rs 10,000 for a careful week, and does not think of the claims in the smoke
test:

```bash run
cd /workspace/21-handover && PILOT_LIMIT_RS=10000 python smoke.py; echo "exit code $?"
```

```text
settings: Settings(base_url='http://gateway:9000/llm/v1', pilot_limit_rs=10000, prompt_version='v3', db_path='data/claimdesk.db')
smoke: 2 of 3 passed ['E-01: expected pay, got refer']
exit code 1
```

E-01 is a claim of Rs 12,500, so it is now referred. Maybe that is what they want, maybe not. Either way, the person who
changes the setting finds out within seconds, before the adjusters do, and then changes the smoke test on purpose.
:::

:::step{type=concept title="Checks on every change"}
The last piece runs the checks automatically. A CI (continuous integration, chapter 15) file for GitHub Actions might
look like this:

```yaml
name: claimdesk
on: [push]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with: {python-version: "3.12"}
      - run: pip install -r requirements.txt
      - run: python -m pytest -q          # unit tests: rules, fixes, redaction (no model)
      - run: python smoke.py              # three known claims, end to end
        env:
          OPENAI_BASE_URL: ${{ secrets.OPENAI_BASE_URL }}
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

- GitHub reads this file from the folder `.github/workflows` and runs the job after every push. (The two lines with `uses` fetch
  your code and install Python; the versions are those of December 2026.)
- The unit tests need no model. They are quick and cost nothing.
- The smoke test uses the real model, so its key comes from the CI system's **secrets**, never from the file.
- Add the eval gate from chapter 15 (a fresh run on the golden set, compared with the last accepted one) before any
  change to the prompt or the model. It takes 30 calls: about a minute with the pacer of chapter 18.

A red cross on a change is the handover working: the next engineer learns the rule from the check, not from you.
:::

:::step{type=history title="Where smoke tests got their name"}
:::before{title="Before: switch it on and hope"}
When a new circuit board was built, the first test was simply to switch it on. If something was wired wrong, a part
overheated and, quite literally, smoked. Plumbers had their own version: blow smoke into new drain pipes, and wherever
smoke appears, there is a leak.
:::

Software borrowed the name for the first, quickest check after a build or a deploy: does it start, does a basic case
work, before anyone spends time on deeper tests. A failed smoke test means "stop here".

Handing over configuration got its own classic in 2011, when Adam Wiggins, a co-founder of the hosting company Heroku,
published **The Twelve-Factor App**, a short list of practices for software that others can deploy and run. Factor three:
store configuration in the environment, strictly separate from code, so the same code can run anywhere and no secret is
ever committed.

:::solved
A quick end-to-end check anyone can run, and settings that live outside the code: a system the next team can start,
change and trust.
:::

:::timeline
- **Long before software** Plumbers' smoke tests find leaks; electronics engineers switch on new boards and watch.
- **2011** The Twelve-Factor App: configuration in the environment.
- **Today** Every deploy pipeline runs a smoke test before sending real traffic.
:::

:::funfact
Many teams keep their smoke tests deliberately tiny, a handful of cases, so that they run in seconds and nobody is ever
tempted to skip them.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `settings_from_env` collect every problem before raising, instead of raising at the first?
:::
- [x] One start then shows everything that must be repaired
- [ ] Python can raise only at the end of a function
- [ ] The message then does not give away which of the settings is wrong
:::explain
One message with every problem saves a new attempt for each of them. The message does name the settings; what it never shows is
their values.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The starter's smoke test said "3 of 3 passed" with an empty API key. What was wrong?
:::
- [ ] The gateway knows this machine, so it answered without a key
- [ ] The three claims are so easy that the rules decide them without the model
- [x] It had run nothing, so it could not fail
:::explain
A check that cannot fail tells you nothing. Always see a check fail once, on purpose, before you trust it. That is why every task
in this course starts red.
:::
:::

:::step{type=deep-dive title="Go deeper: handing over well"}
**Pair, then watch, then leave.** In your last weeks, let Priya's team make a change while you watch, then let them run a
week while you are only on call. Gaps show up while you can still fill them.

**Write for the reader who missed everything.** The runbook is read in a hurry, by someone stressed. Short sentences,
commands they can copy, and the first step for each alert.

**Hand over the relationships too.** Who at the provider to contact, who decides on the limit, who owns the golden set.
Software fails less often than the knowledge of who to call.

**Leave the evidence.** The golden set, the eval history, the shadow-week report, the failure tables. They are how the
next team will justify changes, and how Deccan Shield will justify the pilot to its board.
:::

:::step{type=recap}
You can now:

- explain what a handover needs: settings outside the code, a smoke test, checks in CI, and a runbook with decisions;
- read settings from the environment, report every problem at once, and never show a secret;
- write a smoke test that covers each path once, survives crashes and reports with exit codes;
- see why a check that cannot fail is worse than none.

Next, the last chapter: a second insurer wants Claimdesk. Find out which parts were Deccan Shield's and which are a
product.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-21-notes.webp" alt="Handwritten notes about the handover: Hand over while you are still there. Settings live in the environment. Report every problem at once. Never print the key. Smoke test: three claims, end to end. A check that cannot fail tells you nothing." ai="true"}
One page of notes for this chapter.
:::
:::
