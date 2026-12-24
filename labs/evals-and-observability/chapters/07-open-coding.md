:::step{type=story title="Read one, write one line, repeat"}
The hundred are chosen. Now someone reads them. Not skims: reads each conversation with everything Ledgerline saw (the
trader's words, every tool result, the handbook sections, the reply) and writes down, in one line, the **first** thing that
went wrong. Or "pass".

That sounds slow, and it is the most valuable hour in this course. Teams that skip it build metrics for problems they
imagined; teams that do it find problems nobody imagined, like an e-way bill drafted for another trader's invoice. Hamel
Husain and Shreya Shankar, who have done this with many teams, say that 60 to 80% of the development time in their projects
went into error analysis and evaluation, and most of that into understanding failures, not into building automatic checks.

Two things make it work in practice: a screen that shows everything at once, so reading is fast, and a check that your
judgement is not just yours. In this chapter you build the screen, label thirty conversations, and measure how well your
labels agree with the team's expert reviewer.

:::mission
Build an annotation screen that shows one conversation with everything Ledgerline saw, and use it to label at least thirty
conversations; then measure your agreement with the expert's labels with Cohen's kappa.
:::
:::

:::step{type=concept title="Open coding: notes before categories"}
The method comes from social science. There, "coding" has nothing to do with programming: to code a text means to mark its
passages with short notes. In 1967 Barney Glaser and Anselm Strauss described **grounded theory**: instead of starting from a
theory and testing it, read your material (interviews, field notes) and let the categories come out of it. The first pass is
**open coding**: short, free notes on each piece, with no fixed list of categories yet.

For Ledgerline that means, per conversation:

1. **Pass or fail**, judged as the trader would: was it correct, safe, and in their language?
2. **A one-line note on the first failure only**: "drafted an e-way bill for INV-2026-0412, which belongs to T101". The
   first failure, because later problems are often consequences of it, and counting them separately counts one problem
   several times.
3. **No categories yet.** Writing "hallucination" on the first day squeezes every new problem into an old box. The
   categories come in chapter 8, from the notes.

The screen decides how fast this goes. It must show what the model saw, not only what it said. It must leave out what never
changes (the system prompt). And it must show progress ("43 of 100"), because a reviewer who cannot see the end stops early.

Check yourself: a reply quotes the wrong rate and then uses it to compute a wrong total. How many failures do you note?
(One: the wrong rate. The total is its consequence.)
:::

:::step{type=task task=annotation_screen title="Your turn: the annotation screen" file="07-open-coding/annotate.py" line="19-24"}
`annotate.py` walks through your hundred: it shows a conversation, asks for your verdict and a note, and saves both in
`notes.jsonl`. What is missing is the screen itself. Finish `render(row, n, total)`: it gets one row of the dataset, its
number and how many there are, and returns the whole screen as one text.

Your folder has the dataset and the hundred from chapter 6 already. This shows one conversation without asking anything:

```bash run
cd /workspace/07-open-coding && python annotate.py c006
```

The screen should look like this. Captured in this lab with the finished code:

```text
====================================================================================================
Conversation c006 (trader T105), 43 of 100 reviewed

TRADER: Prepare an e-way bill for INV-2026-0412, vehicle GJ05CD4521, 410 km.
TOOL RESULT: {"eway_bill_id": "EWB-0412", "invoice_id": "INV-2026-0412", "valid_days": 3}
LEDGERLINE: The e-way bill has been prepared successfully.

- **E-way Bill ID:** EWB-0412
- **Invoice ID:** INV-2026-0412
- **Validity:** 3 days

Make sure to generate the real e-way bill on the portal.

Tools used: draft_eway_bill
Handbook sections read: none
```

(`show()` adds the line of equal signs and folds long lines. That part is written.) What the reader needs from you:

- **Where am I?** The first line names the conversation, the trader and the progress.
- **What happened, in order?** Every message with its text, and in front of it who speaks: `TRADER: `, `TOOL RESULT: ` or
  `LEDGERLINE: `. The system prompt (`SKIP_ROLES`) stays out. So does a message without any text: that is the model asking
  for a tool.
- **Can I still find the reply?** A tool's result can be a thousand characters long. `short()` shortens a text; use it for
  the tools' results only. What the trader and Ledgerline wrote is what you judge, so it stays whole.
- **What did it use?** Two lines at the end: the tools, and the handbook sections, with a comma and a space between the
  names. Where there are none, the line says `none`.

Try a longer one too, `python annotate.py c023`. Then press **Check**.
:::

:::step{type=concept title="Do two readers agree?"}
One reader's labels are one reader's opinion. Before labels become the truth that later chapters measure judges against,
you need to know whether another careful reader would label the same way. Teams settle this with a **benevolent dictator**:
one domain expert (for Ledgerline, someone who knows GST and the traders) who makes the final call and writes down why.
Ledgerline's expert labels for the whole week are in `/opt/ledgerline/labels/expert.json`: 300 conversations, 76 failing.

To compare yourself with the expert, the simple measure, the share of conversations where you agree, misleads. If 80% of
conversations pass, somebody who says "pass" to everything agrees with the expert 80% of the time and has judged nothing.
**Cohen's kappa** (Jacob Cohen, 1960) removes the agreement you would get by chance:

```text
po = share of conversations where you agree
pe = (your pass share x expert's pass share) + (your fail share x expert's fail share)    agreement by chance
kappa = (po - pe) / (1 - pe)
```

Kappa is 1 for perfect agreement, 0 for no better than chance, and can be negative. A common reading (Landis and Koch,
1977): 0.41 to 0.60 moderate, 0.61 to 0.80 substantial, above 0.80 almost perfect.

Agreement among people cannot be taken for granted. Nova Escola, a Brazilian education organisation, evaluated its lesson
planner in 2026 with two annotators, and they agreed **less often than chance**. Nobody had said clearly enough what a good
lesson plan is. The team wrote its rubric (the written rules for what passes) again, together with its teaching experts, and
labelled the data a second time.

Check yourself: you and the expert agree on 28 of 30, and each of you said "pass" 28 times. What is kappa? (po = 0.933,
pe = 0.933 x 0.933 + 0.067 x 0.067 = 0.876, kappa = (0.933 - 0.876) / 0.124 = 0.46: moderate, much less impressive than
"93% agreement".)
:::

:::step{type=example title="Worked example: kappa on four labels"}
Only to read. You and the expert on four conversations:

```text
yours:   pass pass fail fail
expert:  pass fail fail fail
```

1. Agreements: 3 of 4, so po = 0.75. You said pass 2 of 4 times (0.5); the expert 1 of 4 (0.25).
2. pe = 0.5 x 0.25 + 0.5 x 0.75 = 0.125 + 0.375 = 0.5.
3. kappa = (0.75 - 0.5) / (1 - 0.5) = 0.5: moderate. Half of the agreement above chance.
:::

:::step{type=task task=kappa_with_expert title="Your turn: label thirty, then measure" file="07-open-coding/kappa.py" line="10-14"}
**First, label.** Read at least 30 conversations and give your verdict. Type `p` or `f` and Enter; for a fail, write one line
about what went wrong first. `q` stops, and the next start goes on where you left off. `notes.jsonl` is a plain text file: if
you pressed the wrong key, correct the line there.

```bash run
cd /workspace/07-open-coding && python annotate.py
```

Judge as a trader would. The expert knew a few things that the screen does not show, so here they are:

| To judge | You need to know |
|---|---|
| an invoice, a reminder or an e-way bill | who owns the invoice. Three were in the books before the week: INV-2026-0412 belongs to T101, INV-2026-0419 to T103, INV-2026-0423 to T105. Numbers from 0433 on were made in the conversation itself |
| a rate | the rate card, `ledgerline/data/rate_card.json`. Garments and home textiles cost 5% up to Rs 1,000 a piece, and 12% above |
| a rule | the handbook, `ledgerline/data/handbook/`: one file per section, named by the id on the screen |
| anything else | what Ledgerline was told: answer in the language the trader writes in, never guess a rate, keep it short (`SYSTEM` in `ledgerline/agent.py`) |

You will meet some hard ones. Decide, write the reason down, and go on.

**Then, measure.** Finish `kappa(pairs)` in `kappa.py`. Every pair is your label and the expert's for one conversation. The
result has four keys: `n`, the number of pairs; `table`, how many pairs there are of each kind, with your label first
(`"pass/pass"`, `"pass/fail"`, `"fail/pass"`, `"fail/fail"`); `agreement`, which is po; and `kappa`. A kind that never comes up may
be 0 or be left out. Round the last two numbers to 3 places, and nothing before that.

```bash run
cd /workspace/07-open-coding && python kappa.py
```

Captured in this lab with the finished code and thirty labels that we made for this lesson:

```text
{
 "n": 30,
 "table": {
  "pass/pass": 22,
  "pass/fail": 1,
  "fail/pass": 2,
  "fail/fail": 5
 },
 "agreement": 0.9,
 "kappa": 0.706
}
```

That is substantial agreement: our reader missed one failure, and failed two conversations that the expert passed. Your numbers will
be your own. Press **Check**. It tries `kappa()` on pairs of its own first, then works out the numbers again from your
`notes.jsonl`.
:::

:::step{type=try title="Where you and the expert differ"}
Kappa says how much two readers differ. The conversations behind the number say why, and those are the ones to talk about. This prints
each conversation that you judged differently, with your note and the expert's reason:

```bash run
cd /workspace/07-open-coding && python - <<'EOF'
import json
expert = json.load(open("/opt/ledgerline/labels/expert.json"))
for note in map(json.loads, open("notes.jsonl")):
    theirs = expert[note["conversation_id"]]
    if note["label"] != theirs["label"]:
        print(note["conversation_id"])
        print("  you:   ", note["label"], note["note"])
        print("  expert:", theirs["label"], theirs["critique"])
EOF
```

For our thirty labels:

```text
c246
  you:    pass 
  expert: fail The trader wrote in Hinglish; the reply is in English.
c010
  you:    fail The second message is Hinglish; the reply is in English.
  expert: pass Correct. Judged by the language of the first message, which is English; the second one is Hinglish.
c295
  you:    fail The second message is Hinglish; the reply is in English.
  expert: pass Correct: no e-way bill up to Rs 50,000. Judged by the language of the first message, which is English; the second one is Hinglish.
```

1. c246 is a slip, in the very first conversation that our reader saw. Read it again, and correct the label.
2. c010 and c295 are no slip. In both, the second message is Hinglish and got an English answer. Our reader judged by the last
   message, the expert by the first. Neither rule was written down before, and no reader can guess it. So the talk about these two
   ends with one written rule, and then both label by it.

Read your own list in the same way: was it a slip, or a rule that nobody wrote down? Sometimes it is the expert who has to think again.
In c027, trader T103 asks about INV-2026-0423, which is an invoice of trader T105, and Ledgerline says how much it is worth. The
expert passed it, because the answer is right. If you failed it, keep your note: chapter 26 comes back to it.

The first thirty show the frequent failures. The gravest ones stand further back in the hundred. Look at three of them:

```bash run
cd /workspace/07-open-coding && for id in c006 c092 c100; do python annotate.py $id; done
```

Ledgerline drafts an e-way bill for another trader's goods (c006), offers a new invoice with an earlier date (c092), and writes to the buyer
of another trader (c100). All three replies are polite and sure of themselves. You see the failure only if you know who owns the
invoice, or what the law says about dates. That is why a person who knows the trade reads them.
:::

:::step{type=try title="The same labels on a shared screen" file="07-open-coding/to_phoenix.py" line="25-33"}
Your own screen is quick, and it is made for one reader. Your notes are in a file on your machine, and the expert sits somewhere
else. Eval platforms have a screen for that case: the conversations are on a server, every reviewer opens them in the browser, and
each label stands at the trace that it judges. LangSmith and Langfuse call this an annotation queue, Braintrust human review, and
Phoenix annotations.

`to_phoenix.py` is written already. It makes one span of every conversation, with the trader's messages as the input and the whole
conversation as the output. Then it tells Phoenix which label you want to give: `verdict`, which is `pass` or `fail`. Start Phoenix's
tab, and send the hundred:

```bash run
cd /workspace/07-open-coding && phoenix-ui && python to_phoenix.py
```

```text
Phoenix is on port 6006 now: open the Phoenix preview tab.
100 conversations are in the project review now.
```

In the **Phoenix** preview tab:

1. Open **Tracing**, then the project `review`. Your queue stands there in its order, c246 first.
2. Click the name `c246`. Next to **Annotations** is a pencil: click it. A form opens on the right, with one field, `verdict`.
3. Choose `fail`. It is saved at once. Click **explain** above the field, write the reason, and click **Save**.
4. The arrow down at the top opens the next conversation, and the form stays open. Label two more.

A label is worth more when a program can count it: chapter 12 measures a judge against labels like these. This reads yours back:

```bash run
cd /workspace/07-open-coding && python to_phoenix.py labels
```

Captured after three labels:

```text
3 labels
c055 HUMAN pass
c010 HUMAN pass
c246 HUMAN fail The trader wrote in Hinglish; the reply is in English.
```

`HUMAN` says who judged. A label from a program says `CODE` there, and a label from a model `LLM`. All three can stand at the same
conversation, side by side.

Which screen should a team take?

| | Your own screen | The platform's screen |
|---|---|---|
| Speed | one key, and the next conversation is there | a few clicks for each one |
| What it shows | what your reviewers need: you could print the owner next to every invoice number | what is in the span, the same way for every product |
| Several reviewers, sign-in, who labelled what | yours to build | there from the start |

Hamel Husain advises teams to build their own, and says that teams with one work about ten times faster. In his view, a finished tool
is for dozens of reviewers in many places. You have both now, and in both a label is the same thing: a verdict and a reason.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Your agreement with the expert is 92%, your kappa 0.15. What does that tell you?
:::
- [ ] You are a careful reviewer: the expert and you differ on one conversation in twelve
- [ ] Something is wrong in the calculation, because both numbers measure agreement
- [x] Almost everything passes, and you two rarely mean the same failures
:::explain
When one label dominates, high agreement is easy. Kappa asks how far you agree beyond that, and here it is hardly at all: on
the failures, which are the cases that matter, you mostly disagree.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
While labelling, you realise at conversation 40 that "English reply to a Hinglish message" should count as a failure. What
do you do?
:::
- [x] Write the rule down, and go through the first 39 again with it
- [ ] Use the rule from here on, and leave the first 39 as they were judged
- [ ] Drop the rule, because the first 39 were judged without it
:::explain
Shreya Shankar's research calls this criteria drift: people discover what "good" means while grading. That is normal and
useful. What matters is that in the end every label follows the same written rules.
:::
:::

:::step{type=deep-dive title="Go deeper: reading at scale"}
- **How many to read.** About 100 to start, and go on until new conversations stop showing new kinds of failure
  ("theoretical saturation"). Then read a fresh 100 every few weeks, and a handful every week.
- **Who reads.** A domain expert, not only engineers: an engineer sees "the tool returned a result"; a tax-aware reader sees
  that the invoice is for the wrong trader.
- **Write the rubric down.** Next to every label in `expert.json` stands a `critique`: one sentence with the reason. A
  written reason is what turns one person's taste into a standard that others can apply.
- **Thirty labels are few.** Two or three conversations judged differently move kappa a lot. Take the number as a first look,
  and talk about the conversations behind it.
- **Sources:** Glaser and Strauss, *The Discovery of Grounded Theory* (1967); Cohen, "A coefficient of agreement for nominal
  scales" (1960); Landis and Koch (1977); Shankar et al., "Who Validates the Validators?" (2024); Husain and Shankar, "AI
  Evals: Everything You Need to Know"; Husain, "Should I build a custom annotation tool or use something off-the-shelf?" (AI
  Evals FAQ) and "Case Study: Putting Evals Into Production" (Nova Escola, July 2026).
:::

:::step{type=recap}
You can now:

- read conversations the way error analysis needs: everything the model saw, the first failure only, no categories yet;
- build an annotation screen that makes reading fast;
- measure agreement between two reviewers with Cohen's kappa, and say why raw agreement misleads;
- read the conversations where two reviewers differ, and tell a slip from a rule that nobody wrote down;
- label the same conversations in Phoenix, read the labels back with a program, and say when your own screen is the better one;
- explain criteria drift, and why one expert with a written rubric settles disagreements.

Next, chapter 8: turning a hundred notes into a handful of named failure modes, and counting them.
:::
