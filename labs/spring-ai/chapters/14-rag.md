:::step{type=story title="Atlas reads the cards"}
Everything is ready. The exhibit cards are in the vector store, cut into good chunks, each knowing its file. Searching
by meaning works. One step is left: when a visitor asks a question, find the right chunks **and give them to the
model**, so it answers from the museum's own facts instead of its memory of the internet.

That pattern has a name you will hear in every AI team: **retrieval-augmented generation**, RAG. Retrieve, augment,
generate: find the relevant text, add it to the prompt, let the model write the answer. It is how assistants answer
from company handbooks, product manuals, legal archives and museum catalogues, without retraining the model.

A good exam to compare with is an open-book exam: nobody memorises the whole book; you learn to find the right page fast
and answer from it.

:::photo{src="/lesson-images/spring-ai/open-book.webp" alt="An open book held up in front of a blurred library shelf, its pages printed with text" credit="Shixart1985" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:An_open_book_is_placed_in_front_of_a_library_shelf.jpg"}
An open book: the answer is on the page, if you can find the page.
:::

:::mission
Make Atlas answer every question from the closest exhibit chunks, and return the cards it used as its sources.
:::
:::

:::step{type=history title="Why not just teach the model?"}
There are two main ways to give a model knowledge it does not have.

:::before{title="Training it in"}
**Fine-tuning** trains the model further on your own documents. It is slow and costly, has to be repeated whenever the
documents change, and the model still cannot tell you **where** a fact came from; it may also blend your facts with
what it already believed. For a museum whose show times change weekly, it would be out of date before it finished.
:::

In **2020**, a team at Facebook AI Research led by **Patrick Lewis** published "Retrieval-Augmented Generation for
Knowledge-Intensive NLP Tasks". Their idea: keep the knowledge **outside** the model, in a searchable index, and
retrieve the relevant passages at question time.

:::solved
**Knowledge you can update, check and cite.** Change a card, re-run the ETL, and the next answer uses the new fact.
Every answer can point to the passages it came from. The model brings language and reasoning; your documents bring the
facts. RAG became the most common way companies put language models to work on their own data.
:::
:::

:::step{type=concept title="What the advisor adds to your prompt"}
Spring AI does RAG with an advisor (chapter 9): **`QuestionAnswerAdvisor`**. Before each call, it searches the vector
store with the visitor's question, and adds the chunks it found to the user message, with instructions. This is the user message
that reached the model for the ticket question. We read it in the gateway's log (`lab requests --last`):

```text
How much is a ticket for a child?

Context information is below, surrounded by ---------------------

---------------------
A museum ticket costs 120 rupees for adults, and 60 rupees for children aged 5 to 15 and for students. Children under 5 enter free. Planetarium shows cost 80 rupees extra per person. School groups that book ahead visit free on Wednesdays.
---------------------

Given the context and provided history information and not prior knowledge,
reply to the user comment. If the answer is not in the context, inform
the user that you can't answer the question.
```

1. The question, unchanged.
2. The chunks that were found, between two lines of dashes. Here only one chunk was similar enough.
3. Instructions: answer from the context, not from what you know already, and say so when the answer is not there.

The system prompt (who Atlas is) travels along as always. It is not shown here.

:::diagram{name="ai-rag"}
The way of the ticket question: search, then ask, then answer.
:::

You give the advisor to the `ChatClient` with `defaultAdvisors(...)`, and it works for every call of that client. This one belongs to the
help desk of a bicycle shop, whose manuals are in a vector store:

```java
ChatClient helpDesk = builder
        .defaultAdvisors(QuestionAnswerAdvisor.builder(bicycleManuals).build())
        .build();
```

Left alone, the advisor takes the 4 closest chunks, however weak they are. To choose yourself, give the advisor's builder a
`searchRequest(...)`. It takes a `SearchRequest` like the ones you built in chapter 12, but without a `query`: the advisor puts in each
visitor's question by itself.

How many chunks, and how similar? Every chunk costs input tokens, so Atlas takes few. And you know the scores of its cards from
chapter 13: 0.35 keeps the right chunks and drops the others.
:::

:::step{type=task task=rag_answer title="Your turn: answer from the cards" file="14-rag/src/main/java/com/atlas/AskController.java" line="33"}
The pipeline of chapter 13 is already in `14-rag`: at every start, the 23 chunks go into the vector store. Now connect the store with
Atlas. In the constructor of `AskController`, give the `ChatClient` a `QuestionAnswerAdvisor`, so that for every question

- the **3** closest chunks travel to the model with the question;
- chunks with a similarity below **0.35** stay behind, even if fewer than 3 remain, or none.

Atlas's system prompt stays as it is.

The usual slips:

- Leaving out the threshold. Every question then gets three chunks, close or not, and the model is told to answer from them.
- Building the search request and forgetting to hand it to the advisor's builder. Nothing complains, and the advisor goes on with its
  own numbers.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/14-rag && mvn -q -o spring-boot:run
```

Wait for the line that starts with `ETL:`, then ask in Terminal 2:

```bash run
curl -sS -G localhost:8080/ask --data-urlencode "q=How much is a ticket for a child?"; echo
```

Press **Check**.
:::

:::step{type=try title="From I don't know to 60 rupees"}
In chapter 2 Atlas answered the ticket question honestly, and uselessly: "I'm not sure of the current ticket price. Please check with
the Deccan Science Museum for the latest details." Now it says:

```text
A child’s ticket costs 60 rupees for ages 5 to 15. Children under 5 enter free.
```

Right, complete, and from the museum's own card. (We asked six times. The words changed once, the price and the ages never did.)

What did it cost? The question of chapter 2 took 99 tokens in. This one took 210: about 50 for the chunk, and about 60 for the
advisor's instructions. With the 27 tokens of the answer, that is $0.000034. A right answer for three thousandths of a cent is a good
bargain.
:::

:::step{type=example title="Worked example: what was retrieved" file="14-rag/src/main/java/com/atlas/AskController.java" line="47"}
A visitor (or a curator checking Atlas) may ask: where did that come from? The advisor knows. It leaves the documents it found in
the **context** of the response, a map that travels along the advisor chain. The key is the constant
`QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`. You only have to end the chain with `chatClientResponse()` instead of `content()`.

This example asks one question, and prints the similarity and the title of each document that was found:

```java
ChatClientResponse response = chat.prompt()
        .user("Where is the pendulum?")
        .call()
        .chatClientResponse();
@SuppressWarnings("unchecked")
List<Document> found = (List<Document>) response.context().get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);
for (Document d : found) {
    System.out.println(d.getScore() + "  " + d.getMetadata().get("title"));
}
String text = response.chatResponse().getResult().getOutput().getText();
```

1. `chatClientResponse()` gives you both things: the model's response **and** the context of the advisors.
2. A context can hold anything, so Java wants to be told what this is: `(List<Document>)` is a cast. The compiler warns that it cannot
   check it. `@SuppressWarnings("unchecked")` says: we know.
3. The documents carry their metadata, `file` too. The splitter copied it to every chunk.
4. The last line is the long way to the text that `content()` gives you directly.
:::

:::step{type=task task=cite_sources title="Your turn: answers with sources" file="14-rag/src/main/java/com/atlas/AskController.java" line="48"}
Finish `GET /ask/sourced?q=...`. It returns a `SourcedAnswer`:

- `answer` is the model's text;
- `sources` are the files of the chunks that were found for this question, **each file once**;
- when no chunk was found, `sources` is an empty list.

The usual slips:

- The same file twice. One card often gives two chunks. A stream has a method that keeps each value once: `distinct()`.
- Two calls for one question: one with `content()` for the text, and one more for the documents. That costs double, and the second
  answer may differ from the first.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/14-rag && mvn -q -o spring-boot:run
```

