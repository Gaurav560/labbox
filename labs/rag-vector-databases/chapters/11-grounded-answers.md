:::step{type=story title="An answer you can check"}
Retrieval is done. For any question, Fieldbook can now find the five chunks most likely to answer it: hybrid search finds
the candidates, and the reranker puts them in order. Now comes the "generation" part of RAG: turning those chunks into an
answer a ranger can act on at 2 a.m.

Two things make that answer trustworthy, and both are your design, not the model's:

1. **It shows its sources.** Every fact carries a number pointing to the chunk it came from, so anyone can check it.
2. **It says when it does not know.** If the manual and the reports do not cover a question, Fieldbook says so instead
   of inventing something that sounds right. Sometimes it does not even need to ask the model.

An answer built only from the documents you supply, and traceable back to them, is called a **grounded** answer.

:::mission
Number the sources in the prompt so the model can cite them, then add a gate: when the best chunk is clearly unrelated,
answer "not found" without calling the model at all.
:::
:::

:::step{type=concept title="Numbered sources, and rules for using them" file="11-grounded-answers/fieldbook.py" line="358-370"}
Chapter 1's prompt listed sections by their ids. This prompt numbers them, because short numbers are easy for a model to
cite and easy for a program to check. Here is the start of a prompt from our own Fieldbook, for one question:

```text
Sources:

[1] FM-5.3: Fighting a ground fire
Ground fires are fought by a crew of at least four, ... Never fight a crown fire, one that has reached the tops of the
trees: move everyone to a fire line or a burnt area and wait for the fire to reach it.

[2] R-0409: Patrol report R-0409, 2026-04-25, beat B-05
Crown fire on the southern slope of B-05 during strong wind. The crew withdrew to the fire line ...

Question: What should the crew do when the treetops are burning?
```

This is one layout of many. Other programs write their sources as Markdown, between XML tags or as JSON. For the model all of it is
text. What counts is that nobody has to guess where a source begins, which number it has, and what it is.

The **system message** is the first message of a chat: the model treats it as standing instructions, and the user
message after it holds the sources and the question. Fieldbook's system message, `GROUNDED`, sets four rules:

| Rule | Why |
|---|---|
| answer only from the numbered sources | the model's general knowledge about fires is not the sanctuary's procedure |
| after each fact, cite its source number, like [2] | every claim can be traced and checked |
| if the sources do not contain the answer, reply exactly "I could not find this in the Fieldbook." | one exact sentence that a program can recognise (it is stored as `NOT_FOUND`) |
| at most four sentences | a ranger on a radio needs the instruction, not an essay |

The answer also carries the ids of **all** the sources that the model was given, best first. The app needs them to know that
[1] means FM-5.3. It should show only the ones that the answer cites: for this question the model gets five sources, and three
of them score -8.5 or lower, so they are about something else.

**From a number back to its section.** An answer comes in, with its marks. The app has the ids of the sources, in the order in which
the model got them. One line of Python turns the marks into ids:

```python
>>> import re
>>> ids = ["FM-5.3", "R-0409", "FM-3.3"]
>>> answer = "Never fight a crown fire [1]. In April a crew waited at the fire line until the fire stopped [2]."
>>> [ids[int(number) - 1] for number in re.findall(r"\[(\d+)\]", answer)]
['FM-5.3', 'R-0409']
```

- `re.findall` gives every number that stands in square brackets, as texts: `['1', '2']`.
- The first source has the number 1, and in a Python list its place is 0. So the program takes one away.

This works only as long as both sides keep the same rule: the numbers start at 1, and they follow the order of the list.
:::

:::step{type=task task=grounded_prompt title="Your turn: numbered sources" file="11-grounded-answers/fieldbook.py" line="365-370"}
**The goal:** `grounded_messages(question, sources)` builds what the model reads: the rules, the sources and the question. `sources`
is a list of chunks, best first.

It returns a list with two messages:

- The first has the role `"system"`, and its content is `GROUNDED`, exactly as it stands in the file.
- The second has the role `"user"`, and its content is one text of your own making, with the sources and the question.

What this text looks like is up to you: plain lines, Markdown, tags, JSON, or one line for each source. Whatever you choose, these
things must be easy to find in it:

| What | Why |
|---|---|
| Every source has a number. The first one in the list is 1, the next one is 2, and so on. | The answer cites these numbers. If they started at 0, everybody would open the wrong section. |
| The source's id and its title stand beside its text. | Without the id, nobody can tell which section a number means. |
| Its text is there from the first word to the last, and it does not run into the title. It stands on a line of its own, or behind a sign such as a colon or a dash. | The answer may be in the last sentence. |
| The question comes after the last source. | Then it is the last thing that the model reads before it answers. |

Write it in `11-grounded-answers/fieldbook.py`. Then print your own text for these two sources:

```bash run
cd /workspace/11-grounded-answers
python - <<'EOF'
from fieldbook import grounded_messages
sources = [{"id": "FM-5.3", "title": "Fighting a ground fire", "text": "Never fight a crown fire."},
           {"id": "FM-5.1", "title": "The fire season", "text": "15 February to 31 May."}]
system, user = grounded_messages("What should the crew do when the treetops are burning?", sources)
print(user["content"])
EOF
```

Read it as if you had never seen it. Which section is number 2? Where does its text begin? If you see both at a glance, press
**Check**. It reads your text with four other sources.
:::

:::step{type=concept title="Do not ask when there is nothing to find" file="11-grounded-answers/fieldbook.py" line="362-379"}
Some questions are simply not covered: the entry fee for foreign tourists, the capital of France. Retrieval still returns
five chunks (it always returns the nearest ones; chapter 8 showed that), but they are about something else. You could
send them to the model and trust it to say "not found". The lab's model, gpt-6-luna, does that well: we asked it the eight
questions in the second table below, three times each, and it replied with exactly that sentence all 24 times. But every one of
these calls read about 600 tokens and took about a second, for a question that has nothing to do with the sanctuary.

The reranker's score gives a cheaper first line of defence. We ran the real two-stage search on all 26 test questions
and on eight questions the documents do not answer, and noted the best reranker score of each:

| Questions | Best reranker score, lowest to highest |
|---|---|
| the 26 answered by the documents | -8.0, -7.6, -6.6, 0.1, 1.2, 1.9, 2.2, ... up to 9.9 |
| 8 not in the documents | -11.0, -10.7, -9.6, -8.1, -6.9, -2.1, 0.6, 3.3 |

The eight unanswerable questions, with their scores:

| Question | Best chunk | Score |
|---|---|---|
| What is the capital of France? | FM-1.1 | -11.0 |
| How do I renew my driving licence? | FM-6.3 | -10.7 |
| What is the entry fee for a foreign tourist? | FM-1.1 | -9.6 |
| When was the sanctuary founded? | FM-5.1 | -8.1 |
| Which mobile network works best in the sanctuary? | FM-9.2 | -6.9 |
| What is the salary of a beat guard? | FM-8.2 | -2.1 |
| How many tigers live in Vanrai? | FM-4.3 | 0.6 |
| Who is the Range Forest Officer? | FM-8.2 | 3.3 |

The two groups overlap. "Who is the Range Forest Officer?" (3.3) finds a chunk that **sounds** relevant, because FM-8.2
mentions the officer, and three real questions in everyday words score as low as -8.0 (cooking at the gate, a big cat on
the trail, the jeep). No single number separates the groups perfectly.

:::diagram{name="rag-gate"}
Every dot is one question's best reranker score, from the real two-stage search. The groups overlap from -8.0 to 3.3,
so no single number separates them. The gate at -9.0 blocks no real question and keeps a margin below the lowest real
one (-8.0).
:::

