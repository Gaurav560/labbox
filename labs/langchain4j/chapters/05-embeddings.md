:::step{type=story title="Suitcase, baggage, samaan"}
In chapter 1, Setu's rules missed "How heavy can my suitcase be?" because nobody had written the word "suitcase". The
railway's FAQ page has the answer, under "How much baggage can I carry?". A person sees at once that the two questions
mean the same thing. Keyword matching never will: they share no important word.

What Setu needs is a way to compare **meanings**. Modern AI does it by turning every text into a list of numbers, so
that texts with similar meanings get similar lists. Those lists are called **embeddings**, and they are behind every
semantic search, every "related articles" box, and the retrieval step that lets a model answer from your own
documents (chapter 23).

:::mission
Compare two embeddings with cosine similarity, then answer passengers' questions from the FAQ by meaning, with a real
embedding model running inside your Java program.
:::
:::

:::step{type=concept title="Meaning as a list of numbers"}
An **embedding** is a vector: a list of numbers, always the same length for a given model. That length is the number
of **dimensions**. The model in your project gives every text **384** numbers:

```text
'refund' is 384 numbers, starting [-0.0457914, -0.028513711, 0.037330087, -0.004741748, -0.0062468387]
```

No single number means anything you can name (there is no "money" dimension). What matters is the whole list as a
direction in a 384-dimensional space. An **embedding model** is a neural network trained so that texts with similar
meanings point in similar directions: "refund" near "money back", "dog" near "puppy", and both far from "platform".

You cannot picture 384 dimensions, but you can picture 2. Imagine every text as an arrow on a sheet of paper: arrows
for "refund" and "money back" point almost the same way; "luggage" points somewhere else. The question "how similar
are these two meanings?" becomes "how small is the angle between these two arrows?".

:::diagram{name="l4j-embedding-space"}
Real cosine scores from this chapter's model: related pairs score higher, unrelated pairs are still far from zero.
:::

Two kinds of models use embeddings. **Embedding models** (like this one, or OpenAI's text-embedding-3-small with 1,536
dimensions) produce them for search. **Language models** use them inside: the first thing an LLM does with each token
is look up its embedding, and every layer after that refines those vectors.

**Check yourself:** two embeddings have 384 numbers each. Does it make sense to compare an embedding from this model
with one from OpenAI's model? (No: different models, different spaces, even different lengths. Compare only
embeddings made by the same model.)
:::

:::step{type=history title="You shall know a word by the company it keeps"}
In **1957** the British linguist **J. R. Firth** wrote a sentence that became the motto of the field: "You shall know a
word by the company it keeps." Words used in similar sentences ("I want a ___ for my cancelled ticket": refund, money
back, reimbursement) tend to mean similar things. If a program records the company each word keeps, it captures
something of its meaning, without a dictionary.

:::before{title="Words as unrelated symbols"}
Counting models (chapter 3) treated every word as a separate symbol: "refund" and "reimbursement" were as different
as "refund" and "elephant". Anything learned about one word taught the program nothing about the others, so it needed
an example of every word in every situation.
:::

In **2013** **Tomas Mikolov** and colleagues at Google released **word2vec**, a small neural network that learned a
vector for every word by predicting its neighbours in billions of words of news. The vectors had a startling
property: directions meant something. The famous example was arithmetic on meaning: the vector of "king", minus
"man", plus "woman", landed closest to "queen".

:::solved
**Similar meaning, nearby numbers.** Embeddings turned meaning into geometry, and geometry is something computers are
very fast at. Later models embed whole sentences and documents, not just words; the model in your project, BGE small
from the Beijing Academy of Artificial Intelligence (2023), is one of them, small enough to run on a laptop.
:::

:::timeline
- **1957** Firth: "You shall know a word by the company it keeps."
- **2013** word2vec: a vector for every word, learned from text.
- **2018** Sentence embeddings from transformer models.
- **2022** OpenAI's ada-002: one embedding model for all text.
- **2023** BGE: small open embedding models that run anywhere.
:::

**Tomáš Mikolov**, who published word2vec with his colleagues at Google in 2013, photographed in 2020.

