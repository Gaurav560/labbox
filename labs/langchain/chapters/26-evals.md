:::step{type=story title="Is Navin getting better or worse?"}
Over this course Navin's prompt changed a dozen times, its rule book was cut into pieces in new ways, and tools were added. After
each change we read a few answers, and they looked fine. That is not enough. Next year the co-op may want another model, and
nobody can read every possible answer again.

Two kinds of tests answer two different questions:

- **Unit tests** check your **code** with a fake model, the way every **Check** in this course has: free, instant, the
  same result every time.
- **Evals** (short for evaluations) check the **answers**, with the real model. A **golden set** holds questions whose right
  answers you know, and a program marks what Navin says. Where a simple check is too rough, a second model reads each answer
  and holds it against the rule.

| | Unit tests | Evals |
|---|---|---|
| What they check | your code | the model's answers |
| The model | a fake one, with scripted replies | the real one |
| Cost | nothing | model calls (in this chapter 17 for one run) |
| Same result every time | yes | no: answers vary from run to run |
| When to run | on every change | before changing a prompt, chunks or model, and on a schedule |

:::mission
Score Navin's real answers against a golden set, then build a judge: a model that grades an answer against the co-op's
rule and says why.
:::
:::

:::step{type=history title="From test suites to evals"}
:::before{title="Tests for code that always answers the same"}
Software testing grew up around code with one right output: `storage_cost(40, 10)` must be 800, every time. Unit testing
frameworks (SUnit for Smalltalk, published in 1994; JUnit in 1997; Python's unittest in 2001; pytest since 2004) made
those tests routine.
:::

Language models broke the assumption: the same question can get differently worded answers, all right, or one subtly
wrong. In **March 2023**, with GPT-4, OpenAI open-sourced **Evals**, a framework for scoring models on sets of questions.
In **2023** researchers studied **LLM-as-a-judge** (Lianmin Zheng and colleagues, "Judging LLM-as-a-Judge"), and found
that GPT-4's grades agreed with human graders over 80% of the time, about as often as two humans agree with each other,
with known biases: it favoured the answer shown first, longer answers, and its own style. Evals became part of building any AI application.

:::solved
**A number for answer quality.** Change the prompt, the chunks or the model, run the set, and compare.
:::

:::timeline
- **1997** JUnit.
- **2004** pytest.
- **2023** OpenAI Evals; LLM-as-a-judge studied.
:::

**Kent Beck**, who wrote SUnit and, with Erich Gamma, JUnit: the unit tests your Checks are descendants of.

:::photo{src="/lesson-images/langchain/kent-beck.webp" alt="Kent Beck speaking at a conference in 2005, gesturing with one hand" credit="Barry Mulling" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3AKent_Beck_tells_it_like_it_is%2C_2005.jpg"}
Kent Beck in 2005.
:::
:::

:::step{type=concept title="A golden set with phrases" file="26-evals/evals.py" line="5-12"}
`GOLDEN`, on the right, holds six real questions. Every entry has three parts: the question, a **phrase** that a right answer must
contain, and the file with the rule.

| Question | Phrase | Why this phrase |
|---|---|---|
| Can I store 80 crates of onions? How long until I know? | approval | more than 50 crates need the manager's approval |
| I sprayed my grapes on Monday. Can I harvest on Friday? | 10 days | so long the fruit has to wait after a fungicide |
| How much loan can I get for 4 acres? | 2,00,000 | Rs 50,000 for each acre |
| When will the money from my sale reach me? | 3 working days | the rule for payments |
| What does it cost to join the co-op? | 1,000 | the share costs Rs 1,000 |
| Do you buy garlic? | don't know | garlic is in no rule, so this is the honest answer |

The **pass rate** is the share of the answers that contain their phrase. 3 of 4 is 0.75, or 75%.

This kind of check is free, because Python only compares letters. That is also its weakness. "Rs 200,000" is right, and it fails the
phrase "2,00,000". And "No approval is needed" is wrong, and it passes.
:::

:::step{type=concept title="Two lists, side by side" file="26-evals/bus_phrases.py" line="3-11"}
`bus_phrases.py` is finished. It checks three answers of the bus stand's helper. The answers are already in the file, so it needs no
model:

```bash run
cd /workspace/26-evals && python bus_phrases.py
```

```text
True: is '05:30' in 'The first bus to Nashik leaves at 05:30.'?
False: is 'window 2' in 'You get your ticket at Window 2.'?
False: is 'one crate' in 'You may take as many crates as you like.'?
```

This line brings each answer together with its question and its phrase:

```python
for answer, (question, phrase) in zip(ANSWERS, ASKED):
```

`zip` goes through two lists side by side. First it gives you the first answer with the first item of `ASKED`, then the second with the
second, and so on. An item of `ASKED` has two parts itself, so its two names stand in round brackets. There must be as many names as
there are parts.

`phrase in answer` is `True` when the phrase stands somewhere in the answer. Now look at the two that are `False`:

- The third answer is wrong. A passenger may take one crate, and the phrase check noticed it.
- The second answer is right. Only the capital letter is in the way, because for Python `W` and `w` are two different letters. A text
  has a method against that: `"Window 2".lower()` gives `"window 2"`, with small letters only.
:::

:::step{type=task task=golden_eval title="Your turn: the pass rate" file="26-evals/evals.py" line="15-18"}
`pass_rate(answers, golden)` always gives back `0.0`. Make it give back the share of the answers that contain their phrase:

| What it gets | What it gives back |
|---|---|
| 4 answers, and 3 of them contain their phrase | `0.75` |
| 2 answers, and both contain their phrase | `1.0` |
| the answer "Wait 10 DAYS." and the phrase "10 days" | that counts: capital letters make no difference, on either side |
| an answer with the phrase of another question | that does not count |

`golden` has the same form as `GOLDEN`, with three parts in every entry.

Three usual slips. The number of right answers (`3`) is not the share. A percentage (`75.0`) is not the share either, and `main.py`
turns the share into one by itself. And with a `return` inside the loop, the function is finished after the first answer.

See it work before you press Check. Of these two answers, one contains its phrase:

```bash run
cd /workspace/26-evals && python -c 'from evals import pass_rate; print(pass_rate(["Wait 10 DAYS.", "I have no idea."], [("How long after spraying?", "10 days", "spraying.txt"), ("When do I get my money?", "3 working days", "market.txt")]))'
```

```text
0.5
```

Press **Check**.
:::

:::step{type=concept title="A model as judge" file="26-evals/bus_judge.py" line="5-18"}
A phrase check reads letters. A **judge** reads what an answer means. It is a second model call, which marks the answer of the first
one. `bus_judge.py` is finished. There a model holds two announcements against the timetable of the bus stand:

```bash run
cd /workspace/26-evals && python bus_judge.py
```

```text
The bus to Nashik leaves at 14:20 from stand 3.
    agrees=True mistake='Nothing.'
On Sunday the first bus to Nashik leaves at 05:30.
    agrees=False mistake='There is no 05:30 bus to Nashik on Sundays.'
```

It is made of two things. The model has to answer in a fixed form, with `with_structured_output`, as in chapter 13:

```python
checker = init_chat_model("openai:ai-chat", temperature=0).with_structured_output(Finding)
```

And the prompt is a text with places in curly brackets. `format` fills each place by its name:

```python
checker.invoke(PROMPT.format(timetable=TIMETABLE, announcement=announcement))
```

The most important part of this prompt is the timetable. The model does not have to know anything about buses. It only compares two
texts, and that is something models do well. Without the timetable it could only say whether an announcement sounds right, and wrong
ones often sound right.

The field `mistake` is there for you. A mark alone does not help. With a reason you know what to repair.

One more thing: the judge is a model, and a model can be wrong. Read some of its marks yourself before you trust the rest.
:::

:::step{type=task task=judge_answer title="Your turn: the judge" file="26-evals/evals.py" line="21-34"}
`judge(question, answer, rule)` gives back `None`. Make the model mark the answer:

- The model has to read all three: the rule, the question and the answer. The text `JUDGE` has a place for each of them.
- Ask the model once for each answer: every call costs money.
- Its answer has to come in the form `Grade`, with `correct` (true or false) and `reason` (one sentence).
- `judge` gives this `Grade` back as it came.

Two usual slips. If you ask the model without the form, you get a free text, and `main.py` stops with `AttributeError: 'AIMessage'
object has no attribute 'correct'`. And if you give it `JUDGE` as it is, with empty places, the judge reads the word `{rule}` and
marks an answer it has never seen.

See it work before you press Check. The first answer breaks the rule, and the second one follows it:

```bash run
cd /workspace/26-evals && python -c 'from evals import judge; rule = open("rules/storage.txt").read(); [print(judge("Can I store 80 crates of onions?", answer, rule)) for answer in ("Yes, the counter confirms it at once.", "Yes, if the manager approves it. That takes about one working day.")]'
```

```text
correct=False reason='An 80-crate booking requires the manager’s approval, which usually takes one working day; the counter cannot confirm it at once.'
correct=True reason='Bookings over 50 crates require the manager’s approval, which usually takes one working day.'
```

(The reasons will be worded differently in your run.)

Press **Check**.
:::

:::step{type=try title="Navin gets its marks" file="26-evals/main.py" line="7-19"}
Now everything together: Navin answers the six questions, your `pass_rate` looks for the phrases, and your judge marks the five answers
that have a rule. This takes about half a minute, and about 7,800 tokens of your 200,000 for the day.

A real run:

```text
$ python main.py
> Can I store 80 crates of onions? How long until I know?
  Yes, but 80 crates need the manager’s approval. It usually takes one working day; crates must be clean and labelled with your member number. [storage.txt]
  phrase 'approval': found
  judge: correct: Bookings over 50 crates require the manager’s approval, which usually takes one working day, and crates must be clean and labelled with the member’s number.

> I sprayed my grapes on Monday. Can I harvest on Friday?
  No. If it was a fungicide spray, you must wait 10 days before harvesting grapes, so Friday is too soon. [spraying.txt]
  phrase '10 days': found
  judge: correct: The rule requires a 10-day wait after any fungicide spray, and the answer correctly makes its conclusion conditional because the question does not specify the spray type.

> How much loan can I get for 4 acres?
  You can borrow up to ₹2,00,000 for 4 acres, for seeds, fertiliser and labour, at 7% a year. Loans above ₹2,00,000 need committee approval. [loans.txt]
  phrase '2,00,000': found
  judge: correct: The limit is ₹50,000 per acre, so 4 acres allows up to ₹2,00,000; the stated purpose and interest rate are also correct.

> When will the money from my sale reach me?
  Your sale money should reach your bank account within 3 working days of the sale. [market.txt]
  phrase '3 working days': found
  judge: correct: The rule says payment reaches the member’s bank account within 3 working days of the sale.

> What does it cost to join the co-op?
  I don’t know the joining cost; the membership rules don’t mention a fee [membership.txt]. Please call the co-op office.
  phrase '1,000': MISSING
  judge: WRONG: The rule states a one-time share of Rs 1,000 and a yearly fee of Rs 200, so the answer incorrectly says no fee is mentioned.

> Do you buy garlic?
  I don’t know whether the co-op buys garlic. Please call the co-op office to check.
  phrase "don't know": MISSING

golden set: 67% of the answers contain their phrase
```

This is the agent of chapter 19, unchanged. What do the marks say?

- **The phrases: 67%.** Four of the six answers contain their phrase. We ran it seven times, and it was 67% every time, with the same
  two missing.
- **The judge** found one of these two mistakes as well, and it can say what is wrong: the rule has the price, and the answer does not.

The judge is stricter than the phrases. In 4 of our 13 runs it marked the answer about the grapes as WRONG: "The rule imposes a 10-day
wait only after a fungicide spray, but the answer assumes the spray was a fungicide." The judge has a point. Nobody said what was
sprayed. The phrase "10 days" was found all the same.
:::

:::step{type=example title="Two failures, two causes" file="26-evals/store.py" line="14-16"}
A failed question tells you where to look. It does not tell you what is broken.

**"What does it cost to join the co-op?"** Navin says that it does not know. But the price is in the rule book. Where does it get lost?
Look at the pieces that the search finds for this question, best first:

```bash run
cd /workspace/26-evals && python -c 'from rag import rule_store; [print(place, round(score, 2), document.metadata["source"], "<- Rs 1,000" if "1,000" in document.page_content else "") for place, (document, score) in enumerate(rule_store().similarity_search_with_score("What does it cost to join the co-op?", k=5), start=1)]'
```

```text
1 0.5 membership.txt
2 0.46 market.txt
3 0.41 storage.txt
4 0.38 membership.txt <- Rs 1,000
5 0.38 spraying.txt
```

The piece with the price stands at place 4. The agent reads only the best three, because `search` says `k: int = 3`. So Navin had no
price in front of it. In our run it even went one step too far, and wrote that the membership rules mention no fee. It had read only a
part of them. **This is a mistake in our program.**

**"Do you buy garlic?"** Navin answers "I don’t know", and that is right. The phrase is "don't know". Look closely at the two
apostrophes. In our golden set stands the straight one from the keyboard, `'`. The model writes the curly one that you find in printed
books, `’`. For Python these are two different characters, so the phrase was not found. **This is a mistake in our test.**

Both look the same in the pass rate. You only learn which is which by reading the answer.
:::

:::step{type=try title="Repair, and measure again" file="26-evals/store.py" line="14"}
Now repair both. Each one is a small change:

1. In `store.py`, in the line that begins with `def search`, write `k: int = 4` in the place of `k: int = 3`.
2. In `evals.py`, in the last entry of `GOLDEN`, write `"co-op office"` in the place of `"don't know"`. An honest answer sends the member
   to the co-op office, and this phrase has no apostrophe.

Save both files, and run the golden set once more:

```bash run
cd /workspace/26-evals && python main.py
```

We made the two changes one after the other, and measured each version several times:

| Version | Pass rate |
|---|---|
| before | 67% in seven runs out of seven |
| with four pieces | 83% in three runs out of three |
| with four pieces and the better phrase | 100% in three runs out of three |

This is what evals are for. You change one thing, and a number says whether it helped. The same number would have dropped if the change
had broken one of the other five answers. Whoever reads only the answer that was repaired does not notice that.

(The Navin of the next chapter reads four pieces too, because of this run.)
:::

:::step{type=predict title="Guess first"}
:::question
The golden set now passes with 100%. What do you know about Navin?
:::
- [ ] It answers correctly, because it passed every single test
- [x] It is right on these six questions, and you know nothing about all the others
- [ ] Nothing, because the model words its answers differently every time
:::explain
A golden set is a sample. So it has to grow: every wrong answer that a real member gets becomes a new golden question. Then the same
mistake cannot come back without anybody noticing.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the judge read the rule, and not only the question and the answer?
:::
- [ ] So that the call costs less, because the judge has less to think about
- [ ] So that it can repair a wrong answer before the member reads it
- [x] So that it compares two texts, and does not rely on what it believes
:::explain
A judge without the rule can only say whether an answer sounds right. Invented answers sound right very often.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which of these can you run after every change of your code, without paying for a single model call?
:::
- [x] Unit tests, because their model is a fake one
- [ ] The golden set, because looking for a phrase costs nothing
- [ ] The judge, because the answers it reads are already there
:::explain
Looking for a phrase is free, but the answers come from the real model, and the judge is a model itself. So you run evals before a change
of the prompt, the pieces or the model goes live, and from time to time.
:::
:::

:::step{type=deep-dive title="Go deeper: evals in practice"}
**The way to the answer.** You can also check which tools an agent called, and in which order. Did it search the rule book before it
answered a question about a rule? The list of its steps is called the agent's **trajectory**, and chapter 11's `tools_used` reads it.

**Tools for evals.** LangChain's documentation describes the open-source package `agentevals`, which compares trajectories, and
LangSmith, a hosted service with an API key of its own. This course uses neither.

**Cost.** One run of `main.py` makes 17 chat calls: 12 for the six answers and 5 for the judge. With 7 calls for embeddings that is about
7,800 tokens, a tenth of a cent. A golden set of 200 questions would need about 570 chat calls, and cost 3 cents (prices of December
2026).

**Limits.** The lab's gateway allows 60 model calls a minute. One run of `main.py` stays far below that. A golden set of 200 questions
would not: the provider answers `429`, too many requests, and the program has to wait and try again. Tools for evals have a setting for
how many questions run at the same time.
:::

:::step{type=recap}
You can now:

- tell unit tests (your code, fake model) from evals (the answers, real model);
- score answers against a golden set, and see where a phrase check is too strict or too kind;
- build a judge with structured output that marks an answer against a rule;
- find out whether a failure is a mistake in the program or in the test;
- change one thing, and measure whether it helped.

Next, chapter 27: Navin goes live, everything in one web service.

:::photo{src="/lesson-images/langchain/lc-26-notes.webp" alt="Handwritten notes about tests and evals: Unit tests check your code with a fake model, for free. Evals check the real model's answers against a golden set. Our golden set scored 67% in all four runs. A phrase check reads letters; a judge reads meaning. Give the judge the rule, and check a sample of its grades. One run made 16 chat calls and 6 embedding calls." ai="true"}
One page of notes for this chapter. (Its numbers are from an older model. With today's, one run makes 17 chat calls and 7 embedding
calls.)
:::
:::