Wait for the `ETL:` line, then ask in Terminal 2:

```bash run
curl -sS -G localhost:8080/ask/sourced --data-urlencode "q=What did India find on the Moon?" | jq .
```

Press **Check**.
:::

:::step{type=try title="Answers you can check"}
Three questions, with their sources:

```bash run
for q in "How long would the pendulum take to turn a full circle here in Pune?" "What did India find on the Moon?" "Do you have a T-rex?"; do echo "[$q]"; curl -sS -G localhost:8080/ask/sourced --data-urlencode "q=$q" | jq .; done
```

Ours (your words will differ):

```text
[How long would the pendulum take to turn a full circle here in Pune?]
{
  "answer": "Here in Pune, the pendulum takes about 75 hours to turn a full circle.",
  "sources": [
    "foucault-pendulum.md"
  ]
}
[What did India find on the Moon?]
{
  "answer": "India’s Pragyan rover confirmed sulphur in the Moon’s soil. It was carried by the Vikram lander, which landed near the Moon’s south pole.",
  "sources": [
    "chandrayaan-3.md",
    "mangalyaan.md"
  ]
}
[Do you have a T-rex?]
{
  "answer": "I can’t confirm whether we have a T. rex. The Life Gallery has a cast of a Rajasaurus skull, a meat-eating dinosaur from India.",
  "sources": [
    "rajasaurus.md"
  ]
}
```