:::photo{src="/lesson-images/langchain4j/tomas-mikolov.webp" alt="A portrait of Tomas Mikolov outdoors, with long hair tied back, smiling slightly" credit="Jindřich Nosek (NoJin)" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ATom%C3%A1%C5%A1_Mikolov_%282020%29.jpg"}
Tomáš Mikolov in 2020.
:::
:::

:::step{type=example title="Worked example: how similar are two arrows?" file="05-embeddings/src/main/java/com/setu/Vectors.java" line="9-13"}
The standard measure is **cosine similarity**: the cosine of the angle between two vectors. It is 1 when they point the
same way, 0 when they are at right angles (unrelated), and -1 when they point in opposite directions.

Work it out by hand for two 2-number vectors, a = [3, 4] and b = [4, 3]:

| Step | Formula | Value |
|---|---|---|
| dot product | 3 × 4 + 4 × 3 | 24 |
| length of a | √(3² + 4²) | 5 |
| length of b | √(4² + 3²) | 5 |
| cosine | 24 / (5 × 5) | **0.96** |

Nearly the same direction: very similar. Notice that the lengths are divided out, so [3, 4] and [30, 40] have cosine 1:
same direction, same meaning, however long the arrow.

One part of the table in Java, the length of a single vector (only to read; it is not in your project):

```java
static double length(float[] v) {
    double sum = 0;
    for (float x : v) {
        sum += x * x;           // 3 × 3 = 9, then 4 × 4 = 16: 25 together
    }
    return Math.sqrt(sum);      // the square root of 25 is 5
}
```

The dot product is another sum built in a loop, this time over two arrays at once.
:::

:::step{type=task task=cosine title="Your turn: cosine similarity" file="05-embeddings/src/main/java/com/setu/Vectors.java" line="9-13"}
Finish `Vectors.cosine(a, b)`: follow the table above, for vectors of any length. `a` and `b` always have the same length.

These must come out right:

| a | b | cosine | why |
|---|---|---|---|
| [1, 0] | [0, 1] | 0 | right angles |
| [1, 2, 3] | [1, 2, 3] | 1 | the same direction |
| [1, 2] | [10, 20] | 1 | ten times as long, still the same direction |
| [1, 2] | [-1, -2] | -1 | opposite directions |
| [3, 4] | [4, 3] | 0.96 | the example above |

Use `double` for your sums: 384 small `float` products lose accuracy when they are added up as `float`.

The usual slip: returning the dot product alone. [3, 4] and [30, 40] then score 24 and 240 against [4, 3], though
they point the same way.

Press **Check**.
:::

:::step{type=concept title="Search by meaning" file="05-embeddings/src/main/java/com/setu/Faq.java" line="12-32"}
Open `Faq.java`. It already has the two ingredients:

1. `MODEL`, a real embedding model, **BGE small**. It is **quantised**: each of its weights is stored in one byte instead of
   four, so the whole model is a jar file of about 24 MB. It runs inside your program on the CPU: no network, no API key, no
   cost. (LangChain4j ships it as a Maven dependency, `langchain4j-embeddings-bge-small-en-v15-q`.)
2. `ENTRIES`, five FAQ questions with their answers, and `embed(text)`, which returns a text's 384 numbers.

Searching by meaning is then three steps, and you will write them:

1. embed the passenger's question;
2. compare it with the embedding of every FAQ question, with your `cosine`;
3. return the answer of the FAQ question with the **highest** score.

The third step is a pattern you will use often: walk through a map and keep the best entry so far. Here it finds the
station with the longest platform (only to read; it is not in your project):

```java
String longest = null;
int best = -1;                                              // lower than any real platform
for (Map.Entry<String, Integer> e : platformMetres.entrySet()) {
    if (e.getValue() > best) {                              // better than the best so far?
        best = e.getValue();
        longest = e.getKey();                               // remember who it was
    }
}
```

This is called **semantic search**, and it is the same thing a vector database does for millions of documents
(chapter 22), just with a loop instead of an index. It is also the "retrieval" in retrieval-augmented generation:
find the right text first, then give it to the language model to answer from (chapter 23).
:::

:::step{type=task task=closest_question title="Your turn: answer by meaning" file="05-embeddings/src/main/java/com/setu/Faq.java" line="34-38"}
Finish `Faq.answer(question)`: return the **answer** that belongs to the FAQ question closest in meaning to the
passenger's question.

- In `ENTRIES`, the key is the FAQ question and the value is its answer. Compare questions with questions.
- `embed(text)` gives you the vector of any text; your own `Vectors.cosine` compares two of them.
- Embed the passenger's question once, before the loop: embedding is the slow part.
- A cosine is never lower than -1. Choose the starting value of your best score with that in mind.

When it works, "How heavy can my suitcase be?" gets the 40 kg answer, although it shares no important word
with the FAQ question.

The usual slip: comparing the passenger's question with the entries' **answers** instead of their questions. It often
still works, which makes it hard to notice; questions match questions best.

```bash run
cd /workspace/05-embeddings && mvn -q compile exec:java
```

The first run takes a few seconds longer: the model loads into memory. (If you run this project on your own computer, Java 25
first prints four lines that begin with `WARNING`. They say that the model's engine, ONNX Runtime, is native code and not
Java. That is fine. This lab's machine already allows it, so you do not see them here.)

Press **Check**.
:::

:::step{type=try title="Suitcase finds baggage"}
```text
$ mvn -q compile exec:java
'refund' is 384 numbers, starting [-0.0457914, -0.028513711, 0.037330087, -0.004741748, -0.0062468387]
refund   ~ money back 0.763
refund   ~ luggage    0.564
dog      ~ puppy      0.862
dog      ~ platform   0.612
My trip is cancelled, can I get a refund?
  -> Refunds: the full fare up to 24 hours before departure, half the fare after that.
How heavy can my suitcase be?
  -> Each passenger may carry 40 kg of luggage free of charge.
Can my puppy come along?
  -> Small pets travel in the guard's van, with a pet ticket of Rs 120.
```

Three questions, three right answers. The first one was easy: it shares the word "cancelled" with its FAQ question, so a
keyword search could have found it too. The other two share no important word with theirs: "suitcase" found "baggage", and
"puppy" found "cat or dog". Only the meaning is the same.

Look at the scores too. "refund" and "money back" score 0.763, "dog" and "puppy" 0.862, while unrelated pairs still score
about 0.6, not 0. With this model, every English text points roughly the same general way, so the **absolute** number means
little; what matters is **which candidate scores highest**. That is why semantic search always ranks, and why a fixed
"similar if above 0.5" rule rarely works without testing on your own data.
:::

:::step{type=predict title="Guess first"}
:::question
A passenger asks "Is there a canteen on board?". No FAQ question contains "canteen" or "board". What will `Faq.answer`
return?
:::
- [x] The food answer, because its meaning is closest
- [ ] Nothing, because no question contains these words
- [ ] The first answer of the list, because no word fits
:::explain
Embeddings compare meaning, so the food question wins: the code returns "The Ghat Express has a pantry car; the other
trains stop at Lonavala for 10 minutes." But semantic search always returns **something**: asked "What is the capital of France?", the same code answers "Each passenger may
carry 40 kg of luggage free of charge." Real systems also check that the best score is good enough (chapter 22).
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does cosine similarity measure?
:::
- [ ] How long two vectors are, compared with each other
- [x] How closely two vectors point the same way
- [ ] How many numbers two vectors have in common
:::explain
It ignores length and keeps direction. For embeddings, direction is meaning.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the course run BGE small inside the program instead of calling an embedding API here?
:::
- [ ] It is more accurate than any embedding model behind an API
- [ ] LangChain4j cannot call an embedding API without Spring
- [x] It is free, needs no network, and is good enough here
:::explain
384 dimensions are plenty for short FAQ questions, and no key is needed. Small local embedding models are a real production
choice for short texts and private data. Chapter 22 compares them with OpenAI's embedding model, which has 1,536 dimensions
and costs $0.02 per million tokens.
:::
:::

:::step{type=deep-dive title="Go deeper: embeddings in production"}
**Embed once, search many times.** Your `answer` embeds the five FAQ questions on every call. Real systems embed the
documents once, store the vectors, and embed only the incoming question. That store is a vector database (chapter 22).

**Normalised vectors.** Many models return vectors of length 1. Then the cosine is just the dot product, which is why
vector databases often offer "dot product" as a faster distance.

**Same model, both sides.** Documents and questions must be embedded with the same model and version. Changing the
embedding model means re-embedding everything you stored.

**Languages.** BGE small is trained on English; a Marathi question would match poorly. Multilingual embedding models
exist, and OpenAI's models handle many languages. Test with your real passengers' questions.
:::

:::step{type=recap}
You can now:

- explain embeddings as vectors whose directions encode meaning, and what dimensions are;
- compute cosine similarity, by hand and in Java;
- search by meaning with a real embedding model running inside a Java program;
- explain why semantic search ranks candidates rather than trusting an absolute score.

Next, chapter 6: the transformer. How attention lets a model use every word of the text at once, and how
temperature turns scores into the next word.

:::photo{src="/lesson-images/langchain4j/l4j-05-notes.webp" alt="Sketchnote, Embeddings (meaning as a list of numbers): An embedding model turns a text into 384 numbers. Similar meanings point the same way, so the closest question wins. The flow: Passenger's question, BGE small: 384 numbers, Cosine with each FAQ, Best answer. What we measured: dog ~ puppy 0.862, dog ~ platform 0.612; suitcase found the baggage answer; capital of France still got an answer; compare scores; never trust one alone." ai="true"}
One page of notes for this chapter.
:::
:::
