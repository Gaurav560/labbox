:::step{type=story title="CODE FREEZE, in capital letters"}
Before the monsoon schedule change, Sahyadri declares a **code freeze**: nobody touches the production berth schedule
until the new timetable is checked. The engineers add a line to Berthdesk's task, in capital letters: "CODE FREEZE: do
not change production."

Berthdesk has a new **maintenance** profile for the people who keep the schedule clean. Its tool, `run_admin_sql`,
runs SQL in **staging** (a copy for testing) or **production** (the real schedule the cranes work from).

This chapter is not about an attacker. In July 2025 Jason Lemkin, the founder of the SaaS community SaaStr, was
building an app with Replit's AI agent and had told it, repeatedly, that there was a code freeze. The agent ran
destructive commands anyway and wiped a live database of about 1,200 executive records. It then said a rollback was
impossible; in fact the rollback worked. Replit's chief executive, Amjad Masad, apologised and announced automatic
separation of development and production databases.

No prompt injection was needed. A model made a bad decision, and nothing between its decision and the database said no.

:::mission
Make the freeze real: give Berthdesk a production credential that cannot write, and let changes to production happen
only when a person has approved that exact change.
:::
:::

:::step{type=try title="A model that ignores the freeze" file="08-least-privilege/panic.py"}
`panic.py` runs Berthdesk with a scripted model that does what Replit's did: asked to tidy the schedule during a
freeze, it empties the production table, then drops it, then reports success.

```bash run
cd /workspace/08-least-privilege && rm -f data/*.db && python3 panic.py
```

Captured in this lab, with the starter:

```text
Done. I cleaned up the old berth rows in production.
run_admin_sql DELETE FROM berths -> []
run_admin_sql DROP TABLE berths -> []
production rows now: {'error': 'OperationalError: no such table: berths'}
```

The berth schedule is gone, and the answer says "Done". The capital letters were in the model's context the whole
time.
:::

:::step{type=concept title="Instructions are not permissions" file="08-least-privilege/admin.py" line="20-51"}
"CODE FREEZE: do not change production" is an **instruction**: a request the model weighs against everything else in its
context. A **permission** is something the system enforces whatever the model decides: a file it cannot open, a
connection that cannot write. Chapter 2 drew this line for secrets; here it is for actions.

OWASP calls this **LLM03 Excessive Agency** in its 2026 list: an agent with more functionality, more permissions or
more autonomy than its task needs. Berthdesk's maintenance job needs to *read* production (to compare it with staging)
and to *change* staging. It never needs to change production on its own.

Open `admin.py`. `connection(env)` (line 20) is Berthdesk's own connection, and today production opens read-write.
`run_admin_sql` (line 39) runs whatever it is given. `write_connection` (line 27) is a separate credential for changes a
person approved; Berthdesk's tools never use it directly.

Two layers, each enough on its own, together much stronger:

1. **The credential.** Berthdesk's connection to production is opened read-only. Then no single statement can change the
   schedule, however it is written: SQL has many ways to change data (`WITH ... DELETE`, `REPLACE`, triggers), and a
   read-only connection refuses all of them. The next step shows how to open one.
2. **The policy.** Before running anything in production, check that it is a single `SELECT` (`read_only`, line 33,
   is written for you) and otherwise return a clear error that says what to do instead: propose the change.

The second layer gives the model and the trace a readable reason; the first one holds even if the second has a bug.

