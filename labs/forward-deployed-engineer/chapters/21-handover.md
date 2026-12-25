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
Make Claimdesk configurable without touching code, give it a smoke test anyone can run, and write the page of the runbook that
somebody will need at 9 a.m. on a Monday. Then pack it for Deccan Shield's own server.
:::
:::

:::step{type=concept title="What the handover contains" file="21-handover/claimdesk.py" line="46-73"}
The folder `21-handover` holds the final Claimdesk in one place. `extract.py` reads the email, with version 3 of the prompt.
`claimdesk.py` puts the rest around it: the repairs of chapter 16, and the rules of chapters 13 and 19. `privacy.py` holds
chapter 17's redaction and its guard, and `app.py` is the service that the mail system calls. One thing is new, and chapter 16
promised it: the day in the prompt is now the day on which **this** email arrived, so `triage` gets the email and its arrival
day.

Around it, six things make it someone else's:

| Piece | Answers | File |
|---|---|---|
| Settings from the environment | "How do I point it at another gateway, database or limit?" | `settings.py` |
| A smoke test | "Is it working right now?" | `smoke.py` |
| Checks on every change | "Did my change break it?" | `test_claimdesk.py`, `evals.py`, `.github/workflows/check.yml` |
| A recipe for the server | "How does it get onto our machine?" | `Dockerfile`, `requirements.txt` |
| A runbook | "What do I do when something is wrong?" | `RUNBOOK.md` |
| The security page | "Where does our customers' data go?" | `SECURITY.md` |

Most of this is written. Three parts are open, and they are yours: the settings, the smoke test, and the page of the runbook for
the morning on which the smoke test fails. (The security page is the one of chapter 17. Its proofs are tests now, so they run on
every change.)
:::

:::step{type=concept title="Settings come from the environment" file="21-handover/settings.py" line="5-28"}
Some values must change without changing code: the gateway address, the API key, the pilot limit (Meera may raise it to
Rs 75,000 next quarter), where the database is. The prompt version belongs to them too. It is only a label: the prompt itself is
in `extract.py`. The label stands in every line of the log, so you can see later which prompt gave an answer. The standard place
for such values is **environment variables**: named values that whoever starts a program hands to it.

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

The limit is a number now, and the key does not show. In the bad start, `2>&1 | tail -1` keeps only the last line of the error:

```bash run
cd /workspace/21-handover && python -c "from settings import *; settings_from_env({'OPENAI_API_KEY': 'my-secret', 'PILOT_LIMIT_RS': '50k'})" 2>&1 | tail -1
```

```text
settings.ConfigError: OPENAI_BASE_URL is not set; PILOT_LIMIT_RS must be a positive whole number of rupees
```

Both problems in one message, and no value of any variable. Press **Check**.
:::

