# Claimdesk runbook

Claimdesk reads two-wheeler claim emails (up to Rs 50,000) and drafts "pay" or "refer" with reasons. An adjuster decides every
claim. Owner at Deccan Shield: the claims IT team (Priya). Business owner: the head of claims (Meera).

## Is it working?

    export OPENAI_BASE_URL=... OPENAI_API_KEY=...       # from the secrets store, never from this file
    export PILOT_LIMIT_RS=50000 PROMPT_VERSION=v3       # optional; these are the defaults
    python smoke.py; echo "exit code $?"                # 3 known claims; 0 means healthy

Exit code 2: a setting is missing or wrong, and the line that begins with "config:" names it.

## When the smoke test ends with 1

| What smoke.py prints | What it means | First step, and who |
|---|---|---|
| E-01: refer, above the pilot limit | the limit was lowered, and E-01 is a claim of Rs 12,500 | ask Meera whether she wanted it (claims IT); if yes, change the case in smoke.py, if no, set the limit back |
| unread, ... AuthenticationError | the key is wrong or no longer valid; no email is read, so every claim goes to an adjuster | get a new key from the secrets store and start again (claims IT) |
| crashed (OperationalError) | the policy database is not where CLAIMDESK_DB says | look at the path and at the nightly copy of the database (claims IT) |

## How urgent is it?

| | Example | What to do |
|---|---|---|
| Now | a draft says pay and should not, or private data is in the log | switch Claimdesk off, then look for the cause |
| Today | the model does not answer | nothing is lost: every claim goes to an adjuster. Tell the adjusters, then look |
| This week | the refer rate rises slowly | read 10 of the new emails |

## Switch it off, and on again

Start Claimdesk again with CLAIMDESK_OFF=1. From then on no email leaves, and every claim goes to an adjuster. Anybody in claims IT
may do this without asking. Tell Meera the same day. To switch it on, start it without CLAIMDESK_OFF and run the smoke test.

## When it is over

After everything in the row "Now", write half a page in the same week: what happened, how we noticed, how long it lasted, and what we
changed so that it cannot happen in the same way again. Name systems, not people. Add the email to data/golden.json, or a test to
test_claimdesk.py.

## Start a version, and go back to the one before

    docker run -d --name claimdesk --env-file claimdesk.env -v /srv/claimdesk:/data:ro -e CLAIMDESK_DB=/data/claimdesk.db \
        -p 127.0.0.1:8000:8000 claimdesk:1.1
    docker exec claimdesk python smoke.py

Going back is the same: docker rm -f claimdesk, then start claimdesk:1.0. Keep the last two versions on the server.

## Before changing the prompt, the model or the rules

1. The prompt is in extract.py. Change PROMPT_VERSION too: the label stands in every line of the log, so you can see which prompt
   answered.
2. python -m pytest -q     the rules, the repairs, the guard and the redaction, without a model
3. python evals.py         the 30 golden emails. The gate must pass: no field may fall
4. python smoke.py

## Alerts and who acts

| Alert (chapter 20) | Usually means | First step | Owner |
|---|---|---|---|
| p95 latency or errors up | the model provider is slow or down | check the provider's status page; drafts fall back to refer | claims IT |
| no-amount or refer rate up | the emails changed | read 10 recent emails; tell the head of claims | claims IT, then business |
| cost up | more traffic, or longer emails | compare tokens per call with last week | claims IT |

## Known limits

- Reads email text only; estimates in PDF attachments are not read (December finding).
- /triage asks nobody for a password. So only programs on Claimdesk's own server can reach it (127.0.0.1). The program that fetches
  the emails from the mail system runs there too.
- The log leaves out the header of an email, but a name inside the text can still stand in an excerpt.
- The phrase list for instructions is a tripwire; the pilot limit and the adjuster are the real protection.

## Decisions (newest first)

- Personal numbers and addresses are replaced before an email leaves (security review).
- Thefts always go to the investigation team (shadow week).
- Dates without a year: the prompt names the day the email arrived, and code corrects a year that is still wrong (failure
  analysis).
- The model reads, code decides (day-five demo).
- Pilot: two-wheelers, by email, up to Rs 50,000 (scoping, week one).