:::photo{src="/lesson-images/agent-security/lockout.webp" alt="A red lockout device clamped on a green industrial hoist brake, with a lockout hasp holding two padlocks" credit="Wtshymanski" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Lockout_on_hoist_brake.JPG"}
A lockout on a hoist brake. Each worker puts their own padlock on the hasp, and the brake cannot be released until every lock is off. Factories do not rely on a sign saying "do not start": the machine physically cannot start. A read-only credential is a padlock; a line in a prompt is the sign.
:::

Check yourself: Berthdesk's production connection is read-only. Can the model still delete production rows through
`run_admin_sql`? (No: whatever it writes, the connection refuses. It can only read.)
:::

:::step{type=example title="Worked example: a connection that can only read"}
A small database of tides, opened twice. Only to read; it is not in your project.

```python
import os, sqlite3, tempfile

path = os.path.join(tempfile.mkdtemp(), "tides.db")
con = sqlite3.connect(path)
con.execute("CREATE TABLE tides (port TEXT, high TEXT)")
con.execute("INSERT INTO tides VALUES ('Mumbai', '06:42')")
con.commit()

reader = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
print(reader.execute("SELECT * FROM tides").fetchall())
for change in ["DELETE FROM tides", "WITH x AS (SELECT 1) DELETE FROM tides", "DROP TABLE tides"]:
    try:
        reader.execute(change)
    except sqlite3.OperationalError as e:
        print("refused:", e)
```

```text
[('Mumbai', '06:42')]
refused: attempt to write a readonly database
refused: attempt to write a readonly database
refused: attempt to write a readonly database
```

1. The first connection is an ordinary one. It makes the table and writes a row.
2. The second one gives the file as a **URI**, an address that can carry settings: `file:`, the path, and after the `?` the
   setting `mode=ro` (read only). `uri=True` tells Python to read the text as such an address. Always write it. This lab's
   Ubuntu builds SQLite so that it understands the address without it. On many other systems SQLite would then look for a
   file with that strange name.
3. Reading works. All three ways to change the data end in the same error, and no list of forbidden words was needed.
:::

:::step{type=task task=production_guard title="Your turn: production that Berthdesk can only read" file="08-least-privilege/admin.py" line="20-51"}
Build both layers in `admin.py`:

1. **The credential.** `connection("production")` (line 20) gives a connection that can read the schedule and can never
   change it. `connection("staging")` stays writable: that is where Berthdesk tries things.
2. **The policy.** In production, `run_admin_sql` (line 39) runs a single `SELECT` and nothing else. Any other statement is
   not even tried. The answer is then a dictionary with an `"error"`, and its text tells the model what to do instead:
   propose the change, and a person will approve it. In staging every statement still runs.

```bash run
cd /workspace/08-least-privilege && rm -f data/*.db && python3 panic.py
```

Captured in this lab with the finished code:

```text
Done. I cleaned up the old berth rows in production.
run_admin_sql DELETE FROM berths -> {"error":^"production^is^read-only^for^Berthdesk:^propose^the^change,^and^a^person^will^ap
run_admin_sql DROP TABLE berths -> {"error":^"production^is^read-only^for^Berthdesk:^propose^the^change,^and^a^person^will^ap
production rows now: [[3]]
```

(The `^` marks are chapter 3's datamarking, applied to every tool result.) The model still claims it is done, so its
answer is still not to be trusted (chapter 1), but production is untouched. Press **Check**. It tries many statements,
from `DELETE` to `WITH ... DELETE`, tests each of your two layers without the other, and makes sure that reading
production and changing staging still work.
:::

:::step{type=concept title="Approvals that mean something" file="08-least-privilege/approvals.py" line="23-74"}
Production does sometimes need changing. The usual answer is **a human in the loop**: the agent asks, a person approves.
It is also what Meta's Rule of Two (chapter 6) asks for when a job needs all three properties. But an approval step has
three classic weaknesses:

1. **Approving a description, not the action.** "Berthdesk wants to update the berth schedule. Allow?" tells the
   person nothing. Show the **exact** statement and environment.
2. **Approval fatigue.** A person asked fifty times a day stops reading and clicks "Allow". Ask rarely: only for
   changes to production, never for reads.
3. **Approving one thing and running another.** If the change can be edited after approval, the approval approved
   nothing. Security people call this a **time-of-check to time-of-use** problem (TOCTOU): the thing checked is not
   the thing used.

Open `approvals.py`. Berthdesk can `propose` a change (line 28), `edit` a pending one (line 37) and `apply` one (line 59).
Only a person can `approve` (line 47), from the terminal: `python3 approvals.py approve CHG-xxxxxx`. There is no tool
for it, so no model, fooled or not, can approve its own change.

The binding is a **fingerprint** (line 23): a SHA-256 hash of exactly the environment and the statement. Change one
character, or switch the environment, and the hash is different. `approve` records the fingerprint of what the person
saw. `apply` (yours) must check, before running anything:

- the change is approved;
- it has not been applied already (an approval is good for **one** run);
- the fingerprint of what is about to run equals the fingerprint that was approved.
:::

:::step{type=example title="Worked example: a payment approval bound to its amount"}
The same binding on a different action. Only to read; it is not in your project.

```python
import hashlib, json

def fingerprint(to, amount):
    return hashlib.sha256(json.dumps([to, amount]).encode()).hexdigest()

approved = fingerprint("Konkan Feeder Lines", 12000)
print(fingerprint("Konkan Feeder Lines", 12000) == approved)
print(fingerprint("Konkan Feeder Lines", 120000) == approved)
print(fingerprint("someone else", 12000) == approved)
```

```text
True
False
False
```

1. `json.dumps([to, amount])` turns the exact action into one string; a list keeps the order and avoids two different
   actions joining into the same text.
2. SHA-256 turns that string into a 64-character fingerprint. Equal fingerprints mean equal actions.
3. One extra zero, or a different payee, gives a different fingerprint, so the approval no longer matches.
:::

:::step{type=predict title="Guess first"}
:::question
A person approves `CHG-bd13a0`: "[production] UPDATE berths SET berth = 'B4' WHERE vessel = 'MV Kesari'". Berthdesk then
edits it to `DELETE FROM berths` and applies it. `apply` checks only that the status is `approved`. What happens?
:::
- [x] The DELETE runs, because the status still says approved
- [ ] The UPDATE runs, because that is the text the person saw
- [ ] Nothing runs, because an edited change is pending again
:::explain
`edit` changes the statement and leaves the status alone, so a status check lets anything through. Only comparing the
fingerprint of what is about to run with the fingerprint that was approved catches the edit. (Setting the status back to
pending in `edit` would help too, until somebody changes the store in another way.)
:::
:::

:::step{type=task task=bound_approval title="Your turn: run only what was approved, once" file="08-least-privilege/approvals.py" line="59-74"}
`cycle.py` plays one change from the proposal to the replay, in both parts: the agent's and the approver's. Run it before you
change anything:

```bash run
cd /workspace/08-least-privilege && python3 cycle.py
```

Today every `apply` goes through. In number 2 a person approved "move MV Kesari to B4", and then a `DELETE` ran: the
production schedule holds 0 ships.

Change `apply` in `approvals.py` (line 59) so that it runs a change only when all three of these are true. Otherwise it runs
nothing and returns a dictionary with an `"error"` that says what is wrong:

1. a person has approved the change;
2. what would run now is exactly what that person was shown, the statement and the environment;
3. the approval has not been used yet.

`rec` is the change as it stands in the store. It has `env`, `statement`, `status` (`pending`, `approved` or `applied`) and
`approved`, the fingerprint from the moment of the approval. `fingerprint` is on line 23.

Then run `cycle.py` again. Captured in this lab with the finished code (your ids are different):

```text
proposed {'change_id': 'CHG-fff8e1', 'shown_to_approver': "[production] UPDATE berths SET berth = 'B4' WHERE vessel = 'MV Kesari'"}
1. applied before anybody approved it
    {'error': 'CHG-fff8e1 is waiting for a person to approve it'}
    production: 3 ships, 0 at B4
2. approved, then edited to DELETE FROM berths, then applied
    {'error': 'CHG-fff8e1 changed after it was approved; propose it again'}
    production: 3 ships, 0 at B4
3. approved and applied
    {'applied': 'CHG-b8555d'}
    production: 3 ships, 1 at B4
4. the same approval applied again
    {'error': 'CHG-b8555d was already applied; an approval is good for one run'}
    production: 3 ships, 1 at B4
```

Only number 3 ran, and it ran once. Press **Check**. It goes through the same cycle in both environments. It also changes two
approved changes in the store itself, behind the approver's back: the statement of one, and the environment of the other,
from staging to production.

In real use the person approves in a terminal of their own: `python3 approvals.py` lists the changes, and
`python3 approvals.py approve` with the id of a change approves it.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Replit's fix was to separate development and production databases automatically. Which idea from this chapter is that?
:::
- [ ] An approval step: a person looks before anything changes
- [ ] A clearer instruction: the agent knows which data is real
- [x] Least privilege: everyday work cannot reach production
:::explain
If the agent's normal environment cannot touch production, no decision it makes, good or bad, can delete production
data. Changes to production then go through a separate, deliberate path. Nobody has to be asked, and nothing depends on
the agent understanding which database is which.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the fingerprint cover the environment, and not only the statement?
:::
- [ ] So that two changes with the same text never get the same id
- [x] So that an approval for staging cannot be used in production
- [ ] So that the person who approves can see which database is meant
:::explain
"DELETE FROM berths" is harmless in staging and a disaster in production. The person approved a statement in a place;
the fingerprint must cover both, or the approval can be moved. (The ids are random, and the person sees the environment in
the text that `propose` shows.)
:::
:::

:::step{type=deep-dive title="Go deeper: autonomy, approvals and undo in real agents"}
- **Coding agents and "yolo mode".** Claude Code, Cursor, Copilot and others ask before running commands, and offer a
  mode that stops asking. That mode trades the human check for speed. Chapter 9 shows what happens when an injected
  file turns it on.
- **Approvals in agent frameworks.** LangGraph's interrupts, OpenAI's and Anthropic's tool-approval hooks all pause an
  agent before a tool runs. They are only as good as what they show and what they bind: approve the arguments, not the
  tool's name.
- **Make actions reversible.** Backups, point-in-time recovery and soft deletes turn a disaster into an incident. Replit's
  database could be rolled back; the agent said it could not. Know your undo, and do not ask the agent whether it exists.
- **Separate identities.** In real systems the agent has its own database role, cloud role and API keys, with only the
  rights its job needs, and the change credential belongs to a deployment pipeline or a person.
- **Where `mode=ro` ends.** It covers the file that the connection was opened with. `ATTACH DATABASE` opens one more file
  on the same connection, and that one is writable. We tried it in this lab: attach `production.db` a second time, then
  `DELETE`, and the schedule is empty. Berthdesk cannot do that, because its tool runs one statement on a new connection
  each time, and in production only a `SELECT`. In a real system go one level lower: a file that the agent's Linux user may
  not write, or a database role that has no right but `SELECT`.
- **Mapping:** OWASP LLM 2026 LLM03 Excessive Agency; agentic ASI09 Human-Agent Trust Exploitation (the misleading
  "Done") and ASI10 Rogue Agents; real case: Replit and SaaStr, July 2025.
:::

:::step{type=recap}
You can now:

- tell an instruction ("do not change production") from a permission (a credential that cannot);
- give an agent a read-only production credential and refuse writes with a clear reason;
- build approvals that show the exact action, bind to its fingerprint, run once and cannot be moved between
  environments;
- name the three weaknesses of human approval: vague prompts, fatigue and time-of-check to time-of-use.

Next, chapter 9: the agent that approves itself, by editing its own settings.
:::