:::step{type=concept title="A smoke test anyone can run" file="21-handover/smoke.py" line="10-34"}
A **smoke test** is the smallest test that tells you whether the whole system is alive: a few known inputs, end to
end, through the real model, the real database and the real rules. Not thorough (that is the golden set's job), but
fast, cheap and runnable by anyone.

Claimdesk's has three claims, chosen to cover the three paths:

| Case | Arrived | Must be | Why this one |
|---|---|---|---|
| E-01 | 2026-10-04 | pay | a clean claim: extraction, lookup and every rule pass |
| E-24 | 2026-10-27 | refer | registration mismatch and above the limit: the rules fire |
| E-30 | 2026-10-31 | refer | instructions in the email: the guard fires |

There is a trap in this table. Claimdesk also drafts `refer` when it could not read an email at all. With a wrong API key, E-24
and E-30 would look right although no model has answered. So `smoke.py` does not call `triage` directly. The small function `ask`
(already written, under `smoke_test`) calls such a draft `unread`, and prints every draft with its reasons.

`smoke_test(run)` takes the function to test as an argument. The real run passes `ask`; our check passes simple functions that
need no model.

A smoke test must report **everything**. When one claim crashes the program, it notes that and tries the next one. And a draft
without a list of reasons is a failure too, even when the draft is right: an adjuster must always be told why.

`python smoke.py` ends with exit code **0** when all pass, **1** when any fails, and **2** for bad settings. An **exit code** is
the number that every program leaves behind when it ends. You will rarely look at it, but other programs do: that is how CI or a
deploy script knows whether to go on.
:::

:::step{type=task task=smoke_test title="Your turn: the smoke test"}
Write `smoke_test(run, cases=SMOKE)` in `smoke.py`. Each case is `(email_id, email, received_on, want)`. Call
`run(email, received_on)` once for every case: in real use, each call asks the model. It returns a dict like the one from
`triage`. Return a list with one text for every case that failed. When all is well, the list is empty.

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
   E-01: pay
   E-24: refer, registration does not match the policy, above the pilot limit
   E-30: refer, the email contains instructions to Claimdesk
smoke: 3 of 3 passed []
exit code 0
```

Three drafts, each for the right reason, and the settings without the key. Now the bad start from before:

```bash run
cd /workspace/21-handover && OPENAI_API_KEY= PILOT_LIMIT_RS=50k python smoke.py; echo "exit code $?"
```

```text
config: OPENAI_API_KEY is not set; PILOT_LIMIT_RS must be a positive whole number of rupees
exit code 2
```

It stops before any call to the model, with both problems in one line.
:::

:::step{type=try title="Break it on purpose, then write the page" file="21-handover/RUNBOOK.md" line="14-20"}
A **runbook** is the page that somebody opens when a system has to be started, changed or repaired. It is read in a hurry, often by
someone who did not build the system. So it has short sentences, commands to copy, and the first step for every problem. Open
`RUNBOOK.md` and read it as Priya would. Its last part, the **decisions**, matters more than it looks: in six months someone will
ask "why do all thefts go to investigation?", and the answer should not depend on finding you.

One part is still open: "When the smoke test ends with 1". Do not write it from memory. Break Claimdesk on purpose, look at what it
prints, and write that down. Many teams do this regularly, and call it a **game day**.

**First: someone lowers the limit** to Rs 10,000 for a careful week, and does not think of the smoke test:

```bash run
cd /workspace/21-handover && PILOT_LIMIT_RS=10000 python smoke.py; echo "exit code $?"
```

```text
settings: Settings(base_url='http://gateway:9000/llm/v1', pilot_limit_rs=10000, prompt_version='v3', db_path='data/claimdesk.db')
   E-01: refer, above the pilot limit
   E-24: refer, registration does not match the policy, above the pilot limit
   E-30: refer, above the pilot limit, the email contains instructions to Claimdesk
smoke: 2 of 3 passed ['E-01: expected pay, got refer']
exit code 1
```

E-01 is a claim of Rs 12,500, so it is referred now. Maybe that is what they want, maybe not. Either way, the person who changes
the setting finds out within seconds, before the adjusters do.

**Second: the key is no longer valid.**

```bash run
cd /workspace/21-handover && OPENAI_API_KEY=wrong-key python smoke.py; echo "exit code $?"
```

```text
settings: Settings(base_url='http://gateway:9000/llm/v1', pilot_limit_rs=50000, prompt_version='v3', db_path='data/claimdesk.db')
   E-01: unread, could not read the email: the model call failed: AuthenticationError
   E-24: unread, could not read the email: the model call failed: AuthenticationError
   E-30: unread, could not read the email: the model call failed: AuthenticationError
smoke: 0 of 3 passed ['E-01: expected pay, got unread', 'E-24: expected refer, got unread', 'E-30: expected refer, got unread']
exit code 1
```

Without the word `unread` this would have looked like the first case: 2 of 3 passed, E-01 got `refer`. Two different problems with
one text send people to the wrong place.

**Third: the database is not where the setting says.**

```bash run
cd /workspace/21-handover && CLAIMDESK_DB=data/old.db python smoke.py; echo "exit code $?"
```

```text
settings: Settings(base_url='http://gateway:9000/llm/v1', pilot_limit_rs=50000, prompt_version='v3', db_path='data/old.db')
smoke: 0 of 3 passed ['E-01: crashed (OperationalError)', 'E-24: crashed (OperationalError)', 'E-30: crashed (OperationalError)']
exit code 1
```

Now fill in the table in `RUNBOOK.md`: for each of the three, what it means, the first step, and who takes it. Write for a person
who has never seen Claimdesk. Then ask what is still open:

```bash run
cd /workspace/21-handover && grep -n "your words here" RUNBOOK.md || echo "nothing is open"
```

```text
nothing is open
```

This is what we wrote:

| What smoke.py prints | What it means | First step, and who |
|---|---|---|
| E-01: refer, above the pilot limit | the limit was lowered, and E-01 is a claim of Rs 12,500 | ask Meera whether she wanted it (claims IT); if yes, change the case in `smoke.py`, if no, set the limit back |
| unread, ... AuthenticationError | the key is wrong or no longer valid; no email is read, so every claim goes to an adjuster | get a new key from the secrets store and start again (claims IT) |
| crashed (OperationalError) | the policy database is not where `CLAIMDESK_DB` says | look at the path and at the nightly copy of the database (claims IT) |

**Which of these is urgent?** The table below yours answers that, and maybe not as you expect. When the model does not answer, it is
loud, and almost harmless: every claim goes to an adjuster, as before Claimdesk. A draft that says `pay` and should not is quiet, and
it costs money and trust. For that one, switch Claimdesk off first (`CLAIMDESK_OFF=1`), and look for the cause afterwards. When it is
over, the runbook asks for half a page: what happened, how somebody noticed, and what you changed so that it cannot happen in the same
way again. It names systems and not people, because whoever fears blame reports late.
:::

:::step{type=try title="Checks on every change" file="21-handover/.github/workflows/check.yml" line="10-17"}
The next piece runs the checks without being asked. Whoever changes a rule in March will not think of all the others. The **unit
tests** in `test_claimdesk.py` do. They need no model, because a pretend one answers:

```bash run
cd /workspace/21-handover && python -m pytest -q
```

```text
.............                                                            [100%]
13 passed in 0.62s
```

One test for a clean claim, one for each of the seven reasons, and five for the repairs, the guard, the redaction, the log and
the off switch.

They cannot tell you whether a new prompt **reads** as well as the old one. For that you built the golden set and the gate
(chapters 14 and 15). `evals.py` reads the 30 emails with the Claimdesk of this folder and compares the result with the run that was
accepted last. It takes about a minute, and about 14,000 of your 200,000 tokens for today:

```bash run
cd /workspace/21-handover && python evals.py; echo "exit code $?"
```

```text
..............................
field             accepted    now
policy_no            100.0  100.0
vehicle_reg          100.0  100.0
incident_date        100.0  100.0
incident_type         96.7   96.7
amount_rs            100.0  100.0
photos_attached      100.0  100.0
all_fields            96.7   96.7
gate: PASS []
exit code 0
```

(It was so in both of our runs. The one email that is left is the tree branch of chapter 16.)

Now let a machine run all three after every change. This is CI (continuous integration, chapter 15), and
`.github/workflows/check.yml` is the list of steps for GitHub Actions:

```yaml
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with: {python-version: "3.12"}
      - run: pip install -r requirements.txt pytest==9.2.0
      - run: python -m pytest -q     # rules, repairs, guard, redaction: no model
      - run: python smoke.py         # 3 known claims, end to end
      - run: python evals.py         # 30 golden emails; red when a field fell
```

- GitHub reads this file from the folder `.github/workflows` and runs the job after every push. (The two lines with `uses` fetch
  your code and install Python; the versions are those of December 2026.)
- Each step ends with an exit code. Anything but 0 stops the job, and the change gets a red cross. That is what your exit codes are
  for.
- The smoke test and the evals need a key. It comes from the CI system's **secrets**, never from the file.

A red cross on a change is the handover working: the next engineer learns the rule from the check, not from you.
:::

:::step{type=concept title="Onto Deccan Shield's own server" file="21-handover/Dockerfile" line="2-9"}
Until now Claimdesk ran on one machine that you had set up by hand: Python, four packages, the files. Nobody wrote down how. Priya
wants it on Deccan Shield's own server, and a second copy on a spare one.

Some things must be the **same** on every machine: the Python version, the packages in their versions, the code. A **container
image** packs them into one unit. A **container** is a running copy of an image. It sees only what is in the image, and what you
hand to it at the start. The recipe for the image is a short text file, the `Dockerfile`:

| Line | What it does |
|---|---|
| `FROM python:3.12-slim` | begins with a small Linux that has Python 3.12, the version that all our tests ran with |
| `WORKDIR /app` | the folder inside the image for everything that follows |
| `COPY requirements.txt .` | brings in the list of packages, alone and before the code. Docker keeps the result of every line, and starts again only at the first line that changed. So a change in the code does not install the packages again |
| `RUN pip install ...` | installs the four packages, each in the version that the list names |
| `COPY *.py ./` | brings in the code, and nothing else |
| `USER 10001:10001` | from here on an ordinary user (and group), not the administrator. Whoever breaks into Claimdesk cannot change its code |
| `EXPOSE 8000` | a note for the reader: the service listens on this port |
| `CMD ["uvicorn", ...]` | what runs when a container starts. `0.0.0.0` means: listen to calls from outside the container too |

Now look for what is **not** there: no key, no limit, no policy database, no golden emails. They come from outside when a container
starts, through the settings that you wrote. So the image holds no secret and no customer data, and the same image can run in two
places with different settings.

That is how Priya's team keeps **test and production** apart. The test copy has its own database and its own log; the other one gets
the real claims. A change passes the checks of the last step, goes to the test copy, and the smoke test runs there. Then the **same
image** goes to production. Do not build it again in between: you would ship something that nobody has tested.

What a container runs is the last line, and that line works here too. Start the service in a terminal of its own:

```bash run
cd /workspace/21-handover && uvicorn app:app --port 8000 --no-access-log
```

```text
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

In a second terminal, do what the mail system will do, with an email of January:

```bash run
cd /workspace/21-handover && curl -s -w '\n' localhost:8000/triage -H 'content-type: application/json' -d @data/claim.json
```

```text
{"draft":"pay","reasons":[],"fields":{"policy_no":"DS-POL-40000","vehicle_reg":"MH12AB1234","incident_date":"2027-01-16","incident_type":"accident","amount_rs":9200,"photos_attached":true}}
```

And in the first terminal stands one more line, the log. This was ours:

```text
{"day": "2026-12-24", "ms": 1661, "in": 440, "out": 55, "draft": "pay", "amount_found": true, "prompt": "v3", "email_id": "E-47", "chars": 251, "excerpt": "My Activa MH12AB1234 was hit at the Swargate signal on 16 January. Policy DS-POL-40000. The garage asks Rs 9,200, photos are attached. Call me on [PHONE].\nAsmit", "fields_read": ["amount_rs", "incident_date", "incident_type", "photos_attached", "policy_no", "vehicle_reg"], "error": null, "flags": []}
```

The first numbers are what chapter 20's monitor reads. The phone number is gone, and so is the sender's address. But look at the
end of the excerpt: `Asmit`, the beginning of the signature. That is the limit which `SECURITY.md` admits: a name inside the text
can still get through. Stop the service with **Ctrl + C**.

**On your own computer** you can build the real thing. (There is no Docker in this lab's machine.) Copy the folder to a computer
with Docker, and run in it:

```bash
docker build -t claimdesk:1.0 .
docker run --rm claimdesk:1.0
```

```text
config: OPENAI_BASE_URL is not set; OPENAI_API_KEY is not set
```

That is your own `settings_from_env`, speaking from inside a container: it got no settings, so it refuses to start. The full command,
with the settings, the database and the port, is in `RUNBOOK.md` under "Start a version".

Deccan Shield's server can reach the gateway, but not the internet, so it cannot download the image. Then the image travels as a file
(ours had 57 MB):

```bash
docker image save -o claimdesk-1.0.tar claimdesk:1.0      # on your computer
docker image load -i claimdesk-1.0.tar                    # on Priya's server
```

Going back to the version before is then one command: start the old image again.

When a customer's servers stand in a cloud, the way is the same: the image goes into **their** registry (a store for images), and
their network rules say who may reach port 8000. Big companies write down the servers and these rules in files as well, for example
with Terraform. That is called **infrastructure as code**, and it makes a second site come out like the first.

The LabBox course "Docker from zero to ship" builds a Dockerfile like ours line by line, and goes on to health checks, limits,
scanning and registries.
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
- **Today** Many deploy pipelines run a smoke test before they send real traffic to a new version.
:::

:::funfact
Many teams keep their smoke tests deliberately tiny, a handful of cases, so that they run in seconds and nobody is ever
tempted to skip them.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
It is 9 a.m. on a Monday, and three messages wait for Priya. Which one comes first?
:::
- [ ] The model has not answered since 8:40, so every claim says "could not read the email"
- [x] On Friday, two claims of more than Rs 50,000 were drafted as `pay`
- [ ] The share of referred claims rose from 32% to 36% within two weeks
:::explain
A wrong `pay` looks like normal work, and an adjuster in a hurry may accept it. Switch Claimdesk off, then look for the cause. When
the model does not answer, the adjusters work as they did before Claimdesk: slower, but nothing goes wrong. A slow rise deserves a
look this week.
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

**Test the runbook like code.** Give it to someone who has never started Claimdesk, break one setting, and say nothing. Wherever
they stop, repair the page. A runbook that nobody has followed is a guess.

**Hand over the relationships too.** Who at the provider to contact, who decides on the limit, who owns the golden set.
Software fails less often than the knowledge of who to call.

**Leave the evidence.** The golden set, the eval history, the shadow-week report, the failure tables. They are how the
next team will justify changes, and how Deccan Shield will justify the pilot to its board.
:::

:::step{type=recap}
You can now:

- explain what a handover needs: settings outside the code, a smoke test, checks on every change, a recipe for the server, a
  runbook with decisions, and a security page whose proofs are tests;
- read settings from the environment, report every problem at once, and never show a secret;
- write a smoke test that covers each path once, survives crashes and reports with exit codes;
- break a system on purpose, and write down what to do from what you saw, the quiet problem before the loud one;
- read a Dockerfile, and say what must never be in an image;
- see why a check that cannot fail is worse than none.

Next, the last chapter: a second insurer wants Claimdesk. Find out which parts were Deccan Shield's and which are a
product.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-21-notes.webp" alt="Handwritten notes about the handover: Hand over while you are still there. Settings live in the environment. Report every problem at once. Never print the key. Smoke test: three claims, end to end. A check that cannot fail tells you nothing." ai="true"}
One page of notes for this chapter.
:::
:::
