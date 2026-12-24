:::step{type=story title="The thing on my roof"}
Citizens ask about rules: "Do we pay for the tanker?" "The thing on my roof overflows every night, is that your problem
or mine?" The answers are in the board's **rulebook**, and Harsh must answer from it, not from what a model believes
water boards usually do.

Plain RAG (retrieval-augmented generation, the LangChain course, chapter 19) searches once and answers from whatever came
back. Two things can go wrong. The search finds the wrong section, because the citizen's words ("the thing on my roof") are
not the rulebook's words ("roof tank"). And the model answers anyway, from text that does not contain the answer. **Agentic
RAG** adds judgement around the search: the model decides **whether** to search, a grader checks **what came back**, and a
question that found nothing useful is **rewritten** and searched again.

:::mission
Grade what the search found, and when it does not answer the question, rewrite the question once and search again.
:::
:::

:::step{type=history title="The reference interview"}
:::before{title="Searching the words people use"}
A library catalogue finds what you type. People rarely type what the catalogue calls things.
:::

Librarians solved this long before computers. In **1968** Robert S. Taylor described the talk at the library desk, the
**reference interview**: a reader's first question is rarely the real one, so the librarian asks, rephrases, searches, checks
what was found and searches again. In **2020** the paper that named **retrieval-augmented generation** (Lewis and others)
put a search in front of a model. In **2023** and **2024** two more papers, **Self-RAG** and **Corrective RAG**, added a
judge: is the text that was found any good, and if not, what now? That is the reference interview, done by a program.

:::solved
**Answers that come from the right page**, and an honest "I will ask a person" when no page has the answer.
:::

:::timeline
- **1968** The reference interview.
- **2020** Retrieval-augmented generation.
- **2023 to 2024** Self-RAG and Corrective RAG.
:::

A library desk in 1943. Readers brought their questions here, and the staff turned them into searches of the catalogue, and searched again when the first answer was not it.