**The pendulum.** "75 hours" is on the card, worked out for Pune: one turn of the Earth (23.93 hours) divided by the sine of Pune's
latitude (18.5 degrees) is 75.4 hours.

**The Moon.** Everything in the answer is on the card of Chandrayaan-3. But the list also names the card of Mangalyaan, the Mars mission.
Its chunk was similar enough to be found, so it was sent along. `sources` tells you which cards the model **received**, not which it
used. To check an answer, open the cards and read.

**The T-rex.** This answer is better than a plain "no". Atlas sees at most three chunks, never the whole list of exhibits, so it cannot
know what the museum does **not** have. It says that, and offers the dinosaur it knows.
:::

:::step{type=try title="Two honest failures"}
Now two questions that every visitor asks:

```bash run
for q in "Which exhibits do you have?" "When do you open?"; do echo "[$q]"; curl -sS -G localhost:8080/ask/sourced --data-urlencode "q=$q" | jq .; done
```

```text
[Which exhibits do you have?]
{
  "answer": "I don’t have a list of the museum’s exhibits in the information available, so I can’t say which ones are on display. I’m the museum’s guide, and I’m happy to help with a science question.\n",
  "sources": []
}
[When do you open?]
{
  "answer": "I’m sorry, I don’t have the museum’s opening hours. I’m the museum’s guide, so I can help with questions about the museum and science.",
  "sources": []
}
```

Both lists of sources are empty: nothing passed the threshold. The model got an empty context, with the instruction to say that it
cannot answer. It obeyed. The model did its work well. The **search** failed, for two different reasons:

- "Which exhibits do you have?" is a little close to every card and very close to none. Retrieval is for specific questions. A question
  about the whole collection needs another tool: a list of all exhibits, from a database or from a `@Tool` like those in chapter 7.
- "When do you open?" has its own chunk, and you saw its score in chapter 13: 0.33. The limit is 0.35. Atlas has the opening hours in its
  store, and does not find them.

Ask the second question in other words:

```bash run
curl -sS -G localhost:8080/ask/sourced --data-urlencode "q=When does the museum open?" | jq .
```

```text
{
  "answer": "The museum opens at 10:00, Tuesday through Sunday. It is closed on Mondays.",
  "sources": [
    "visitor-information.md"
  ]
}
```

Now the same chunk scores 0.47. A visitor says "you" and means the museum. An embedding model cannot know that.

A guide that knows its opening hours only when you ask in the right words is not ready for the lobby. How often does that happen, and
which change helps? In chapter 16 you will measure it instead of guessing.
:::