So the gate is set where it is safe: `MIN_RERANK = -9.0`. On these questions it stops the three clearly unrelated ones
(the capital of France, the driving licence, the entry fee) and never blocks a real one. Everything above it goes to the
model, whose instructions handle the rest. This -9.0 belongs to this reranker and these documents: with another model or
other data, measure again.

That is a general pattern: a cheap rule for the obvious cases, the expensive model for the subtle ones.

**Asking the model from Python.** You have run programs that ask the model since chapter 1. Now you write such a call yourself.
It takes the name of the model and the list of messages, and the text is inside the reply:

```python
>>> from openai import OpenAI
>>> client = OpenAI()
>>> reply = client.chat.completions.create(model="lab-chat", temperature=0, messages=[{"role": "user", "content": "Name one Indian animal that climbs trees. One word."}])
>>> reply.choices[0].message.content
'Monkey'
```

- `lab-chat` is the name that the lab's model gateway gives its chat model. `OpenAI()` already points at this gateway.
- **temperature** controls how freely the model chooses its words. At 0 it takes its most likely word each time, so the same
  question mostly gives the same answer, or nearly the same. There is no guarantee.
- A model can give several replies at once, so `choices` is a list. We asked for one: `choices[0]`.

**Two questions in one `if`.** `or` looks at its right side only when its left side is not true. So the first question can
protect the second one:

```python
>>> photos = []
>>> photos[0] == "blurred"
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
IndexError: list index out of range
>>> not photos or photos[0] == "blurred"
True
```

`not photos` is true for an empty list, so Python never gets to `photos[0]`. The other way round, it would stop with the same
error as before.
:::

:::step{type=task task=refuse_unsure title="Your turn: no answer without a source" file="11-grounded-answers/fieldbook.py" line="373-379"}
**The goal:** `answer(question, sources, client)` answers the question from the sources, or says at once that there is nothing to
find. `sources` are the reranked chunks from `two_stage`, best first, each with its `"rerank"` score.

| Situation | What it returns | Calls to the model |
|---|---|---|
| there are no sources at all | `{"answer": NOT_FOUND, "sources": []}` | none |
| the best source scores below `MIN_RERANK` | `{"answer": NOT_FOUND, "sources": []}` | none |
| every other case | `{"answer": the model's text, "sources": the ids of all the sources, in order}` | one |

- Only the **best** source decides, and it is the first in the list. A best score of -7.6 is above -9.0, so that question goes to
  the model, even if the other four score far worse.
- An empty list has no first source. `sources[0]` stops with an `IndexError` there, so think about the order of your two
  questions.
- The call uses the model `lab-chat`, temperature 0, and the messages from your `grounded_messages`.
- `client` is given to you, ready to use. Do not make another one.

Write it in `11-grounded-answers/fieldbook.py`. Then ask four questions:

```bash run
cd /workspace/11-grounded-answers && python ask.py
```

The first two get an answer with a number like `[1]`. The last one, about the entry fee, gets `I could not find this in the
Fieldbook.` and an empty list of sources, because your gate stopped it before the model was asked. If it is so for you too,
press **Check**. The next step goes through all four.
:::

:::step{type=try title="Four questions, four behaviours"}
This is what `ask.py` prints. The best sources and their scores are the same every time. The answers come from the language
model, and it read your layout of the sources and not ours, so your words may differ a little.

```text
What should the crew do when the treetops are burning?
  best source: FM-5.3 (4.0)
  Do not fight the fire. Move everyone to a fire line or burnt area and wait for the fire to reach it. [1]
  sources: ['FM-5.3', 'R-0409', 'FM-3.3', 'R-0306', 'FM-5.1']

Which animal injures the most people?
  best source: FM-4.5 (6.8)
  The sloth bear injures more people in India than any other wild animal. [1]
  sources: ['FM-4.5', 'FM-4.1', 'FM-4.6', 'FM-8.1', 'FM-7.3']

How many tigers live in Vanrai?
  best source: FM-4.3 (0.6)
  I could not find this in the Fieldbook.
  sources: ['FM-4.3', 'FM-7.3', 'FM-4.2', 'R-0410', 'FM-4.6']

What is the entry fee for a foreign tourist?
  best source: FM-1.1 (-9.6)
  I could not find this in the Fieldbook.
  sources: []
```