:::photo{src="/lesson-images/langgraph/refdesk.webp" alt="A black and white photo from above of a long library desk, with men in hats standing at it and women librarians behind it among books and papers" credit="Pix Magazine Photographer" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Library_desk,_Reading_Room,_Mitchell_Building.jpg"}
The reading room desk of the State Library of New South Wales, 1943.
:::
:::

:::step{type=concept title="Search as a tool, then a grade" file="15-agentic-rag/rag.py" line="45-72"}
The rulebook has eight short sections, in the file `rulebook.py`. An `InMemoryVectorStore` keeps each section with its
embedding: a list of numbers for its meaning (the LangChain course, chapter 3). So a search finds the sections whose meaning
is closest to the question. `search_rules` is a **tool**. The model decides whether a message needs the rulebook at all:
"thank you" does not.

After a search, somebody has to look at what was found. Does it answer the question? Here a **routing function** does that,
with the help of the model. A routing function may call a model: it still only decides, and changes nothing.

The meter desk has one too. Citizens send in their readings as messages, and a bill needs an exact number:

```python
class Reading(BaseModel):
    clear: bool

def after_message(state: Meter) -> Literal["make_bill", "ask_for_photo"]:
    seen = model().with_structured_output(Reading).invoke(
        [SystemMessage("Does the message give one exact meter reading? Answer clear=true or false."),
         HumanMessage(state["text"])])
    return "make_bill" if seen.clear else "ask_for_photo"
```

We tried it on two messages. On the left is what the function returned:

```text
make_bill     The meter shows 9100 this morning.
ask_for_photo The meter shows about nine thousand, I think.
```

`grade_documents` in your file does the same job for a search, with two differences:

- The model judges a text **against a question**, so it needs both.
- The model's opinion is not the only thing that counts. When the rulebook has no answer, searching again and again will not
  find one. So one rewrite is allowed, and `rewrites` in the state counts it. After that `answer` runs in any case. Its
  instruction says: if the text does not answer the question, say that a person will be asked.
:::

:::step{type=task task=grade_documents title="Your turn: check what the search found" file="15-agentic-rag/rag.py" line="66-72"}
**The goal:** nobody answers from a text that does not contain the answer.

Finish `grade_documents(state)`. It runs after every search. `found`, the text that the search brought back, is ready for
you, and `question(state)` gives you the question.

- Ask the model with the instruction in `GRADE`. Its answer should have the shape of the class `Grade`: one field, `relevant`,
  true or false.
- Return the name of the next node:

| `relevant` | rewrites so far | go to |
|---|---|---|
| true | any number | `answer` |
| false | none yet | `rewrite_question` |
| false | one | `answer` |

Before the first rewrite, the state has no key `rewrites` at all. A missing count means none.

The usual slip: deciding by `relevant` alone. Then a question that the rulebook cannot answer goes round and round. We tried
it with a stand-in model that always says "not relevant" and a recursion limit of 40: it made 40 calls to the model before
LangGraph stopped it. With the counter, the same question needs 6.

Try your function on a rule that fits and on one that does not:

```bash run
cd /workspace/15-agentic-rag && python - <<'EOF'
from langchain.messages import HumanMessage, ToolMessage

from rag import grade_documents
from rulebook import RULES

question = HumanMessage("The thing on my roof overflows every night. Is that your problem or mine?")
for rule in (RULES[2], RULES[6]):
    found = ToolMessage(rule, tool_call_id="1")
    print(grade_documents({"messages": [question, found]}), "|", rule[:40])
print(grade_documents({"messages": [question, found], "rewrites": 1}), "| the same rule, after one rewrite")
EOF
```

```text
answer | Roof tanks: the tank on a building's roo
rewrite_question | New connections: an application costs Rs
answer | the same rule, after one rewrite
```

Press **Check**.
:::

:::step{type=concept title="Rewrite in the rulebook's words" file="15-agentic-rag/rag.py" line="75-85"}
A citizen describes a thing, and a rulebook names it. A model is good at turning the one into the other. At the desk for spare
parts, this node does it for a catalogue:

```python
NAME_IT = "Name the spare part in the words of a plumber's catalogue. Return only the name."

def name_the_part(state: Order) -> dict:
    part = model().invoke([SystemMessage(NAME_IT), HumanMessage(state["described"])]).content
    return {"part": part, "tries": state.get("tries", 0) + 1}
```

A citizen described "the small round rubber thing inside the tap that is worn out, so it drips". The node returned:

```text
{'part': 'Tap washer', 'tries': 1}
```

`rewrite_question` does this with the citizen's question, and it puts the result in another place: into the conversation, as
one more human message. Then `search_or_answer` runs again. The new question is now the latest one, so the model searches
for that.

This time the model **has to** search. The argument `tool_choice="search_rules"` in `search_or_answer` tells it to use this
tool now. We added it after a test. Without it, the model did not search again in one of five runs. The text of the first
search was still in the conversation, and it answered from that, although the grader had just refused it.

The citizen never sees the rewritten question. The node `answer` takes the **first** human message, which is what the citizen
asked, and the text of the last search as its only source.

:::diagram{name="lg-agentic-rag"}
The way of four questions through the graph. The bottled-water question needed a second search.
:::
:::

:::step{type=task task=rewrite_question title="Your turn: a better search" file="15-agentic-rag/rag.py" line="75-78"}
**The goal:** a search that found nothing useful gets one more chance, in words that a rulebook would use.

Finish `rewrite_question(state)`:

- Ask the model with the instruction in `REWRITE`. The text to rewrite is the question, `question(state)`.
- Add what the model wrote to the conversation, as a human message. The line that counts the rewrite is already there: keep
  it in the same update.

**It works when** the second search uses the new words, and there is no third search.

The usual slip: giving `HumanMessage` the model's whole answer instead of its text. We tried it: `ValidationError: 19
validation errors for HumanMessage`. The text is in `.content`.

Now ask something that the rulebook does not know:

```bash run
cd /workspace/15-agentic-rag && python main.py "I bought bottled water for three days during the cut. Will the board give that money back?"
```

You should see two searches with a line `[rewrite_question]` between them, and an answer that passes the question on to a
person.

Press **Check**.
:::

:::step{type=try title="Five questions, four paths"}
```bash run
cd /workspace/15-agentic-rag && python main.py "Our water has been off since Monday because of the burst main. Do we have to pay for a tanker?"
```

```text
> Our water has been off since Monday because of the burst main. Do we have to pay for a tanker?
  [search_or_answer] search: Who is responsible for providing or paying for tanker water during a supply outage caused by a burst water main?
  [retrieve] found: Tankers: when piped water has been off for more than 24 hours because of a board fault, the board sends a tanker free of charge. Ask the desk before 2...
  [answer] The rulebook only covers outages caused by a board fault, so I’ll ask a person at the desk whether it applies to a burst main.
```

One search, and the grader let the rule through. Now read the answer. The rule speaks of "a board fault" and does not say
whether a burst main is one. Harsh does not guess, he passes that point on to a person. He did so in all five of our runs.
So a "yes" from the grader means "this is the right rule", not "this rule answers everything".

```bash run
python main.py "The thing on my roof overflows every night. Is that your problem or mine?"
```

```text
> The thing on my roof overflows every night. Is that your problem or mine?
  [search_or_answer] search: responsibility for overflowing rooftop water tank or roof fixture, nighttime overflow, board versus property owner
  [retrieve] found: Roof tanks: the tank on a building's roof, its float valve and its overflow pipe belong to the owner. The board is responsible only up to and includin...
  [answer] The roof tank, its float valve, and its overflow pipe are the owner’s responsibility. A tank that overflows usually has a stuck float valve.
```

The model turned "the thing on my roof" into "rooftop water tank" by itself, already in its first search. The rule was found,
and no rewrite was needed.

```bash run
python main.py "I bought bottled water for three days during the cut. Will the board give that money back?"
```

```text
> I bought bottled water for three days during the cut. Will the board give that money back?
  [search_or_answer] search: Does the water board reimburse customers for bottled water purchased during a water service cut or outage?
  [retrieve] found: Tankers: when piped water has been off for more than 24 hours because of a board fault, the board sends a tanker free of charge. Ask the desk before 2...
  [rewrite_question] water board reimbursement for bottled water during water outage
  [search_or_answer] search: reimbursement or refund for bottled water purchased during water outage, customer expenses
  [retrieve] found: Tankers: when piped water has been off for more than 24 hours because of a board fault, the board sends a tanker free of charge. Ask the desk before 2...
  [answer] The rulebook does not say whether the board refunds bottled water costs. I will ask a person at the desk.
```

A search always finds something: the closest text, even when nothing is close. Here it was the rule about tankers. The grader
refused it, the question was rewritten and searched again, and the tanker rule came back. The rulebook has nothing about
bottled water. One rewrite was used up, so `answer` ran and said exactly that.

```bash run
python main.py "Hello, thank you for the help yesterday!"
```

```text
> Hello, thank you for the help yesterday!
  [search_or_answer] You’re welcome, glad I could help!
```

No search at all: the model saw that this message needs no rule.

And here is the question that Harsh could only answer with "I don't know" in chapter 14:

```bash run
python main.py "Can my children drink the brown tap water now?"
```

```text
> Can my children drink the brown tap water now?
  [search_or_answer] search: brown tap water safety drinking children current advisory discolored water
  [retrieve] found: Dirty water: brown, smelly or muddy water is tested within 4 hours. Do not drink it until the result; boil water for drinking, or use the tanker. || T...
  [answer] No, do not drink brown water until it has been tested. Boil water for drinking, or use the tanker.
```

Now the advice to boil the water does not come from the model. It comes from the board's rulebook, and you can point to the
line.
:::

:::step{type=predict title="Guess first"}
:::question
Without the `rewrites` limit, what would happen to the bottled-water question?
:::
- [x] It is rewritten and searched again until the recursion limit stops it
- [ ] It gets a good answer from the second or the third search, a few seconds later
- [ ] It is answered by the grader itself, because the grader has read the rule last
:::explain
When the answer is not in the documents, no rewrite will find it. The default recursion limit is 10,007 steps (chapter 3), and
here every round is three calls to the model. One more try, then an honest answer.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is `search_rules` a tool instead of a fixed first step?
:::
- [ ] A tool searches faster than a node, because the model calls it directly
- [x] The model can skip it when a message needs no rule, such as a thank-you
- [ ] A vector store can only be read by a tool, and never by an ordinary node
:::explain
A fixed search costs an embedding call for every message, and it puts a text that nobody needs in front of a simple reply.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which question does `answer` reply to after a rewrite?
:::
- [ ] The rewritten one, because it is the latest human message in the conversation
- [ ] Both, first the rewritten one and then the one that the citizen sent
- [x] The citizen's own question, with the text of the last search
:::explain
The rewrite is only for the search. The citizen should get an answer to what they asked.
:::
:::

:::step{type=deep-dive title="Go deeper: agentic RAG in practice"}
**Grade each document.** Here the grader judges the two sections together. Grading each one and keeping only the relevant
ones gives the answer less noise.

**Fall back to the web, or to a person.** Corrective RAG searches the web when the documents fail; for a water board,
a person at the desk is the right fallback.

**Give it a memory with care.** This graph answers one question per run. With a checkpointer, "the first human message"
would be the first question of the whole chat, and `answer` would reply to that one again and again. Then keep the citizen's
question in a key of its own.

**Measure it.** A golden set, a list of questions with the right section for each (the LangChain course, chapter 20), tells
you whether a change to the sections, the grader or the rewrite prompt helps.
:::

:::step{type=recap}
You can now:

- let a model decide when to search, with retrieval as a tool;
- grade search results before answering from them;
- rewrite a question in the documents' words, once, and search again;
- answer honestly when the documents do not have the answer.

Next, chapter 16: subgraphs, so each office can own its own graph.

:::photo{src="/lesson-images/langgraph/lg-15-notes.webp" alt="Handwritten notes titled Agentic RAG, search, check, and search again: the model decides whether to search the rulebook, a grader checks what came back, and a vague question is rewritten in the rulebook words and searched once more; the citizen question, search_rules as a tool, grade whether it answers, if not rewrite and search once more, then answer or ask a person; the thing on my roof found the roof tank rule; bottled water had no rule, so an honest answer; thank you needed no search; with no rewrite counter it took 27 calls until stopped" ai="true"}
One page of notes for this chapter. Its "27 calls" leaves out the calls of the grader. With them it is 40.
:::
:::
