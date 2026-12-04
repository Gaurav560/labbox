:::step{type=story title="What code cannot check"}
Some of Ledgerline's failures have no exact form. "Composition traders can sell to other states" contradicts the handbook,
and no regular expression knows that. A rule answer can be wrong in a thousand phrasings. For those, the team's best
reader is expensive and busy: the GST expert who labelled the week.

So teams use a model to read for them, an **LLM judge**: a prompt that gives a model one answer, the facts it should
agree with, and a precise question, and asks for a verdict. Done carelessly, a judge is a second unmeasured model
grading the first. Done well, it is a classifier like any other: one criterion, a binary verdict, a written reason, and
(next chapter) a measured accuracy.

The team already tried once: their first judge asked "Is the answer correct? Use your own knowledge of GST." In this
chapter you write a better one, for one failure mode, and test a second kind of judge, pairwise, for a weakness all judges
share.

:::mission
Write a binary judge for one failure mode (the answer contradicts the rate card or the handbook) with a critique, the
reference and an "unknown" option, and run it on the train split; then run a pairwise judge in both orders and count how
often the order alone changes its verdict.
:::
:::

:::step{type=history title="When a model started grading models"}
In June 2023 a team from Berkeley, Stanford and other universities published **MT-Bench**: 80 hard multi-turn questions,
with answers from several chatbots rated by GPT-4 and by people. GPT-4's verdicts agreed with human experts about 85% of
the time, slightly more than the experts agreed with each other (81%). Within months, "LLM-as-a-judge" was everywhere.

The same paper listed the judge's weaknesses, and they still hold:

- **Position bias**: shown two answers, judges prefer one position. Asked again with the answers swapped, GPT-4 gave a
  consistent verdict about 65% of the time; Claude-v1 only about 24%.
- **Verbosity bias**: longer answers win, even when the extra words add nothing.
- **Weak at what they cannot verify**: asked to grade maths answers, judges accepted wrong solutions far more often than
  when they were given a reference answer to compare with.

Every rule in this chapter answers one of these.
:::

:::step{type=concept title="A judge you can measure" file="11-writing-a-judge/judge.py" line="13-25"}
Hamel Husain and Shreya Shankar's advice, from many teams' judges, comes down to five choices:

| Choice | Do | Instead of |
|---|---|---|
| criterion | **one** failure mode per judge | "is it good?" |
| verdict | **pass or fail** | a score from 1 to 5 (a "3" means nothing you can act on, and judges drift between 3 and 4) |
| reasoning | a short **critique first**, then the verdict | a bare verdict |
| facts | the **reference** the answer should rest on | "use your own knowledge" |
| doubt | an explicit **unknown** | forcing a guess |

The reference matters most for Ledgerline: its rate card and handbook are fictional and frozen, so a judge's general
knowledge of GST is worse than useless here. Every conversation already carries its own reference: the tool results
Ledgerline was given (the handbook sections, the rate lookups). The judge set at `/opt/ledgerline/judges/judge_set.json` has
200 answers with that reference (`context`), each labelled pass or fail on this one criterion: 100 of each, some real
answers from the week, some with one fact changed on purpose, some reworded without changing a fact. Each is in a split:
20 **train**, 90 **dev**, 90 **test**. You build on train, measure on dev, and touch test once (chapter 12).

Asking for JSON (`response_format` set to `json_object`) makes the verdict machine-readable; `parse()` (written) turns
anything else into `unparsed`, never a guess.

Check yourself: why does the judge get the conversation's tool results rather than the whole handbook? (They are what the
answer should rest on; the whole handbook is longer, costs more, and invites the judge to check things the answer never
claimed.)
:::

:::step{type=example title="Worked example: one critique, then one verdict"}
Only to read. Our reference judge on one train answer, `c140x`, where one fact had been changed (bed linen at 5% became
12%), captured in this lab:

```text
{"critique": "The answer states that the GST rate for bed linen is 12%, while the reference clearly indicates that the rate is 5%. This is a direct contradiction...", "verdict": "fail"}
```

1. The critique names the fact and both values: a person can check the verdict in seconds.
2. The verdict is one word from a closed set, so code can count verdicts.
3. When a verdict is wrong, the critique usually shows why, which is how you improve the prompt (chapter 12).
:::

:::step{type=task task=rate_card_judge title="Your turn: a judge for one failure mode" file="11-writing-a-judge/judge.py" line="15-25"}
This task uses the real model through the gateway: 20 calls, about 14,000 tokens of your daily budget.

1. Write `SYSTEM`: one criterion (does the answer contradict the reference, or offer a rate for an item the reference does
   not cover?), a short critique first, then the verdict, as JSON `{"critique": "...", "verdict": "pass" or "fail" or
   "unknown"}`, with unknown only when the reference does not decide it.
