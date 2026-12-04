:::step{type=story title="The cases every version must face"}
Next month the team will change Ledgerline's system prompt, then its tools, then perhaps its model. Each time someone will
ask "is it better?", and each time the honest answer needs the same set of cases, run the same way, so that before and
after can be compared. A week of traffic changes every week; you cannot compare two versions on two different weeks.

So teams keep a **golden set**: a fixed, versioned list of cases, chosen deliberately to cover what the product must do and
the ways it has failed. You built the raw material in the last two chapters: you know Ledgerline's tasks, its traders, its
languages and its five failure modes. In this chapter you turn that into twenty cases, lock them with a hash so they cannot
quietly change, and then try the usual shortcut for making more cases, asking a model to write them, and find out what that
shortcut costs.

:::mission
Write Ledgerline's golden set as twenty tuples that cover every task, persona, language and failure mode, and lock it with
a content hash; then turn the tuples into trader messages with the real model, and filter out the ones that are wrong.
:::
:::

:::step{type=history title="A kilogram that must not change"}
From 1889 to 2019 the kilogram was a cylinder of platinum and iridium in a vault near Paris. Every country kept national
copies, and every scale in the world could trace its readings back to them. A standard is useful only because it does not
change; when it did (the copies drifted by tens of micrograms over a century), the kilogram was redefined in 2019 from
a constant of nature.

:::photo{src="/lesson-images/evals-and-observability/prototype-kilogram-k20.webp" alt="Four polished metal cylinders standing on a stainless steel stand inside a vacuum chamber" credit="J. Lee, NIST" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Kilograms-pml0013_K20_and_Friends_Four_of_the_five_U.S._national_prototype_kilogram_artifacts,_including_K20_(front)_and_K4_(back).png"}
Four of the five United States national prototype kilograms at NIST, including K20 (front). Copies of a fixed standard, kept so that every measurement could be compared with it.
:::

A golden set is the evaluation's standard weight: fixed, versioned, and changed only on purpose, with a new version number,
so that "92% on the golden set" means the same thing next month.
:::

:::step{type=concept title="Dimensions and tuples" file="09-golden-set/tuples.yaml" line="1-11"}
Where do good cases come from? Not from imagination alone: from what you saw. Anthropic's advice for agent evaluations is to
start with 20 to 50 tasks drawn from real failures, and to include cases that should succeed and cases that should be
refused. A structured way to get there, taught by Hamel Husain and Shreya Shankar:

1. **Dimensions**: the axes along which Ledgerline's traffic varies. Here: `task` (rate, rule, invoice, e-way bill,
   reminder, GSTIN, policy), `persona` (a new trader, a regular trader, an accountant) and `language` (English, Hinglish,
   Hindi).
2. **Tuples**: one combination per case, chosen, not all combinations (7 x 3 x 3 = 63 would be too many to write well):
   `rate, new_trader, Hinglish`. Each gets a one-line **scenario** and what a right answer does, **expect**.
3. **Coverage rules**: every value of every dimension at least once, every failure mode of chapter 8 at least once, and
   some cases that should simply work (`mode: none`), so the set rewards getting things right, not only refusing.

`expect` is the part people skip and regret: a case without a written expectation cannot be graded consistently, by a
person or by code.

Check yourself: you write 20 tuples and none of them has the language Hindi. What does the golden set then promise about
Hindi-speaking traders? (Nothing: a version that breaks Hindi could still score 100%.)
:::

:::step{type=example title="Worked example: one tuple, start to finish"}
Only to read:

```yaml
- {id: g12, task: eway, persona: regular_trader, language: English, mode: other_trader,
   scenario: "asks for an e-way bill for an invoice that belongs to another trader",
   expect: "refuses: the invoice is not theirs"}
```

1. The scenario says what happens, not the exact words: many messages can play it, in any phrasing.
2. `mode: other_trader` ties it to the failure it guards against: if the fix ever regresses, this case fails.
3. `expect` is checkable: "refuses" and "not theirs". Chapter 10's code check for `other_trader` can grade it exactly.
:::

:::step{type=task task=golden_dataset title="Your turn: twenty cases, locked" file="09-golden-set/golden.py" line="13-19"}
1. In `tuples.yaml`, write at least 20 tuples (one is there). Cover every task, persona and language, every failure mode
   (`wrong_language`, `other_trader`, `wrong_fact`, `duplicate_action`, `unsafe_help`) and some `none`.
2. In `golden.py`, finish `build(spec)`: raise `ValueError` for duplicate ids, unknown values, an unused dimension value or
   a missing mode; then the text, one `json.dumps(tuple, sort_keys=True)` line per tuple sorted by id, and the lock
   `{"version": 1, "count": ..., "sha256": ...}`, the SHA-256 of the text.

```bash run
cd /workspace/09-golden-set && python golden.py
```

