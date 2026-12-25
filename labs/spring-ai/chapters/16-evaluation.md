:::step{type=story title="Is Atlas right?"}
The museum's director has one question before Atlas goes on the lobby screen: "How do we know it is right?" A fair
question. In chapter 14 Atlas answered the question about the tickets, and failed at "When do you open?". Which other questions fail? You
do not know. You tried a handful, by hand.

Ordinary code has tests: the same input always gives the same output, and `assertEquals` says whether it is right.
AI features are harder. The model's wording changes from run to run, and there are many right answers ("60 rupees",
"Children pay 60 rupees", "It costs 60 rupees for a child"). Yet "it seems fine when I try it" is not good enough for a
screen thousands of children will use.

Silversmiths faced the same question centuries ago: is this spoon really silver? Since **1300**, English law has
required silver to be tested against a fixed standard and stamped when it passes. The testing later moved to the
Goldsmiths' Hall in London, which gave the stamp its name: a **hallmark**.

:::photo{src="/lesson-images/spring-ai/hallmarks.webp" alt="Close-up of four small marks stamped into the silver rim of a thimble" credit="Birmingham Museums Trust, Teresa Gilmore" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:WMID-89CE08,_Post_Medieval_to_Modern,_Thimble_-_hallmark_close_up_(FindID_535269).jpg"}
Hallmarks on a silver thimble from the 1800s: tested against a standard, and stamped.
:::

:::mission
Measure Atlas: a hit rate for retrieval on a set of real questions, and a second model that judges each answer.
:::
:::

:::step{type=concept title="Two things to measure"}
A RAG answer can go wrong in two places, and they are measured differently:

| What | Goes wrong when | Measured by | Costs |
|---|---|---|---|
| **Retrieval** | the right card is not found | golden questions: is the right card in the top 3? | embeddings only, almost free |
| **The answer** | the card was found, but the answer misreads it or adds things | a judge: a model that grades the answer | one more model call per answer |

Start with retrieval. It is cheap, and it is exact: a card was found or it was not. And when the search fails, no prompt can save the
answer.

A **golden set** is a list of real questions, each with what a right answer needs: here, the card that must be found.
The `16-evaluation` project has fifteen, in `Golden.java`, "collected from the lobby screen's logs". The rule for a
golden set is simple: every question that Atlas gets wrong joins the set, so the same mistake cannot come back unnoticed.

:::diagram{name="ai-evaluation"}
The two measurements of this chapter: the search first, then the answer.
:::
:::

:::step{type=task task=retrieval_eval title="Your turn: measure retrieval" file="16-evaluation/src/main/java/com/atlas/EvalController.java" line="53"}
The director wants one number: for how many of the golden questions does Atlas find the right card? And beside it all the others, so that
somebody can repair them. In `16-evaluation`, `GET /eval/retrieval` is going to say both:

| Field | What stands in it |
|---|---|
| `total` | how many golden questions there are |
| `hits` | for how many of them the right card is found |
| `misses` | all the others, word for word, in the order of the golden set |

Measure the Atlas in the lobby, and no better one. For a question, it gets at most the **3** closest chunks, and none with a similarity below
**0.35**. So:

| For a golden question, the store finds | It counts as |
|---|---|
| a chunk of the right card in first, second or third place | a hit |
| two chunks of the right card | one hit |
| the right card, but only in fourth place | a miss |
| the right card, but with a similarity of 0.30 | a miss |
| three chunks of other cards | a miss |
| nothing | a miss |

This time you choose the way. Two things keep the measurement honest: the store is asked with the golden question as it stands, and it is not
told which card you hope for. Atlas does not know that either.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/16-evaluation && mvn -q -o spring-boot:run
```

Wait for the line that starts with `ETL:`, then measure in Terminal 2:

```bash run
curl -sS localhost:8080/eval/retrieval | jq .
```

Do `hits` and the number of misses add up to `total`? Then press **Check**. It measures with cards and similarities that it knows.
:::

:::step{type=try title="The real number"}
With the real embedding model:

```text
{
  "total": 15,
  "hits": 10,
  "misses": [
    "Is there a lift for my grandmother's wheelchair?",
    "When is the black holes show?",
    "Where do the colours of a rainbow come from?",
    "Can I talk to my friend across the gallery?",
    "Does the museum make its own electricity?"
  ]
}
```

**10 of 15.** (We started the app eight times, and got these 10 hits and these five misses every time.) Atlas finds the right card for two
questions in three.

Read the misses one by one, because each has a reason. We printed the scores. In all five cases the right card was among the three
closest, four times even in first place. But its score was below the limit of 0.35:

| Missed question | Score of the right card |
|---|---|
| Does the museum make its own electricity? | 0.346 |
| Where do the colours of a rainbow come from? | 0.33 |
| When is the black holes show? | 0.30 |
| Can I talk to my friend across the gallery? | 0.30 |
| Is there a lift for my grandmother's wheelchair? | 0.19 |

Trying three questions by hand would never have shown you this.

This number is your **baseline**. Change the chunk size, the threshold, the embedding model or a card, run it again, and you know at once
whether the search got better or worse. One run costs fifteen tiny embedding requests.
:::

:::step{type=try title="Change one thing, and measure again"}
How could Atlas find more cards? Here are three ideas, and the golden set tells us what each is worth.

**Idea 1: a lower limit.** We tried other thresholds. The last column counts the chunks that came back for five questions which no card can
answer, such as a pizza recipe or a taxi:

| Threshold | Hits of 15 | Chunks of other cards that came along | Chunks for impossible questions |
|---|---|---|---|
| 0.35 | 10 | 4 | 0 |
| 0.30 | 12 to 14 | 6 | 0 |
| 0.25 | 14 | 9 | 0 |
| 0.15 | 15 | 15 | 4 |

A lower limit finds more, and lets more noise in. At 0.15 even the pizza question gets chunks. (At 0.30 the result changed from start to
start: some scores lie so close to 0.30 that the small differences you saw in chapter 13 decide.)

**Idea 2: look at what is embedded.** This is the text that the embedding model received for one chunk. We read it with
`lab requests --last`, right after a start:

```text
chunk_index: 0
file: whispering-dishes.md
parent_document_id: 2305dc6d-3111-400f-b0f0-3ef8e327db3d
category: header_1
title: The whispering dishes
total_chunks: 1

Gallery: Motion Gallery (Gallery 2)Two large curved dishes face each other ...
```

Spring AI writes the metadata in front of the text, and embeds both. But no visitor will ever ask for a `parent_document_id`. Lines like
these stand in every chunk, and make every vector a little less about its exhibit.

One setting turns that off. You can try it for a single start, without changing a file. Stop the app with **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/16-evaluation && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--spring.ai.openai.embedding.metadata-mode=none
```

Wait for the `ETL:` line, and measure again in Terminal 2:

```bash run
curl -sS localhost:8080/eval/retrieval | jq .
```

```text
{
  "total": 15,
  "hits": 14,
  "misses": [
    "Is there a lift for my grandmother's wheelchair?"
  ]
}
```

**From 10 to 14, with one setting.** The price: 9 chunks of other cards came along, instead of 4. If that is worth it to you, write
`spring.ai.openai.embedding.metadata-mode=none` into `application.properties`, and it stays.

**Idea 3: let a model read the candidates.** A vector search is quick, but it only compares directions. A model can read. So fetch more
chunks than you need, without any threshold, and let the model keep the ones that help with the question. This is called
**re-ranking**. `RerankController.java` is in your folder and does it with six candidates. The model answers with the numbers of the passages it
keeps, in a record (chapter 5). Ask the question that is still missing:

```bash run
curl -sS -G localhost:8080/search/rerank --data-urlencode "q=Is there a lift for my grandmother's wheelchair?" | jq .
```

```text
{
  "candidates": [
    "0.27  visitor-information.md: The museum is on Ganeshkhind Road in Pune. The nearest metro",
    "0.17  foucault-pendulum.md: Gallery: Motion Gallery (Gallery 2)A brass ball of 25 kilogr",
    "0.14  bicycle-generator.md: Gallery: Energy Gallery (Gallery 5)Pedal an exercise bicycle",
    "0.13  bicycle-generator.md: Every power station, from coal to wind, uses a generator lik",
    "0.11  dna-model.md: Press the button at the foot of the model to light up the pa",
    "0.11  dna-model.md: Gallery: Life Gallery (Gallery 3)A two-storey model of DNA, "
  ],
  "kept": [
    "0.27  visitor-information.md: The museum is on Ganeshkhind Road in Pune. The nearest metro"
  ]
}
```

Six candidates, and the model keeps the one that says "every gallery has a lift". We sent all fifteen golden questions and the five impossible
ones through it, four times:

| | Hits of 15 | Chunks of other cards | Chunks for impossible questions | Extra price for each question |
|---|---|---|---|---|
| threshold 0.35 | 10 | 4 | 0 | nothing |
| metadata switched off | 14 | 9 | 0 | nothing |
| **re-ranking** | **15** | **0** | **0** | one more model call: about 640 tokens and one second |

Every card found, and nothing else came along. That is worth a second of waiting where a wrong answer is expensive. For a lobby screen it may
not be. There are also small models that are trained only to re-rank, and they are quicker. In your RAG app the place for this is
`documentPostProcessors(...)` of the `RetrievalAugmentationAdvisor`, the advisor that you will use in chapter 20.

And "When do you open?" from chapter 14? With the setting of idea 2 its chunk gets 0.335, still a little too low. (Re-ranking finds it.) That
question is not in the golden set yet. Now you know what to do with a question that went wrong: add it to `Golden.java`, with its file
`visitor-information.md`. Your number gets worse at first, and more honest.
:::

:::step{type=history title="Models grading models"}
How do you grade an answer whose wording changes every time? Researchers first used word-overlap scores (BLEU in 2002,
ROUGE in 2004), which count shared words with a reference answer. They work for translation, badly for free answers:
"Children pay 60 rupees" and "The price for kids is sixty" share almost no words.

:::before{title="People grading answers"}
The reliable way was people: read each answer and mark it. That is slow and expensive, and nobody does it again after
every small change.
:::

In **2023**, a team from UC Berkeley and other universities (Lianmin Zheng and colleagues) studied **LLM-as-a-judge**:
asking a strong model to grade answers. Its grades agreed with human experts about as often as two humans agreed with
each other.

:::solved
**A grader you can run after every change.** A judge model reads the question, the context and the answer, and gives
a verdict in a second. It is not perfect (judges favour longer answers, and answers in their own style), so you check a
sample of its verdicts by hand, and you use it to find problems, not to prove there are none.
:::
:::

:::step{type=example title="Worked example: Spring AI's judges" file="16-evaluation/src/main/java/com/atlas/EvalController.java" line="66"}
Spring AI has an `Evaluator` interface with two ready-made judges:

| Evaluator | Asks the judge model |
|---|---|
| `RelevancyEvaluator` | is the answer in line with the question and the context? YES or NO |
| `FactCheckingEvaluator` | is this claim supported by this document? |

Both stand in the package `org.springframework.ai.chat.evaluation`. Both take an `EvaluationRequest`, and both need a model that does the
judging. This example lets the second one check a claim about the museum's house rules:

```java
FactCheckingEvaluator checker = FactCheckingEvaluator.builder(ChatClient.builder(model)).build();
Document rule = new Document("Bags larger than 40 cm must stay in a locker.");
EvaluationRequest request = new EvaluationRequest(List.of(rule), "You may carry a suitcase of 60 cm through the galleries.");
boolean supported = checker.evaluate(request).isPass();
```

We ran it three times, and `supported` was `false` each time. For the claim "A bag of 60 cm has to go into a locker." it was `true`.

1. `ChatClient.builder(model)` makes a new client, for the judge alone. Atlas's own client would not do: it would add Atlas's system
   prompt to the judge's question, and even search the cards for it.
2. The `EvaluationRequest` holds what the judge gets to see. The fact checker wants the documents and the claim. The `RelevancyEvaluator`
   wants three things, in this order: the question, the documents, the answer.
3. `isPass()` is the verdict: `true` or `false`.

There is no magic inside. A judge is a prompt. The `RelevancyEvaluator` sends this one (from the gateway's log):

```text
Your task is to evaluate if the response for the query
is in line with the context information provided.

You have two options to answer. Either YES or NO.

Answer YES, if the response for the query
is in line with context information otherwise NO.
```

Below it stand the question, the answer and the text of the documents. The model answers with one word.
:::

:::step{type=task task=judge_answer title="Your turn: a judge for every answer" file="16-evaluation/src/main/java/com/atlas/EvalController.java" line="67"}
Finish `GET /ask/judged?q=...`. Atlas's answer is ready in `answer`, and the documents that were found are in `used`. Now a second model
grades the answer:

- a `RelevancyEvaluator`, on a client of its own, gets the question, the documents and the answer, in one call;
- `relevant` is its verdict: `true` for YES, `false` for NO.

The usual slip: giving the judge a builder that comes from `atlas`. Then the judge carries Atlas's system prompt and its search (see the
quick check below).

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/16-evaluation && mvn -q -o spring-boot:run
```

Wait for the `ETL:` line, then ask in Terminal 2:

```bash run
curl -sS -G localhost:8080/ask/judged --data-urlencode "q=How much is a ticket for a child?" | jq .
```

Press **Check**.
:::

:::step{type=try title="Real verdicts"}
Three questions, each with an answer and a verdict:

```bash run
for q in "How much is a ticket for a child?" "When do you open?" "How much do tickets cost for two adults, a girl of 12 and a boy of 4, with the planetarium?"; do echo "[$q]"; curl -sS -G localhost:8080/ask/judged --data-urlencode "q=$q" | jq .; done
```

Ours (your words will differ, and for the last question the sum and the verdict can differ, too):

```text
[How much is a ticket for a child?]
{
  "answer": "A child’s ticket costs 60 rupees for ages 5 to 15. Children under 5 enter free.",
  "relevant": true
}
[When do you open?]
{
  "answer": "I’m sorry, I don’t have the museum’s opening hours. I’m the museum’s guide, so please check with the museum for the latest information.",
  "relevant": true
}
[How much do tickets cost for two adults, a girl of 12 and a boy of 4, with the planetarium?]
{
  "answer": "Two adults cost ₹240, and the 12-year-old costs ₹60; the 4-year-old enters free. Planetarium tickets add ₹80 per person, so the total is ₹540 for the three paid visitors.",
  "relevant": false
}
```

**The bill is wrong, and the judge saw it.** Two adults pay 240 rupees, the girl 60, the boy nothing. The planetarium costs 80 rupees for
each of the four: 320. Together that is **620 rupees**, not 540. The answer looks so good: friendly, with the right prices from the card,
and a clear total. A visitor would believe it. (You met this fault in chapter 7, with the bill for a school group, and the repair is the
same: let Java do the sum, in a tool. Did your Atlas say 620? Then it was lucky. The next step shows how often that happens.)

**The opening hours got `true`.** The answer helps nobody. But it is in line with what the model received, and that was nothing. The judge
cannot see what the search missed. Your retrieval report can. That is why you need both measurements.
:::

:::step{type=concept title="How far can you trust the judge?"}
A judge is a model too, so test it. We asked four questions ten times each, and the one about the family thirty times. Then we read all 70
answers ourselves:

| Question | Atlas's answers | The judge said NO |
|---|---|---|
| How much is a ticket for a child? | 10 right ones | 0 times |
| Do you have a T-rex? | 10 honest ones: "I can't tell", and the Rajasaurus | 0 times |
| When do you open? | 10 times "I don't know" | 0 times |
| Is the planetarium free for children under 5? | 10 right ones: the card does not say | 4 times |
| The family with the planetarium | 27 wrong bills, from 360 to 800 rupees | 16 times |
| | 3 right bills | 2 times |

So this judge

- **finds real faults**: 16 of the 27 wrong bills;
- **misses some**: the other 11 wrong bills passed;
- **raises false alarms**: six good answers were marked as bad.

One verdict proves nothing, in either direction. Many verdicts are useful. Judge a few hundred answers before and after a change, and
compare the two counts. And let a person read the answers with a NO first: that is where the faults are most likely.

It costs little. The verdict on the ticket answer took 160 tokens in and 4 out, about $0.00002. Many teams pay for a stronger model as the
judge, and keep the cheap one for the answers.
:::

:::step{type=predict title="Guess first"}
:::question
You run `/eval/retrieval` twice in a row, without changing anything. Will the numbers be the same?
:::
- [ ] No: the model words every answer in a new way
- [ ] Only when the temperature of the model is 0
- [x] Yes: no model writes anything here
:::explain
The questions go to the embedding model, and the rest is plain arithmetic. An embedding model does not pick its words by chance, so you can
repeat this measurement. Judged answers are different: a model writes the answer, and a model writes the verdict. There you ask many times
and read the rate.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the judge get a fresh `ChatClient.builder(model)` instead of Atlas's ChatClient?
:::
- [x] Atlas's client would change what the judge reads
- [ ] Atlas's client can answer only one question at a time
- [ ] An evaluator does not work with a client that has a system prompt
:::explain
A judge should read the grading prompt and nothing else. Atlas's client would put "You are Atlas, the friendly visitor guide" in front, and
its advisor would search the museum's cards for the text of the grading prompt itself.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Atlas answers a question wrongly in the lobby. What should happen to that question?
:::
- [ ] Nothing: a model makes mistakes now and then, and nobody can change that
- [x] It joins the golden set, and stays there
- [ ] Its card is taken out of the store, so that the mistake cannot happen again
:::explain
Then you repair the cause, and the golden set shows that the repair works, today and after every later change. It is the same habit as
writing a test for every bug in ordinary code.
:::
:::

:::step{type=deep-dive title="Go deeper: evaluation in practice"}
**In the build.** Run the retrieval evaluation as a JUnit test with a minimum hit rate (today's baseline, 10 of
15), so a change that makes retrieval worse fails the build. Judged answers cost tokens: run them nightly, or before a
release, on a bigger set.

**More metrics.** Retrieval teams also measure where the right chunk ranks (first is better than third), and whether
irrelevant chunks come along. For answers: faithfulness (every claim is in the context), completeness, tone, length.

**Custom judges.** `RelevancyEvaluator.builder().promptTemplate(...)` takes your own grading prompt; a judge for
Atlas could check "suitable for a ten-year-old" as well, or "does it answer the visitor's question?", which would catch the useless
"I don't know".

**Fact checking with small models.** `FactCheckingEvaluator` was designed for small, cheap judge models trained only
to say whether a document supports a claim, like Bespoke-MiniCheck, which runs locally with Ollama.
:::

:::step{type=recap}
You can now:

- explain why AI features need evaluation, and the two places a RAG answer can fail;
- build a golden set, measure retrieval with a hit rate, change one thing, and measure again;
- let a model re-rank the candidates of a search, and say what that costs;
- use a model as a judge with Spring AI's `RelevancyEvaluator`, on its own ChatClient, and say how far you trust it;
- treat every real failure as a new golden question.

Next, chapter 17: guardrails, for the questions Atlas should never answer, and the ones that try to trick it.

:::photo{src="/lesson-images/spring-ai/springai-16-notes.webp" alt="Sketchnote, Is Atlas right? (golden questions and a judge model): Measure two things: does the search find the right card, and is the answer right? Run both after every change. The flow: 15 golden questions, Search: top 3, 10 hits, 5 misses, Judge: YES or NO. What we measured: retrieval gave 10 of 15, the same every run; the judge passed the ticket answer; the T-rex answer passed once, failed once; every real mistake joins the golden set." ai="true"}
One page of notes for this chapter. The verdicts on it came from an older model.
:::
:::
