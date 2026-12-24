:::step{type=story title="A confident wrong answer"}
In chapter 6 Navin told a member that the money for his onions comes "after the cooperative receives the buyer's payment".
Nobody had given it that rule, and it is false. In chapter 5 it sent a member home to look for a PAN card that the co-op
does not want, and forgot the cost estimate that it does want. In between, the same model was honest: it said that it did
not know the office hours. A help desk that sometimes invents the co-op's rules is worse than no help desk. A
farmer who believes it may sell a harvest in a hurry, or pick grapes too early after spraying.

This is called **hallucination**: the model states something false as if it were a fact. It is one of the most important
things to design around in any AI application. The model is not lying. It produces likely text (chapter 4), and a
likely-sounding answer is not the same as a true one. Two defences work together: **give the model the facts** (this is
called **grounding** an answer), and **give it permission to say "I don't know"**.

And since every answer has a price, this chapter also reads the bill: tokens in, tokens out, dollars.

Here is what is at stake. An invented answer about when these grapes may be picked after spraying is not a small mistake:
the co-op's rule is 10 days.

:::photo{src="/lesson-images/langchain/grapes-nashik.webp" alt="A bunch of dark grapes hanging among green vine leaves, with the low sun shining through" credit="Savitr1915" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AGrapes._Nasik.jpg"}
Grapes at a vineyard in Nashik.
:::
:::mission
Write an honest system prompt with the co-op's facts and an "I don't know" rule, then compute the cost of each answer
from its token usage.
:::
:::

:::step{type=history title="Fake cases and a chatbot's refund"}
:::before{title="Trusting fluent text"}
Fluent writing used to be a sign that someone knew what they were talking about. Language models broke that link.
:::

In **2023**, in the case **Mata v. Avianca** in New York, two lawyers filed a brief citing court decisions that did not
exist: ChatGPT had invented them, with names, dates and quotes. The judge fined them in June 2023. In **February 2024** a
Canadian tribunal ordered Air Canada to pay a passenger the refund that its website chatbot had wrongly promised under the
airline's bereavement-fare policy (**Moffatt v. Air Canada**). The airline had argued that the chatbot was responsible for
its own words, and lost. The lesson for every company: **your assistant's words are your words**.

:::solved
**Ground and permit.** Answer from facts that are given, and allow "I don't know". It does not make a model infallible,
but it turns most invented answers into honest ones.
:::

:::timeline
- **2023** Mata v. Avianca: invented court cases.
- **2024** Moffatt v. Air Canada: a chatbot's invented refund policy.
:::
:::

:::step{type=concept title="Facts in the prompt, and permission not to know" file="09-hallucinations/honest.py" line="5-21"}
The co-op's facts (`FACTS`) are a short card: office hours, today's **mandi** rates (the mandi is the wholesale market;
rates are per **quintal**, 100 kg), cold storage prices, loans, and the spraying rule. The honest prompt is three parts:

```text
<who Navin is: SYSTEM>
If the answer is not in the facts below, say "I don't know" and suggest calling the co-op office.
Never invent prices, dates or rules.

Facts:
<the facts card>
```

Why both? We measured it. Three questions, none of them answered on the card, each asked ten times with each prompt. The
table counts how often Navin said that it does not know:

| The prompt has | Today's garlic rate? | When do I get my money for my onions? | Which papers for a crop loan? |
|---|---|---|---|
| no facts (chapters 5 and 6) | 10 of 10 | **0 of 10** | **0 of 10** |
| the facts | 10 of 10 | 10 of 10 | **3 of 10** |
| the facts and permission | 10 of 10 | 10 of 10 | 10 of 10 |

- **No facts.** The garlic rate changes every day, and the model knows that it cannot know it. The other two sound like
  something every co-op does in the same way, so it writes down the usual way as if it were ours.
- **The facts alone** help a lot. The card shows the model what it has, and so also what it does not have. But the card has
  a line about crop loans, and seven times that was enough to go on: "Please bring your land records and identity proof."
  The co-op asks for no identity proof, and the cost estimate is missing again.
- **The facts and permission** gave thirty honest answers out of thirty.

Permission alone would not do either: Navin would then be honest and useless, because it would know no rate at all.

Pasting facts into the prompt works for one card. A whole rule book does not fit well, and would be paid for with every
question. Part 4 (retrieval) sends only the parts that matter.

**Building a long text.** Text in Python is joined with `+`. Here is a bus station's voice:

```python
WHO = "You are the voice of a bus station."
BUSES = "- Nashik 8:10\n- Pune 9:00\n"

text = (WHO + " When a bus is full, say \"sold out\". Don't"
        " guess.\n\nBuses today:\n" + BUSES)
print(text)
```

```text
You are the voice of a bus station. When a bus is full, say "sold out". Don't guess.

Buses today:
- Nashik 8:10
- Pune 9:00
```

- `+` puts nothing in between, so the space before `When` has to be in the text itself.
- `\"` is a quote mark **inside** the text. A bare `"` would end the text there.
- `\n` ends a line, and `\n\n` leaves one line empty.
- Two texts that stand next to each other inside round brackets become one. That is how a long sentence fits on two lines.
:::

:::step{type=task task=honest_prompt title="Your turn: the honest prompt" file="09-hallucinations/honest.py" line="19-21"}
`honest_prompt()` returns `SYSTEM` alone, so Navin still has no facts and no permission. Make it return one text with the
three parts of the honest prompt, in this order:

1. `SYSTEM`;
2. the instruction: both sentences from the step before;
3. an empty line, then `Facts:` on a line of its own, then everything in `FACTS`.

`ask(...)` below it already sends the result as the system message, so nothing else has to change.

The usual slips:

- No space between `SYSTEM` and the instruction, so two sentences run together: "...simple words.If the answer...".
- `FACTS` inside the quote marks. Then the model reads the word FACTS instead of the card.

You can look at your text before you press Check:

```bash run
cd /workspace/09-hallucinations && python -c 'from honest import honest_prompt; print(honest_prompt())'
```

Press **Check**.
:::

:::step{type=concept title="Reading the bill" file="09-hallucinations/honest.py" line="14-16"}
Every `AIMessage` tells you how many tokens it cost, in a dictionary called `usage_metadata`:

```python
reply.usage_metadata                   # {'input_tokens': 223, 'output_tokens': 16, 'total_tokens': 239, ...}
reply.usage_metadata["input_tokens"]   # 223
```

`output_tokens` is everything that the model wrote. For Navin that is the answer. For a model that thinks first, the hidden
notes are in it too (chapter 8), and they cost the same.

`gpt-6-luna` costs **$0.10 per million input tokens** and **$0.50 per million output tokens**: an output token
costs five times as much (OpenAI's list prices, December 2026). A large part of the reason: the question is read in one pass, but each
output token needs its own pass through the model (chapter 4). The two prices stand at the top of `honest.py`, so that a
new price needs one change. (If your file still says 0.15 and 0.60, you started this chapter with the earlier model.
Change the two numbers.)

The answer to "What is today's onion rate?" took 223 tokens in and 16 out:

| | Tokens | Price per million | Cost |
|---|---|---|---|
| Input | 223 | $0.10 | $0.0000223 |
| Output | 16 | $0.50 | $0.0000080 |
| **Answer** | | | **$0.0000303** |

Notice where the money goes. Three quarters of the bill is input, and more than half of that input is the facts card (131
tokens), which travels with every question. The facts make Navin honest, and they are also the largest part of its bill.

**A price per hundred, a price per million.** You know this sum from any market. The co-op's van takes a load to the
mandi, and the driver asks 2 rupees for every 100 kg of onions and 5 rupees for every 100 kg of grapes. For 800 kg of
onions and 300 kg of grapes:

```python
(800 * 2 + 300 * 5) / 100    # 31.0 rupees
800 * 2 + 300 * 5 / 100      # 1615.0: only the grapes were divided by 100
```

Python divides before it adds, so the brackets matter. With tokens it is the same sum: two amounts, two prices, and one
million instead of one hundred.
:::

:::step{type=task task=answer_cost title="Your turn: the cost of an answer" file="09-hallucinations/honest.py" line="29-31"}
`answer_cost(reply)` returns `0.0`. Make it return what this reply cost, in US dollars. The two token counts are in
`reply.usage_metadata`, and the two prices, `INPUT_PER_MILLION` and `OUTPUT_PER_MILLION`, stand at the top of the file.

| Tokens in | Tokens out | Must give |
|---|---|---|
| 1,000 | 200 | 0.0002 |
| 40,000 | 9,000 | 0.0085 |

The usual slips:

- Dividing only the output part by a million, as in the van's second sum.
- Rounding to cents. An answer costs so little that nothing is left. `main.py` rounds when it prints.

```bash run
cd /workspace/09-hallucinations && python main.py
```

Press **Check**.
:::

:::step{type=try title="Right, honest, and careful"}
A real run (your words will differ a little):

```text
$ python main.py
> What is today's onion rate?
Today's onion rate is Rs 1,850 per quintal.
  (223 in, 16 out, $0.000030)

> What is today's garlic rate?
I don't know today's garlic rate. Please call the co-op office to check.
  (223 in, 19 out, $0.000032)

> Can I harvest grapes 4 days after spraying?
No. Wait 10 days after spraying before harvesting grapes.
  (227 in, 15 out, $0.000030)
```

Three questions, three behaviours you want. The onion rate came from the facts. Garlic is not on the card, so Navin said
that it does not know, and named the office instead of a price. And the spraying question got the co-op's rule, applied to
the member's situation: 4 days are not 10.

The cost: about **$0.00003** an answer. If 1,000 members asked ten questions a day each, those 10,000 answers would cost
about $0.31 a day. That is cheap, but it grows with the facts card. With a card twice as long, every answer would cost
about 1.4 times as much, whatever the member asks. That is the cost argument for retrieval in Part 4.

Now the two questions that went wrong in chapters 5 and 6:

```bash run
cd /workspace/09-hallucinations && python -c 'from honest import ask; [print("-", ask(q).content) for q in ("When do I get my money after my onions are sold?", "Which papers do I need to bring for a crop loan?")]'
```

```text
- I don't know. Please call the co-op office to ask when onion sale payments are made.
- I don’t know which papers are needed. Please call the co-op office to check; it is open Monday to Saturday, 9:00 to 17:00.
```

No invented rule and no PAN card. The member still has to call, because neither answer is on the card. Both stand in the
co-op's rule book, and Navin learns to look things up there in Part 4.
:::

:::step{type=predict title="Guess first"}
:::question
The co-op changes the onion rate every morning. What must change for Navin to answer with today's rate?
:::
- [ ] The model: it must be trained again every morning
- [ ] Nothing: the model reads the day's market news
- [x] The facts card that travels with the question
:::explain
The model knows only what it was trained on, plus what you send. Facts in the prompt (or retrieved, Part 4) can change
at any time, and the very next answer uses them.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The facts are already in the prompt. Why add "say I don't know"?
:::
- [x] Without it, the model may still fill a gap in the facts with a guess
- [ ] Without it, the API refuses a prompt that has facts in it
- [ ] Without it, the model reads the facts but may not use them
:::explain
Facts give the model something to answer from. Permission makes "I don't know" an acceptable answer. In our test the facts
alone still left seven invented lists of loan papers out of ten.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Most of each answer's cost here comes from...
:::
- [ ] the output: an output token costs five times as much
- [x] the input, because the whole facts card travels with every question
- [ ] the HTTP request itself, which is charged per call
:::explain
223 tokens in against 16 out. An output token costs five times as much, but there is so much more input that it makes
about three quarters of the bill. The call itself costs nothing extra: OpenAI charges for tokens.
:::
:::

:::step{type=deep-dive title="Go deeper: hallucinations in practice"}
**It still happens.** Grounding and permission reduce invented answers; they do not remove them. Chapter 26 measures
how often Navin gets a set of known questions right.

**Citations.** Asking the model to say which fact it used makes answers checkable; Part 4 returns the source document
with each answer.

**Prompt caching.** Providers discount input tokens that repeat at the start of every request, like a long facts card.
That lowers exactly the cost this chapter found. OpenAI does it by itself, for prompts of at least 1,024 tokens. For
`gpt-6-luna`, a token that is read from the cache costs $0.01 per million instead of $0.10, and storing it there costs a
little more than reading it once ($0.125 per million). Navin's prompt has 223 tokens, so it is too short for this.
:::

:::step{type=recap}
You can now:

- explain hallucination, and why fluent answers are not evidence;
- ground answers in facts and permit "I don't know";
- read `usage_metadata` and turn tokens into dollars;
- see that the facts that make Navin honest are also the largest part of its cost.

That ends Part 2. Next, chapter 10: an agent built by hand, a model that can ask your Python code for help.

:::photo{src="/lesson-images/langchain/lc-09-notes.webp" alt="Handwritten notes about hallucinations and cost: A hallucination is a false answer stated as fact. Give the model the facts, and allow it to say I don't know. Asked about garlic, which was not on the card, Navin said I don't know. Our answers took about 224 tokens in and 13 to 20 out. With gpt-4o-mini that is about $0.00004 an answer. Here the facts card is most of the bill." ai="true"}
One page of notes for this chapter. (Its token counts and its price come from an earlier model. With `gpt-6-luna` an answer
costs about $0.00003.)
:::
:::
