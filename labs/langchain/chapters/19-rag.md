:::step{type=story title="Answers from the rule book"}
Everything is ready: the rule book is loaded, cut into pieces, embedded and searchable. Now Navin must use it: for a
question about the co-op's rules, find the right pieces and answer **from them**, saying which file the answer came
from, and admit it when nothing was found.

This is **retrieval-augmented generation** (RAG): find relevant pieces of text first, then let the model write its
answer from them. It is one of the most widely used patterns in AI applications. With an agent, it takes one new tool,
`search_rules`, and a system message that says when to use it.

It also takes care. At the end of this chapter Navin gives a wrong answer from the right rule book, and you will find out
why, piece by piece.

:::mission
Turn the vector search into a `search_rules` tool that returns pieces with their sources, then build Navin as a RAG
agent with it.
:::
:::

:::step{type=history title="Retrieval-augmented generation, 2020"}
:::before{title="Knowledge frozen in the weights"}
A model knows only what it was trained on, up to a date, and nothing about a co-op in Pimpalgaon. Teaching it new facts
meant training it again.
:::

In **2020** Patrick Lewis and colleagues at Facebook AI Research published **"Retrieval-Augmented Generation for
Knowledge-Intensive NLP Tasks"**: a model that first retrieved passages (with chapter 17's Dense Passage Retrieval) and
then generated its answer from them. It beat larger models that had to remember everything, and gave the pattern its
name. When chat models arrived, RAG with a vector store became the standard way to make them answer from an
organisation's own documents.

:::solved
**Fresh, private, checkable knowledge.** Change a rule file, re-index it, and the next answer uses the new rule; every
answer can name its source.
:::

:::timeline
- **2020** The RAG paper.
- **2023** RAG becomes the standard pattern for company assistants.
- **2024** Agentic RAG: the model decides when and what to search.
:::
:::

:::step{type=concept title="Two ways to do RAG"}
| | **2-step RAG** | **Agentic RAG** (this chapter) |
|---|---|---|
| Search happens | always, before the model is called | when the model calls the `search_rules` tool |
| The search query is | the member's question | whatever the model writes as the tool's argument |
| Good at | simple, predictable, one model call | mixing rules with other tools (rates, charges), several searches |
| Risk | searches even for "hello" | the model may not search, or search badly |

Agentic RAG gives the model more freedom, and therefore more ways to be wrong. You will see one of them after the tasks,
with the numbers.

:::diagram{name="lc-rag"}
A storage question, step by step, with the real scores. The third piece is only the heading "Cold storage". You will see soon
what that costs.
:::
:::

:::step{type=concept title="From search results to a text" file="19-rag/board.py" line="6-14"}
Chapter 18's `search` gives you a list of pairs, a Document and its score. A tool's result reaches the model as text. So
between the two, someone has to turn the pairs into a text that is easy to read. `board.py` is finished, and shows both
forms with three notices from the co-op's board:

```bash run
cd /workspace/19-rag && python board.py
```

```text
What search gives back:
[(Document(id='85b07eb6-4922-4652-8cb8-9d1257e1b7ce', metadata={'board': 'office'}, page_content='A tractor can be rented for Rs 900 a day.'), 0.6565696904394287), (Document(id='d91e8fed-c753-4808-98cf-5ff79f0ea70b', metadata={'board': 'office'}, page_content='A rented tractor must be back by 18:00.'), 0.6075320187349779)]
The same as a text:
- A tractor can be rented for Rs 900 a day. (board: office)
- A rented tractor must be back by 18:00. (board: office)
```

The first form is what Python prints for the list: ids, brackets and names of classes. The model would have to find the
sentence in there, and would pay for every bracket. The second form says the same, with what matters: the notice, and
where it hangs. This is the line that makes it:

```python
print("\n".join(f"- {document.page_content} (board: {document.metadata['board']})" for document, score in found))
```

From the inside to the outside: the loop takes each pair apart. The f-string writes one line for it, with the text of the
Document and one value from its metadata. `"\n".join(...)` puts a line break between the lines and gives you one text.
(`"\n\n"` would put an empty line between them.)

If the list is empty, `join` gives an empty text, `""`. A person would say "nothing found". A model that gets an empty text has
to guess what it means.
:::

:::step{type=task task=rules_tool title="Your turn: the search_rules tool" file="19-rag/rag.py" line="21-26"}
`search_rules(query)` gives back an empty text. Make it look into the rule book and return a text for the model.

`rule_store()`, a few lines above it, gives you the store with the 12 chunks. (It is built only once, on the first call:
`@cache` keeps the result of a function and hands it out again.) `search` is the one from chapter 18, with its threshold.

| The search finds | The tool gives back |
|---|---|
| some pieces | all of them, each behind its source: `[storage.txt] Crates must be clean ...`, with an empty line between two pieces |
| nothing | `No rule found for that question.` |

Two usual slips. Giving back the list itself: you saw above how that looks. And forgetting the second row: then the model
gets an empty text, and no hint that the rule book has no answer.

