:::step{type=story title="The museum Atlas does not know"}
Atlas can now hold a conversation, look up opening hours and book seats. Yet ask it about the museum's own exhibits. We asked
the Atlas of chapter 2 "Which exhibit shows that the Earth spins?":

```text
I’m not sure which exhibit at the Deccan Science Museum shows that. I’m the museum’s guide, so please ask museum staff to point you to it.
```

That is honest, and a strange answer from a guide. The model has never read the museum's exhibit cards, so it cannot know. (The
older model of this course invented exhibits instead. That was worse.)

The museum has twelve exhibit cards, and will have hundreds. You cannot paste all of them into every prompt: too many
tokens, too slow, too expensive (chapter 3). What Atlas needs is a way to find **the two or three cards that matter
for this question**, and send only those. And it has to find them by **meaning**, not by matching words: a visitor
asking "Which exhibit shows that the Earth spins?" means the Foucault pendulum, though the question never says
"pendulum".

That ability rests on one idea, the subject of this chapter: **embeddings**, which turn a piece of text into a list of
numbers that captures what it means.

Mapmakers turn every place on Earth into two numbers, latitude and longitude, so that places near each other get
numbers near each other. Embeddings do the same for meaning, with far more than two numbers.

:::photo{src="/lesson-images/spring-ai/old-map.webp" alt="A world map drawn as a grid of eighteen sheets, with the continents covered in lines of latitude and longitude, decorated boxes of text and a compass rose" credit="Gerardus Mercator" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Mercator_1569_world_map_composite.jpg"}
Gerardus Mercator's world map of 1569: every place on Earth, given two numbers.
:::

:::mission
Measure how alike two embeddings are, and find the exhibit whose description means the most like a visitor's question.
:::
:::

:::step{type=concept title="Text as a point in space"}
An **embedding model** reads a text and returns a **vector**: a fixed-length list of numbers. This course's embedding
model, `ai-embed` (OpenAI's `text-embedding-3-small`), returns 1,536 numbers for any text, whether it is one word or a
page. For "Where is the pendulum?" the first five of them are:

```text
{"dimensions":1536,"first":[0.0029792786,0.06008911,0.05117798,0.051696777,0.013687134]}
```

No single number means anything you could name. Together they place the text at a point in a 1,536-dimensional space,
and the model was trained so that **texts with similar meanings land close together**: "Where is the pendulum?" lands
near "the Foucault pendulum hangs in Gallery 2", and far from "pedal a bicycle to make electricity".

:::diagram{name="ai-embeddings"}
Real scores from this course's embedding model: one question against the six exhibits.
:::

Embeddings are cheap: this model costs $0.02 per million tokens, so embedding all twelve exhibit cards of the museum
(1,152 words, 1,557 tokens) costs about $0.00003, three thousandths of a cent. And they are fast, because nothing is generated:
the model reads, and returns its numbers.

**Check yourself:** do "the dish listens to space" and "the radio telescope hears stars" share many words? Would their
embeddings be close? (They share only the word "the", but the meaning is similar, so yes. We measured it with the method of the
next step: 0.47, while "pedal a bicycle to make electricity" got 0.05.)
:::

:::step{type=concept title="How close: cosine similarity"}
To compare two vectors, we look at the **angle** between them. **Cosine similarity** is the cosine of that angle:

| Cosine | Means |
|---|---|
| 1 | same direction: the same meaning |
| around 0 | at right angles: unrelated |
| -1 | opposite directions |

It is computed from three sums over the numbers:

```text
cosine(a, b) = (a1*b1 + a2*b2 + ... + an*bn) / ( sqrt(a1² + ... + an²) * sqrt(b1² + ... + bn²) )
```

The top part is the **dot product**; the bottom part multiplies the **lengths** of the two vectors. Dividing by the
lengths means only the direction counts, not how long the vectors are.

A small example by hand: a = (1, 2) and b = (2, 4) point the same way. The dot product is 1×2 + 2×4 = 10; the lengths
are √5 and √20; √5 × √20 = √100 = 10; so the cosine is 10 / 10 = **1**. And a = (1, 0), b = (0, 1): the dot product is 0,
so the cosine is **0**, unrelated.

With real texts, scores are rarely near 1. We measured four questions against the six exhibits of this chapter: the right
exhibit scored 0.37 to 0.55, the others 0.02 to 0.37. The dinosaur question gave Rajasaurus 0.367 and the planetarium 0.323, a
narrow win. What matters is the **ranking**, and the gap between first and second tells you how sure the search is. (Other
models give other ranges.)
:::

:::step{type=task task=cosine_similarity title="Your turn: cosine similarity in Java" file="11-embeddings/src/main/java/com/atlas/Similarity.java" line="14"}
In `11-embeddings`, finish `Similarity.cosine(float[] a, float[] b)`. It returns the cosine of the two vectors, with the formula
from the last step. Both arrays have the same length. These cases must work:

| a | b | cosine |
|---|---|---|
| (1, 2) | (2, 4) | 1 |
| (1, 0) | (0, 1) | 0 |
| (1, 0) | (-1, 0) | -1 |
| (3, 4) | (4, 3) | 0.96 |

You can check the last one by hand: 12 + 12 = 24, both lengths are 5, and 24 / 25 = 0.96.

The three sums of the formula fit into one loop. This is how Java adds up something over an array, here all numbers of `a`, and
takes a square root:

```java
double sum = 0;
for (int i = 0; i < a.length; i++) {
    sum += a[i];
}
double root = Math.sqrt(sum);
```

The usual slips:

- Returning the dot product alone. The first case then gives 10, not 1.
- Forgetting one of the two square roots.
- Forgetting the brackets. Java works from left to right: `24.0 / 5 * 5` is 24.0, and `24.0 / (5 * 5)` is 0.96.

Press **Check**. This task needs no running app.
:::

:::step{type=example title="Worked example: the EmbeddingModel" file="11-embeddings/src/main/java/com/atlas/EmbeddingController.java" line="37"}
Spring AI gives you an `EmbeddingModel` bean, configured by the same starter as the chat model (the alias `ai-embed`
is set in `application.properties`). Two methods are all you need:

```java
float[] vector = embeddings.embed("Where is the pendulum?");          // one text, one vector
List<float[]> vectors = embeddings.embed(List.of("first", "second")); // many texts in one request
```

The second form sends all the texts in **one** request and returns the vectors in the same order: faster and kinder to
rate limits than a request per text.

The first form is already at work in `/embed`. Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**,
if it still runs):

```bash run
cd /workspace/11-embeddings && mvn -q -o spring-boot:run
```

and look at a vector in Terminal 2:

```bash run
curl -sS -G localhost:8080/embed --data-urlencode "text=Where is the pendulum?" | jq -c .
```

Try your own name, or a word in your own language. It is always 1,536 numbers.
:::

:::step{type=task task=nearest_exhibit title="Your turn: the nearest exhibit" file="11-embeddings/src/main/java/com/atlas/EmbeddingController.java" line="46"}
Finish `GET /nearest?q=...`: it returns the **name** of the exhibit that is closest in meaning to the question. The six exhibits
are in the map `EXHIBITS`, name and description.

- Compare the question with **name and description together**, such as `Rajasaurus: The skull of a horned meat-eating dinosaur ...`.
  That gives the model more to work with than the description alone.
- Ask the embedding model at most **twice** for one question: once for the question, once for all six exhibits together.
- The exhibit with the highest `Similarity.cosine` wins.

`embed(list)` returns the vectors in the order of your list. So keep the names in the same order, and use one number for both,
as in this small example, which prints each guest with the seat of the same place in the other list:

```java
List<String> guests = List.of("Ria", "Sam");
List<String> seats = List.of("A4", "A5");
for (int i = 0; i < guests.size(); i++) {
    System.out.println(guests.get(i) + " sits on " + seats.get(i));
}
```

The usual slips:

- One request for each exhibit. It works, but makes seven requests instead of two, and takes more than three times as long.
- Starting with a best score of 1. No cosine is higher, so no exhibit ever wins. Start with a number that every score beats.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/11-embeddings && mvn -q -o spring-boot:run
```

and ask in Terminal 2:

```bash run
curl -sS -G localhost:8080/nearest --data-urlencode "q=Which exhibit shows that the Earth spins?"; echo
```

Press **Check**.
:::

:::step{type=try title="Meaning, not words"}
Four questions, and none of them names its exhibit:

```bash run
for q in "Where can I see a dinosaur?" "Which exhibit shows that the Earth spins?" "I want to make electricity with my legs" "Where do the colours of a rainbow come from?"; do echo "$q -> $(curl -sS -G localhost:8080/nearest --data-urlencode "q=$q")"; done
```

```text
Where can I see a dinosaur? -> Rajasaurus
Which exhibit shows that the Earth spins? -> Foucault pendulum
I want to make electricity with my legs -> Bicycle generator
Where do the colours of a rainbow come from? -> Prism room
```

The winning scores, in the same order, were 0.367, 0.468, 0.546 and 0.536.

"The Earth spins" found the pendulum, whose description says "as the Earth rotates". "Electricity with my legs" found
the bicycle, which says "pedal". A keyword search would have missed both. This is **semantic search**, and it is the
"retrieval" in the retrieval-augmented generation of chapter 14.

**Alike is not the same.** Now three more questions. Each is compared with "What does a ticket for a child cost?".
`AlikeController.java` embeds the two sentences and calls your `Similarity.cosine`:

```bash run
for b in "How much do children pay?" "What is the price for kids?" "What does a ticket for an adult cost?"; do echo "$(curl -sS -G localhost:8080/alike --data-urlencode "a=What does a ticket for a child cost?" --data-urlencode "b=$b")  $b"; done
```

```text
0.683  How much do children pay?
0.659  What is the price for kids?
0.818  What does a ticket for an adult cost?
```

The first two ask for the same price in other words. The third asks for another price, and yet it scores highest: it has the same
topic, and almost the same words. ("When are you open on Monday?" and "When are you **closed** on Monday?" even got 0.923.)

These numbers decide how far you can trust a **semantic cache**. That is a store of old answers. Each answer is kept together
with the embedding of its question. A new question that is alike enough gets the old answer, and no model is called, which saves
time and money. But which score is "alike enough"? At the museum an adult pays 120 rupees and a child 60:

| Limit | "How much do children pay?" | "What does a ticket for an adult cost?" |
|---|---|---|
| 0.95 | a new call, nothing saved | a new call, and the right price |
| 0.80 | a new call, nothing saved | the child's price: 60 rupees, **wrong** |
| 0.65 | the kept answer: 60 rupees, right | the child's price: 60 rupees, **wrong** |

No limit lets the first question in and keeps the second one out. So use a semantic cache where a near miss does no harm, for
questions such as "What is a pendulum?". For prices, opening hours and everything personal, give an old answer only when the
question is exactly the same.
:::

:::step{type=predict title="Guess first"}
:::question
You embed the same sentence twice with the same model. What is the cosine similarity of the two vectors?
:::
- [ ] Close to 1 at first, and lower each time you embed it again
- [x] 1, or so close that it makes no difference
- [ ] Another value each time, as with the wording of chat answers
:::explain
Embedding models do not choose words, so there is no temperature and no chance in it: the same text gives the same vector, up to
tiny differences in the last digits. We embedded the same question twice: cosine 1.000. That makes embeddings safe to store and
reuse.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Can you compare a vector from `text-embedding-3-small` with one from a different embedding model?
:::
- [x] No: each model has its own space
- [ ] Yes, if both models return the same number of dimensions
- [ ] Yes, if you divide both vectors by their lengths first
:::explain
Each model learns its own map of meaning, so a point on one map says nothing on another. Changing the embedding model means
embedding every stored document again.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why divide by the vectors' lengths in cosine similarity?
:::
- [ ] So that texts with more words get a higher score
- [ ] So that the result is always between 0 and 1, never below zero
- [x] So that only the direction counts, not the length
:::explain
Without the division you get the dot product, which grows with the vectors' lengths. Cosine keeps only the angle, which
is what carries the meaning.
:::
:::

:::step{type=deep-dive title="Go deeper: dimensions, models, and what embeddings cannot do"}
**Dimensions.** More numbers can hold finer distinctions, at the cost of storage and search time. `text-embedding-3-small`
can return fewer than 1,536 dimensions if you ask (`spring.ai.openai.embedding.dimensions`), keeping most of its
quality with a smaller index.

**Choosing a model.** Embedding models differ in quality per language and domain. Open models (run with Ollama or
Spring AI's ONNX Transformers support) can run on your own servers, with no per-token cost.

**What they cannot do.** Embeddings capture the topic, not the logic, as you saw with the two ticket prices. We measured "We are
open on Mondays" against "We are not open on Mondays", too: 0.87, although one says the opposite of the other. Numbers and exact
names are weak points as well. That is why good systems combine semantic search with keyword search and filters, and why a model
still has to read the text that was found.

**A semantic cache in Spring AI.** It is an advisor, `SemanticCacheAdvisor`, and it keeps its answers in Redis, a fast data store
that your lab machine does not have. Its limit is 0.95 unless you change it, and it brings an embedding model made for comparing
questions. It also asks you for a *scope*: who may share an answer with whom, so that one person's answer never reaches another.

**Where else they are used.** Recommendations ("visitors who liked this also liked"), duplicate detection, clustering
questions to see what visitors ask most, and classifying text without training a model.
:::

:::step{type=recap}
You can now:

- explain embeddings: text turned into a vector, where similar meanings land close together;
- compute cosine similarity, by hand and in Java, and read what its values mean;
- embed one text or many in one request with Spring AI's `EmbeddingModel`;
- find the nearest exhibit by meaning: semantic search, the base of retrieval;
- say why a high score does not promise the same answer, and where a semantic cache is safe.

Next, chapter 12: storing many embeddings in a vector store, and searching them in one call.

:::photo{src="/lesson-images/spring-ai/springai-11-notes.webp" alt="Sketchnote, Embeddings (meaning as a list of numbers): An embedding model turns a text into 1,536 numbers. Texts with similar meanings get numbers that point the same way. The flow: Question, embed(), 1,536 numbers, Cosine with each exhibit, Highest score wins. What we measured: the Earth spins found the pendulum: 0.468; right exhibits scored 0.37 to 0.55; the same text twice: cosine 1.0; 12 exhibit cards cost about $0.00003." ai="true"}
One page of notes for this chapter.
:::
:::