:::step{type=predict title="Guess first"}
:::question
A card changes: the child ticket now costs 70 rupees. What do you need to do for Atlas to answer correctly?
:::
- [ ] Train the model again, with the new price in its training texts
- [ ] Nothing: the advisor reads the card's file again for every question
- [x] Change the card, and run the ETL again
:::explain
The store then holds the new chunk, and the next answer is right. That is RAG's great strength: the knowledge lives in your documents,
not in the model. (Atlas runs its ETL at every start, so here a restart is enough.)
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `QuestionAnswerAdvisor` add to the request?
:::
- [ ] A new system prompt, which takes the place of your own
- [x] The chunks it found, and instructions to answer from them
- [ ] The whole vector store, so that the model can search in it by itself
:::explain
Your system prompt stays. The advisor adds to the user message: the context, a rule to answer from it, and a rule to say so when the
answer is not there.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why return sources with an answer?
:::
- [x] People can check the answer against the cards
- [ ] The model needs them to answer the next question of the visitor
- [ ] Without them the advisor would have to search for the same chunks twice
:::explain
Sources build trust, and they help you find faults. A wrong answer with its sources tells you where to look: was the card wrong, did the
search bring the wrong card, or did the model misread the right one?
:::
:::

:::step{type=deep-dive title="Go deeper: modular RAG"}
**`RetrievalAugmentationAdvisor`.** For more control, Spring AI's modular RAG advisor is built from parts you choose:

- a query transformer, which changes the question before the search (it can write "and on Sunday?" out as a full question, with the
  help of the conversation, or translate it);
- a document retriever (`VectorStoreDocumentRetriever`, with filters). You can write your own: `DocumentRetriever` is an interface with one
  method, `List<Document> retrieve(Query query)`, so the texts may also come from an SQL database or a search engine;
- a document joiner, which merges the results of several searches;
- a query augmenter, which writes the context into the prompt. `ContextualQueryAugmenter` also decides what happens when nothing was
  found: by default the model is told not to answer, and `allowEmptyContext(true)` lets it answer from what it knows.

**Hybrid search.** Combine semantic search with keyword search, so exact names, prices and codes are found too.

**One card only.** The metadata filter of chapter 13 works here, too, for a single question:
`.advisors(a -> a.param(QuestionAnswerAdvisor.FILTER_EXPRESSION, "file == 'rajasaurus.md'"))`. This parameter takes only text. So a file name
that comes from outside must first be found in your own list of cards.

**Re-ranking.** Retrieve more candidates than you need, then let a model read them and keep the best. Chapter 16 tries it and measures it.

**Memory and RAG together.** With session memory (chapter 6) as well, a follow-up like "and for adults?" needs the
conversation to make sense; a query-rewriting transformer turns it into "How much is a ticket for an adult?" before
searching.
:::

:::step{type=recap}
You can now:

- explain RAG (retrieve, augment, generate) and why it beats training knowledge into a model for changing facts;
- add `QuestionAnswerAdvisor` to a `ChatClient`, with `topK` and a threshold chosen from real scores;
- read the retrieved documents from `chatClientResponse()` and return answers with their sources;
- recognise the limits: broad questions, weak matches and follow-ups need more than plain retrieval.

That ends Part 3. Next, Part 4: beyond text, and production. Chapter 15 starts with pictures.

:::photo{src="/lesson-images/spring-ai/springai-14-notes.webp" alt="Sketchnote, What is RAG? (retrieval-augmented generation): First find the exhibit chunks that match the question, then let the model answer from those chunks, and name the cards. The flow: Visitor's question, Vector store search, Chunks + question, Model, Answer + sources. What we found: child ticket: 60 rupees, from the card; no T-rex: an honest no, and Rajasaurus instead; broad questions find nothing: use a tool; read answers against their sources." ai="true"}
One page of notes for this chapter. Its T-rex answer came from an older model; today's says that it cannot be sure.
:::
:::