See it work before you press Check. This is what the model will read for one question:

```bash run
cd /workspace/19-rag && python -c 'from rag import search_rules; print(search_rules.invoke({"query": "Can I store 80 crates of onions? How long until I know?"}))'
```

```text
[storage.txt] Crates must be clean and labelled with the member's number. Onions are stored at 2 degrees, tomatoes at 10 degrees and
grapes at 0 degrees, each in its own chamber. Crates left more than 120 days are moved to the overflow store and
charged double.

[storage.txt] The co-op's cold store at Pimpalgaon keeps onions, tomatoes and grapes. The charge is Rs 2 per crate per day, paid
when the crates are taken out. Bookings of up to 50 crates are confirmed at the counter. Bookings of more than 50

[storage.txt] crates need the manager's approval, which usually takes one working day.
```

Press **Check**.
:::

:::step{type=task task=rag_agent title="Your turn: Navin as a RAG agent" file="19-rag/rag.py" line="29-31"}
`rag_agent()` gives back nothing. Make it build Navin and return it: the agent of chapter 11, still with the model
`openai:ai-chat`, with your `search_rules` as a **third** tool beside `mandi_price` and `storage_cost`, and with `SYSTEM` as
its instructions.

Read `SYSTEM` at the top of the file first. It asks for four new things: always search before you answer a question about
the rules, answer only from what the search returns, name the file in brackets, and say that you don't know if the search
finds nothing. The step after this one shows what they do.

The usual slip: leaving out `search_rules`. The model cannot call a tool that it was not given, and it answers from what
it learned about co-ops somewhere else.

See it work before you press Check. `main.py` asks three questions:

```bash run
cd /workspace/19-rag && python main.py
```

Press **Check**.
:::

:::step{type=try title="Three good answers, and one that is wrong"}
A real run (your words will differ):

```text
$ python main.py
> Can I store 80 crates of onions? How long until I know?
You can store onions, but 80 crates need the manager’s approval. It usually takes one working day; crates must be clean and labelled with your member number. [storage.txt]

> I sprayed my grapes on Monday. Can I harvest on Friday?
No. Grapes must wait 10 days after a fungicide spray, so Friday is too soon if Monday’s spray was a fungicide. [spraying.txt]

> Do you give loans for buying a tractor?
The co-op’s loan rules cover crop costs like seeds, fertiliser and labour, but do not mention tractor purchases. [loans.txt] Please call the co-op office to check.
```

All three are right, and you can check them: each names its file. More than 50 crates need the manager's approval, about one
working day. Grapes wait 10 days after a fungicide. And for the tractor Navin says what the rules cover and that they do
not mention tractors, instead of inventing a loan. We asked the first question 10 times, and all 10 answers were right.

Now ask for the same 80 crates in a **shorter** way:

```bash run
cd /workspace/19-rag && python -c 'from rag import rag_agent; print(rag_agent().invoke({"messages": [{"role": "user", "content": "Can I store 80 crates of onions?"}]})["messages"][-1].content)'
```

A real answer:

```text
Yes, the co-op stores onions. Keep crates clean and marked with your member number; bookings over 50 crates need special handling, so ask at the counter about your 80 crates. [storage.txt]
```

Run it a few times and look for two things, the **manager** and the **working day**. We asked 10 times. No answer had either of
them. Four of the ten sent the member to the counter, which is wrong, because the counter confirms only up to 50 crates. And
every one of them named `[storage.txt]`: a source shows where an answer comes from, not that it is right.

Nothing is wrong with the model here. Look at what it was given:

```bash run
cd /workspace/19-rag && python -c 'from rag import search_rules; print(search_rules.invoke({"query": "Can I store 80 crates of onions?"}))'
```

```text
[storage.txt] Crates must be clean and labelled with the member's number. Onions are stored at 2 degrees, tomatoes at 10 degrees and
grapes at 0 degrees, each in its own chamber. Crates left more than 120 days are moved to the overflow store and
charged double.

[storage.txt] The co-op's cold store at Pimpalgaon keeps onions, tomatoes and grapes. The charge is Rs 2 per crate per day, paid
when the crates are taken out. Bookings of up to 50 crates are confirmed at the counter. Bookings of more than 50

[storage.txt] Cold storage
```

There are chapter 17's two problems, working together:

1. The rule was cut in half. "Bookings of more than 50" is here, and it ends in the middle of the sentence. The other half,
   "crates need the manager's approval ...", is missing.
2. The heading "Cold storage" is a chunk of its own. It says nothing, but it scored 0.346. The missing half scored 0.341 and
   came fourth, and `search` gives back three. So two words without a rule took the place of the answer.

The longer question also asked "How long until I know?". That brought "one working day" into the best three, and the answer was
right. A member cannot know this. Chapter 20 measures how good the search is, and repairs the chunks.
:::

:::step{type=try title="The model decides whether to look"}
The other risk of agentic RAG is that the model does not search at all. So we counted. In the runs for this chapter it
searched every time when a question was clearly about the rules. Then we asked something that is only half about them:

```bash run
cd /workspace/19-rag && python -c 'from rag import rag_agent; [print(type(m).__name__, "|", getattr(m, "tool_calls", None) or m.content[:300]) for m in rag_agent().invoke({"messages": [{"role": "user", "content": "What is a 7/12 land record?"}]})["messages"]]'
```

A real run:

```text
HumanMessage | What is a 7/12 land record?
AIMessage | [{'name': 'search_rules', 'args': {'query': 'What is a 7/12 land record?'}, 'id': 'call_8j6l58YrOYqAjdLjQo9wfKSx', 'type': 'tool_call'}]
ToolMessage | [loans.txt] To apply, bring the 7/12 land record, the member's passbook and an estimate of the season's costs to the office. Loans
above Rs 2,00,000 are approved by the committee, which meets on the first Monday of each month. A member with an unpaid
loan from an earlier season cannot take a new one
AIMessage | The rules mention a 7/12 land record as a document used for loans and membership, but don’t explain what it is. Please call the co-op office for details. [loans.txt] [membership.txt]
```

And another run of the same line, a moment later:

```text
HumanMessage | What is a 7/12 land record?
AIMessage | A 7/12 land record is a village document that shows land details, such as the owner, area, crops, and land rights.
```

The first time the model searched, and said honestly that the rules mention this record but do not explain it. The second time it
did **not** search. It explained the record from what it had learned in training. We asked 20 times: 11 runs searched, 9
did not. The explanations were good. But they are not the co-op's words, they name no file, and nobody at the co-op has
checked them.

So an agent with a rule book can still answer without it. Three things keep that in check:

- **The system message** says when to search. The firmer and clearer the sentence, the better: `SYSTEM` lists the topics and
  says "always". (An older model needed this badly. With a softer sentence it answered "I don't know the rules about storing
  crates", without having looked.)
- **The description of the tool** says what a good query is: "the member's whole question, in full, not a single keyword".
  With that sentence the model sent our question word for word in 10 of 10 runs. (The older model once searched for the
  single word "storage", and found the heading.)
- **2-step RAG.** If every answer must come from the documents, do not leave the choice to the model: search first, always.

And when you change the model, count again: these two models behaved differently on the first two points.
:::

:::step{type=predict title="Guess first"}
:::question
The rule about 80 crates stands in the rule book, and the short question still got a wrong answer. Which part failed?
:::
- [x] The search: half of the rule never reached the model
- [ ] The model: it had the whole rule and did not read it with care
- [ ] The threshold: the missing half scored less than 0.3
:::explain
The missing half scored 0.341, above the threshold, but three other chunks scored more. A model can only be as right as
what it is given. Many RAG mistakes start with loading, cutting and searching.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `search_rules` put `[storage.txt]` in front of each piece?
:::
- [ ] The vector store finds a piece faster when it knows the file
- [x] The model can name its source, and a person can check it
- [ ] An agent refuses the result of a tool that has no source
:::explain
A source turns "trust me" into "look at storage.txt". It does not prove that the answer is right, as the short question
showed, but it tells you where to look.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In agentic RAG, who writes the search query?
:::
- [ ] The member: the question always goes to the search as it is
- [ ] LangChain: it picks the most important words of the question
- [x] The model: the query is the argument that it writes into its tool call
:::explain
That is the strength of agentic RAG, and its risk. The description of the tool guides the model, and here it made the model
send the whole question.
:::
:::

:::step{type=deep-dive title="Go deeper: RAG in production"}
**2-step RAG with middleware.** If every question needs the rules, search before the model is called, always, and add
the pieces to the prompt. Chapter 23's middleware can do exactly that.

**Citations you can check.** Return the sources as data (the `ToolMessage` content, or structured output with a
`sources` field), not only in the text, so an app can link to the rule.

**Freshness.** When a rule changes, take only that file's chunks out of the store and put the new ones in (chapter 18 shows how),
and test the answers again.
:::

:::step{type=recap}
You can now:

- explain RAG, and the difference between 2-step and agentic RAG;
- build a retrieval tool that returns pieces with their sources;
- build a RAG agent that answers from the rule book and cites it;
- find out why a RAG answer is wrong: look at the pieces the model was given;
- say what decides whether an agent searches at all, and why you count again after a change of model.

Next, chapter 20: measuring retrieval, and fixing what this chapter found.

:::photo{src="/lesson-images/langchain/lc-19-notes.webp" alt="Handwritten notes about RAG: RAG means: find the relevant pieces, then answer from them. In agentic RAG the model decides when and what to search. Tell it to always search first, and to send the whole question. Each piece carries its source, so the answer can name the file. An answer from half a rule was still wrong. Models can get dates wrong: compute them in code." ai="true"}
One page of notes for this chapter. (The advice about dates is from an earlier model, which counted days wrong here. Today's
model did not, in our runs. Computing dates in code is still the safe way.)
:::
:::