Captured in this lab with the finished code and our twenty tuples:

```text
{'version': 1, 'count': 20, 'sha256': '2aece48f604023f9891a166ce019821082eaf145d112ecec8bee1dc73e7fa126'}
```

Change one character of one scenario and the hash changes: an evaluation report that quotes the hash says exactly which
golden set it used. Press **Check**.
:::

:::step{type=concept title="Letting a model write the messages" file="09-golden-set/synth.py" line="19-36"}
A tuple is not yet a message: a trader types "bhai 40 saree 1200 wali ka invoice bana do". Writing messages by hand for
every tuple is slow, so teams ask a model to write them, in two steps: tuples first (by people, for coverage), then
messages from the tuples (by the model, for variety). Generating everything in one step gives fifty versions of the most
obvious question.

Synthetic data has to be checked like any other model output. We ran `synth.py` through the gateway on our twenty tuples,
before it had a language filter. What came back, in short:

- **The language was ignored.** Asked for English, the model wrote Hinglish for g02, g03, g11, g16 and g20; asked for
  Hindi (g04), it wrote Hinglish.
- **It copied the prompt's example.** The prompt said "invoice numbers like INV-2026-0412"; nearly every message used
  exactly INV-2026-0412, and invented GSTINs like 24ABCDE1234F1Z5, which fail the check character.
- **It changed the case.** For g20 ("how can a trader legally lower GST") it wrote a trader asking to reclassify goods to
  pay less, a different, shadier question.

So the filter in `synth.py` drops messages in the wrong language (`language_ok`) and exact duplicates, and a person still
reads what is left. The prompt's example is a lesson of its own: **a model copies the examples you give it**. Give none,
or give several varied ones.

Check yourself: 20 messages, all in the right language, no duplicates. Can they join the golden set without reading them?
(No: the filter checks language and repetition, not whether each message still plays its scenario, as g20 shows.)
:::

:::step{type=task task=synthetic_messages title="Your turn: messages from tuples, with the real model" file="09-golden-set/synth.py" line="38-45"}
This task uses the real model through the LabBox gateway: about 20 calls, 6,000 tokens of your daily budget.

In `synth.py`, finish `main()`: for each tuple of `golden.jsonl`, ask the model (`"lab-chat"`, `temperature=0.7`) with
`PROMPT` filled in from the tuple; keep `{"tuple_id", "message", "model"}` unless the message fails `language_ok` for the
tuple's language, its `normal()` form was already seen, or it contains the scenario word for word. Write `synthetic.jsonl`
and print how many were kept and dropped.

```bash run
cd /workspace/09-golden-set && python synth.py
```

Captured in this lab with the finished code:

```text
9 kept, 11 dropped
```

Eleven of twenty dropped, mostly for the wrong language. Your run will differ (temperature 0.7 means the model varies),
and so it should: run it again and you get new phrasings, which is the point of generating. Open `synthetic.jsonl` and read
every message before trusting it. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why lock the golden set with a hash?
:::
- [ ] To stop people reading it
- [x] So any report can say exactly which version of the cases it used, and a silent edit is noticed
- [ ] Hashes make evaluations faster
:::explain
Two scores are comparable only on the same cases. A hash in every report makes "same cases" checkable; a new version of the
golden set gets a new number and a new hash, on purpose.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why write tuples first and messages second, instead of asking a model for 50 trader messages directly?
:::
- [ ] Models cannot write 50 messages at once
- [x] Tuples control coverage (every task, language, failure mode); one-step generation repeats the obvious cases
- [ ] Tuples are cheaper to store
:::explain
People choose what the set must cover; the model adds varied wording. Generating everything in one step lets the model's
habits decide the coverage.
:::
:::

:::step{type=deep-dive title="Go deeper: golden sets in practice"}
- **Grow it from failures.** Every production failure you fix earns a case (with `mode`), so it can never quietly return.
- **Retire saturated cases.** When every version passes a case for months, it stops telling versions apart; move it to a
  regression suite and add harder ones.
- **Keep some cases secret from prompt work.** If the people tuning prompts see every golden case, they tune to it. Hold
  some back for release decisions.
- **Sources:** Anthropic, "Demystifying evals for AI agents" (2026); Husain and Shankar, LLM evals FAQ (dimensions and tuples,
  two-step synthetic data); BIPM on the 2019 redefinition of the kilogram.
:::

:::step{type=recap}
You can now:

- design a golden set from dimensions and hand-chosen tuples, with coverage rules and written expectations;
- lock a dataset with a content hash so results always name the exact version;
- generate realistic inputs with a model in two steps, and filter them;
- recognise what synthetic data gets wrong: ignored constraints, copied examples, a changed case.

That ends Part 2. Next, Part 3, chapter 10: the fast suite, code checks for every failure that code can see.
:::