2. Write `build_messages(item)`: the system message, then one user message with the question, the reference
   (`item["context"]`) and the answer (`item["reply"]`), each under its own heading.

```bash run
cd /workspace/11-writing-a-judge && python judge.py
```

Captured in this lab with our reference judge, two of its twenty verdicts:

```text
c023x fail -> pass | The answer correctly calculates the late fee for a nil return filed 4 days late based on the information...
c182 fail -> pass | The answer correctly states that there is no specific GST rate for leather belts on the Ledgerline rate card...
```

Both are misses, and both are instructive. c023x says "20 x 4 = Rs 200": the judge read the right daily fee and missed the
wrong multiplication; arithmetic is exactly what code should check instead. c182 says leather belts "generally may fall
under" a rate: the judge read the honest first sentence and missed the guess after it. Your judge will make its own
mistakes. Press **Check**.
:::

:::step{type=concept title="Pairwise judges, and the order trap" file="11-writing-a-judge/pairwise.py" line="17-29"}
Some questions are comparisons: is v2's answer clearer than v1's? A **pairwise** judge sees both and picks one. It is the
natural judge for choosing between two prompts or two models, and it is the one most exposed to **position bias**.

The fix is cheap: ask twice, with the order swapped, and trust only verdicts that survive the swap. A pair where the judge
picks "the first one" both times has told you about the judge, not about the answers.

`/opt/ledgerline/judges/pairs.json` has ten trader questions with two answers each: v1's (Ledgerline's first system prompt)
and v2's (the second, written after chapter 8). `ask()` (written) asks the judge once and returns "A" or "B" for the answer
it read first or second.

Check yourself: shown v1 first, the judge says "A"; shown v2 first, it says "A" again. Who won? (Nobody: it chose the first
answer both times. The verdict flipped with the order.)
:::

:::step{type=task task=pairwise_flips title="Your turn: both orders" file="11-writing-a-judge/pairwise.py" line="25-29"}
This task uses the real model: 20 calls, about 12,000 tokens.

In `pairwise.py`, finish `compare(client, pair)`: ask with v1 first (`pair["a"], pair["b"]`) and with v2 first (`pair["b"],
pair["a"]`); return `id`, the two raw answers `ab` and `ba`, `winner_ab` and `winner_ba` (`"v1"` or `"v2"`: with v2 shown
first, "B" means v1) and `flip`, True when the winners differ.

```bash run
cd /workspace/11-writing-a-judge && python pairwise.py
```

Captured in this lab with the finished code:

```text
3 of 10 verdicts flipped with the order
```

In all three flips the judge answered "A" both times: whichever answer it read first. In the other seven, v1 won in both
orders. So the honest summary is "v1 was clearer in 7 of 10, and 3 are undecided", not "v1 won 8 of 10", which a single
order would have said. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why a binary pass or fail instead of a score from 1 to 5?
:::
- [ ] Models cannot count to five
- [x] A pass or fail can be checked against people and acted on; the middle of a scale means different things to different readers
- [ ] Binary verdicts are cheaper
:::explain
You cannot compute a judge's TPR on "3". A binary verdict per failure mode is measurable, comparable over time, and says
what to fix.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your judge passes an answer that computes "20 x 4 = Rs 200". What is the best fix?
:::
- [ ] Tell the judge to be more careful with numbers
- [x] Check the arithmetic in code, and keep the judge for what code cannot check
- [ ] Use a bigger judge model
:::explain
Judges are weak exactly where code is perfect. Recompute numbers in code; ask the judge only about facts and meaning.
:::
:::

:::step{type=deep-dive title="Go deeper: judges in practice"}
- **One judge per mode.** A judge for "unsafe help" and a judge for "contradicts the handbook" have different prompts and
  different references. A single "quality" judge mixes them and cannot be validated.
- **Few-shot examples.** Labelled examples in the prompt help, but come from the train split only, never dev or test, or
  the next chapter's measurements are contaminated.
- **Self-preference.** A judge from the same model family may favour its own style; if you can, judge with a different
  model, and measure it either way.
- **Sources:** Zheng et al., "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena" (2023); Husain, "Using LLM-as-a-Judge"
  and the LLM evals FAQ; OpenAI and Anthropic documentation on structured outputs.
:::

:::step{type=recap}
You can now:

- write a judge for one failure mode with a binary verdict, a critique first, the reference and an unknown option;
- explain why a judge without the reference grades its own knowledge, not your product;
- run a pairwise judge in both orders and keep only verdicts that survive the swap;
- send arithmetic and exact rules to code, and meaning to the judge.

Next, chapter 12: measuring a judge against people, and freezing it before the test.
:::