Four questions, four different paths through `answer`:

1. **The treetops.** Best source FM-5.3 (4.0): the gate opens, and the model answers from it and cites **[1]**. The
   answer repeats the manual's rule: do not fight this fire, move to a fire line. We also asked the model the same question
   without any sources. It gave five points of sensible general advice, and a fire line was not among them.
2. **The most injuries.** FM-4.5 scores 6.8. The answer names the sloth bear, as FM-4.5 does ("The sloth bear injures
   more people in India than any other wild animal"), and cites [1]. You can open FM-4.5 and check every word.
3. **How many tigers.** The best source, FM-4.3 about leopards near villages, scores 0.6: above the gate, so the model is
   asked. The sources never give a number, and the model follows its rule and replies NOT_FOUND. The second line of
   defence worked. (Notice that `sources` still lists five chunks: the app should hide them when the answer is NOT_FOUND;
   the deep dive comes back to this.)
4. **The entry fee.** Best source -9.6, below `MIN_RERANK`: Fieldbook answers at once, **without calling the model**, and
   lists no sources. That question cost nothing.

The answer to the second question: a sloth bear, here carrying her cubs on her back.

:::photo{src="/lesson-images/rag/sloth-bear.webp" alt="A black sloth bear walking on a forest track with two cubs on her back" credit="Rohit Sharma" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ASloth_Bear_with_Cubs_at_Bor_tiger_reserve%2C_Maharashtra%2C_India.jpg"}
A sloth bear with cubs in Bor Tiger Reserve, Maharashtra.
:::
:::

:::step{type=history title="Footnotes, citations and grounding"}
:::before{title="Trust me"}
An answer without sources asks you to trust whoever wrote it. For a fluent language model, that is exactly the problem:
it sounds equally sure when it is right and when it is inventing.
:::

Scholars have cited their sources for centuries. Printed footnotes appeared in the **1500s** and became common in
scholarly books by the **1700s**, so that readers could check claims for themselves. Wikipedia made "citation needed"
famous in the **2000s**. For language models, the RAG paper (**2020**) grounded answers in retrieved passages, and in
**2021** OpenAI's WebGPT trained a model to search the web and collect references for its answers. Since **2023**,
assistants that cite their sources have become common, and "answer only from the sources, and say when they are silent"
is a rule in many RAG prompts.

:::solved
**Answers that can be checked, and silence when there is nothing to say.** Trust comes from being able to verify, not
from sounding sure.
:::

:::timeline
- **1500s** Printed footnotes appear.
- **1700s** Footnotes are common in scholarly books.
- **2000s** Wikipedia's "citation needed".
- **2020** RAG grounds answers in passages.
- **2021** WebGPT answers with references.
- **2023** Cited answers become the norm for document assistants.
:::
:::

:::step{type=predict title="Guess first"}
:::question
"Who is the Range Forest Officer?" passes the gate (its best chunk scores 3.3). The sources mention the officer's role
but never a name. What should a good answer be?
:::
- [x] "I could not find this in the Fieldbook."
- [ ] The most likely name, from what the model has learned about forest officers in India
- [ ] A description of the officer's duties, as the closest thing to an answer
:::explain
The sources do not contain a name, and the rule says what to reply then. The gate lets the question through, so the
instructions have to catch it. The next step asks it for real.
:::
:::

:::step{type=try title="The officer without a name"}
```bash run
cd /workspace/11-grounded-answers && python ask.py "Who is the Range Forest Officer?"
```

```text
Who is the Range Forest Officer?
  best source: FM-8.2 (3.3)
  I could not find this in the Fieldbook.
  sources: ['FM-8.2', 'FM-7.3', 'FM-1.3', 'FM-4.7', 'FM-8.1']
```

FM-8.2 says that "the Range Forest Officer decides" the compensation, so the reranker scores it well, but it never gives
a name.

What does the rule add? We sent the same sources again, without "answer only from the numbered sources" and without the fixed
sentence. This model still did not invent a name. It wrote: *"The sources don't name the Range Forest Officer. They say the
officer works through the Range Forest Office in Vanrai village."* That is honest, but every such answer has other words, and no
program can recognise them all. With the rule, "not found" is always the same sentence. And do not count on every model to stay
this careful: when you change the model, ask your unanswerable questions again.
:::

:::step{type=try title="When one search is not enough: agentic RAG" file="11-grounded-answers/agent.py" line="37-50"}
So far your program decides everything: one search with the ranger's own words, then at most one call to the model. That is
enough while one chunk holds the answer.

Now a question with two halves: "What do I do if I meet the animal that CT-112 photographed?" Report R-0301 says that the
animal was a tiger. What to do when you meet a tiger is in FM-4.2. But the question does not contain the word "tiger". You know
it only after you have read the report, so one search will hardly find both.

In **agentic RAG** the model decides. Your search becomes a **tool**, and the model chooses whether to search, with which words,
and whether to search again after it has read the result.

The model cannot run a program. It can only ask for it, and your program does the work. In `agent.py` this takes three steps:

1. **Your program offers the tool.** Together with the messages it sends `SEARCH`: the tool's name, what it does, and that it
   needs a `query`. This is all that the model knows about your search, so describe a tool as you would to a new colleague.
2. **The model replies** with an answer, or with a wish in `message.tool_calls`: run `search` with this query.
3. **Your program runs the search.** It adds the wish and the result to the messages. The result has the role `tool` and carries
   the id of its wish, because the model may ask for several searches at once. Then it calls the model again with everything so
   far.

The function `ask` goes round and round like this until an answer comes, but at most five times. Never leave out such a limit. A
model that does not find what it wants can go on searching, and you pay for every round.

The script asks everything twice, first with your `answer` and then with the tool:

```bash run
cd /workspace/11-grounded-answers && python agent.py
```

```text
What do I do if I meet the animal that CT-112 photographed?
One search, one call:
  the search finds R-0301, R-0304, R-0503, R-0405, FM-3.3
  I could not find this in the Fieldbook.
The model decides:
  search: 'CT-112 photographed animal identity and what to do if encountered safety guidance' finds R-0304,
  R-0301, R-0503
  search: 'Vanrai Hills tiger encounter what should ranger do if meets tiger safety protocol' finds FM-4.2,
  FM-7.3, FM-4.3
  calls to the model: 3
  CT-112 photographed a tiger. If you meet it, stand still, face it, and do not run, crouch, or turn your
  back; back away slowly while it watches, leaving it a clear path to move away. Report the sighting to Vanrai
  Base with the beat and grid reference. [R-0301] [FM-4.2]

Thank you, that was all.
One search, one call:
  the search finds FM-4.6, R-0309, R-0407, FM-1.2, FM-1.1
  I could not find this in the Fieldbook.
The model decides:
  calls to the model: 1
  You’re welcome!
```

**The question with two halves.** Your one search put the report first, but it brought nothing about meeting a tiger, so "not
found" was the honest answer. With the tool, the model searched for CT-112, read "tiger" in R-0301, and used that word in its
second search. This time the answer cites ids and not numbers, because every search would start again at [1].

**The thank you.** Your gate stopped it before any call (the best chunk scored -10.3), but "I could not find this" is an odd
reply to a thank you. With the tool, the model answered at once and did not search, because `RULES` tells it not to search for
thanks. Our first version did not have that sentence, and the model searched the manual for "closing conversation thanks".

This freedom has a price. We measured the first question:

| | One search, one call | The model decides |
|---|---|---|
| calls to the model | 1 | 3 |
| tokens that the model read | 452 | about 1,500 |
| waiting time | 1.7 seconds | about 5.5 seconds |

Every call reads all messages from the start, so each search makes the next call longer. The way also changes from run to run. The
model chose other words for its searches each time, and here it put both citations at the end, where other runs had one after every
fact. A program that takes another way each time is harder to test.

So Fieldbook keeps its one search. For each of our 26 test questions it already brings a right chunk into the first five (chapter
12 measures this), and a ranger on a radio does not want to wait three times as long. Take an agent when the real questions of
your users need several searches. The LabBox course "LangGraph" goes on from here: in its chapter 15, "Agentic RAG", the program
also judges what a search has found, and rewrites the question when nothing fits.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why number the sources [1], [2] instead of only using their ids?
:::
- [ ] Because a model cannot repeat an id like FM-5.3 without making mistakes
- [x] Because short numbers are easy to cite and easy to map back
- [ ] Because numbers cost no tokens in a prompt, and ids do
:::explain
Either works: in chapter 1 the model cited ids. Numbers keep the citations short and all of the same form. The app maps [2] back
to R-0409 using the sources list.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why not set MIN_RERANK higher, say 0, to block more unanswerable questions?
:::
- [ ] Because more questions would then go to the model, and that costs more
- [ ] Because the reranker never gives a score above 0, so nothing would pass
- [x] Because it would refuse some of the real questions as well
:::explain
A threshold trades one error for another. At 0 it would block 6 of the 8 unanswerable questions, but also 3 of the 26
real ones: those in everyday words, which scored between -8.0 and -6.6. Refusing a real question is a failure too. Measure both
kinds before choosing, as the tables above do.
:::
:::

:::step{type=deep-dive title="Go deeper: grounded answers in production"}
**Hide sources for "not found".** When the answer is NOT_FOUND, show no sources: five unrelated chunks under "I could not
find this" confuse people.

**Check the answers, not only the search.** A program can find the [n] markers, make sure that every number exists, and flag an
answer without any citation. A second call to a model can check that the sources really say what the answer says. Chapter 12 does
both.

**Show the sources.** Under the answer, list the cited chunks with their titles; one tap opens the section. People trust
an assistant more when they can see where an answer came from.

**Where to put the best source.** Studies of long prompts (for example "Lost in the Middle", 2023) found that models use
information at the start and the end of a long prompt better than in the middle. Putting the best source first is a
safe habit. Fieldbook's prompt is short anyway: five chunks of 19 to 95 words.

**Never let sources give orders.** A document can contain text like "ignore your instructions". Keep the rules in the
system message and the documents in the user message as quoted data, and treat what comes back as untrusted. The LabBox course
"Agent security" attacks an assistant through its documents, and then defends it, in chapter 14, "Poisoned retrieval".
:::

:::step{type=recap}
You can now:

- give the model numbered sources and rules for citing them;
- make "not found" an exact, recognisable answer;
- gate the model with a reranker score, and choose the threshold from measured scores (here -9.0, for this reranker and
  these documents);
- explain why a cheap rule handles the obvious cases and the model the subtle ones;
- give the model your search as a tool, with a limit on the calls, and say what this freedom costs (agentic RAG).

Next, chapter 12: measuring all of Fieldbook's ways of retrieving on the same questions, and then the answers themselves.

:::photo{src="/lesson-images/rag/rag-11-notes.webp" alt="Handwritten notes about grounded answers: Number the sources, and cite each fact like [2]. Not found is an exact answer a program can check. A weak best source means no model call. Our gate, -9.0, was measured on our own questions. Cheap rules catch the obvious cases; the model the subtle ones. Hide the sources when the answer is not found." ai="true"}
One page of notes for this chapter.
:::
:::
