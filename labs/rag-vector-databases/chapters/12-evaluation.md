:::step{type=story title="Is it actually better?"}
You have built four ways for Fieldbook to find chunks: keyword counting (chapter 1), dense search (chapter 3), hybrid
search (chapter 9) and hybrid search with reranking (chapter 10). Each chapter showed a few questions where the new way
looked better. A few hand-picked questions prove nothing: chapter 9 showed hybrid search fixing CT-112 and breaking the
jeep question in the same run.

Without measurement you change chunk sizes, models and settings by feel, and you never know whether yesterday's change
helped. The cure is old and simple: a fixed set of test questions with known right answers, and a number that says
how well each pipeline does on all of them.

:::mission
Write two standard retrieval measures, hit rate and mean reciprocal rank, then run all four of Fieldbook's pipelines on
the same 26 questions and decide, with numbers, which one Fieldbook should use. After that, measure the answers, too.
:::
:::

:::step{type=concept title="A golden set" file="12-evaluation/evaluate.py" line="6-9"}
`data/questions.json` holds 26 questions a ranger might ask, each with the ids of the chunks that answer it:

```json
{"question": "What should I do if a big cat is right in front of me on the trail?", "answers": ["FM-4.2"]},
{"question": "What did CT-112 record?", "answers": ["R-0301"]},
{"question": "Who is allowed into the core zone?", "answers": ["FM-1.1", "FM-6.4"]},
```

`evaluate.py` reads this file with `load_questions()` and keeps the right ids of every question in the list `expected`.

A fixed list of test questions with their right answers, chosen once and kept, is called a **golden set**. Here, the
right answers are chunk ids: the test checks whether retrieval finds the right chunk, not what the model then says. A good
golden set:

| Rule | Why |
|---|---|
| uses the users' words, not the documents' | "big cat", "jeep" and "cook dinner" are how people ask |
| includes the hard kinds | codes (CT-112), paraphrases, questions with two right answers |
| is written before tuning | otherwise you tune to the test |
| never changes casually | so that this month's number compares with last month's |

26 questions is a small set: one question more or less already moves a result by almost 4 percentage points. A few hundred
would show smaller differences, too. But even 26 show some that a demo hides.
:::

:::step{type=concept title="Hit rate at k" file="12-evaluation/fieldbook.py" line="384-389"}
The first question to ask of a retriever: **did the right chunk make it into what the model will read?** If Fieldbook
sends the top 5 to the model, a question is a **hit** when any of the 5 is a right id.

```text
hit rate at k = (questions with a right id in their first k results) / (all questions)
```

`hit@1` asks for the right chunk in first place; `hit@5` anywhere in the first five. A question with two right answers
(the core zone) is a hit if either appears.

A real example from this chapter's run: dense search has a right chunk in its first five results for 24 of the 26
questions, so its hit@5 is 24 / 26 = 92%. It has a right chunk in first place for 20 of them: hit@1 = 20 / 26 = 77%.

**"Do these two lists share anything?" in Python.** You know `&` from chapter 1: it keeps what two sets have in common. An
empty set counts as false, so the result can stand in an `if`:

```python
>>> {"gaur", "boar"} & {"boar", "tiger"}
{'boar'}
>>> bool({"gaur", "boar"} & {"boar", "tiger"}), bool({"gaur"} & {"tiger"})
(True, False)
```
:::

:::step{type=task task=hit_rate title="Your turn: hit rate at k" file="12-evaluation/fieldbook.py" line="384-389"}
**The goal:** `hit_rate(results, expected, k=5)` returns the share of the questions that are a hit, a number between 0 and 1.
`results` has one list of ids per question, best first (an empty list when the search found nothing). `expected` has one list of right
ids per question, in the same order.

| Call | Gives | Why |
|---|---|---|
| `hit_rate([["a", "b"], ["c"]], [["b"], ["d"]], k=2)` | 0.5 | the first question is a hit, the second is not |
| `hit_rate([["a", "b"], ["c"]], [["b"], ["d"]], k=1)` | 0.0 | b is only second, and k=1 looks at first place alone |
| `hit_rate([["x", "y", "z"]], [["z", "w"]], k=3)` | 1.0 | one of the two right ids is enough |
| `hit_rate([["a", "b"]], [["a", "b"]], k=2)` | 1.0 | finding both does not count twice: a question is a hit or it is not |

Two traps: `got[k]` is one single id, and `got[:k]` is the first k of them. And comparing two lists with `==` is true only when
they are exactly the same, which almost never happens here.

Write it in `12-evaluation/fieldbook.py`. Then try three rows of the table:

```bash run
cd /workspace/12-evaluation
python - <<'EOF'
from fieldbook import hit_rate
print(hit_rate([["a", "b"], ["c"]], [["b"], ["d"]], k=2))
print(hit_rate([["a", "b"], ["c"]], [["b"], ["d"]], k=1))
print(hit_rate([["a", "b"]], [["a", "b"]], k=2))
EOF
```

```text
0.5
0.0
1.0
```

When all three are right, press **Check**.
:::

:::step{type=concept title="Mean reciprocal rank" file="12-evaluation/fieldbook.py" line="392-396"}
Hit rate at 5 does not care whether the right chunk is first or fifth. But first place matters: chapter 11's gate looks
only at the first source's score, and if the right chunk is always first, you can send the model fewer sources. The
**reciprocal** of a number is 1 divided by it, so the reciprocal of a rank is 1 for first place, 1/2 for second, 1/3 for third.
**Mean reciprocal rank** (MRR) is the average of that over all questions, with 0 for a question whose right chunk never
appears. It rewards putting the right chunk first:

:::trace{title="MRR over four questions"}
| question | first right id at position | reciprocal rank |
|---|---|---|
| 1 | 1 | 1/1 = 1.00 |
| 2 | 3 | 1/3 = 0.33 |
| 3 | 2 | 1/2 = 0.50 |
| 4 | not found | 0 |
| MRR | | (1.00 + 0.33 + 0.50 + 0) / 4 = 0.46 |
:::

Only the **first** right id counts: a question with right ids at positions 2 and 3 scores 1/2, not 1/2 + 1/3. An MRR of
1.0 means the right chunk was always first.

**Stopping at the first one in Python.** `break` leaves the loop at once, as in chapter 4. Here a week of camera photos is searched
for the first big cat:

```python
>>> week = ["deer", "boar", "tiger", "deer", "tiger"]
>>> for day, animal in enumerate(week, start=1):
...     if animal in ["tiger", "leopard"]:
...         print("the first big cat came on day", day)
...         break
...
the first big cat came on day 3
```

Without `break` it would report day 5 as well.
:::

:::step{type=task task=mrr title="Your turn: mean reciprocal rank" file="12-evaluation/fieldbook.py" line="392-396"}
**The goal:** `mrr(results, expected)` returns the mean reciprocal rank over all questions, a number between 0 and 1. The two
arguments are the same as for `hit_rate`.

| Call | Gives | Why |
|---|---|---|
| `mrr([["a", "b"], ["c", "d"]], [["b"], ["x"]])` | 0.25 | (1/2 + 0) / 2: the second question found nothing, and it still counts |
| `mrr([["q", "a", "b"]], [["a", "b"]])` | 0.5 | a is the first right id, in second place. b does not add anything |
| `mrr([["a"], ["b"]], [["a"], ["b"]])` | 1.0 | always first |

Positions start at 1 here, not at 0 as they usually do in Python.

Write it in `12-evaluation/fieldbook.py`. Then try the first two rows:

```bash run
cd /workspace/12-evaluation
python - <<'EOF'
from fieldbook import mrr
print(mrr([["a", "b"], ["c", "d"]], [["b"], ["x"]]))
print(mrr([["q", "a", "b"]], [["a", "b"]]))
EOF
```

```text
0.25
0.5
```

When both are right, press **Check**. Then measure all four pipelines. The script lets the reranker read candidates for all 26
questions, so give it about 20 seconds:

```bash run
cd /workspace/12-evaluation && python evaluate.py
```
:::

:::step{type=try title="Four pipelines, 26 questions"}
This is what `evaluate.py` prints:

```text
26 questions

pipeline                        hit@1  hit@5    MRR   ms/q
keywords (chapter 1)              50%    77%   0.62      1
    missed: What should I do if a big cat is right in front of me on the trail?
    missed: What did CT-112 record?
    missed: When is the park shut because of the rains?
    missed: Is it all right to cook dinner at the gate in March?
    missed: Can tourists get out of the jeep to take photos?
    missed: What time does the morning safari start?
dense (chapter 3)                 77%    92%   0.85      5
    missed: What did CT-112 record?
    missed: Which report mentions CT-104?
hybrid (chapter 9)                58%    92%   0.74      6
    missed: Is it all right to cook dinner at the gate in March?
    missed: Can tourists get out of the jeep to take photos?
hybrid + rerank (chapter 10)      88%   100%   0.94    385
```

The percentages and MRR are the same on every run. The times (ms/q, milliseconds a question) are from the lab machine's
2 CPUs and change a little from run to run.

:::diagram{name="rag-eval"}
The real results of `evaluate.py`: for each pipeline, how often the right chunk came first (hit@1) and how often it was in
the top five (hit@5), out of 26 questions.
:::

The misses (outside the top 5) tell the story of the whole course:

1. **Keywords** miss the questions asked in other words ("big cat", "shut because of the rains", "cook dinner") and,
   surprisingly, CT-112. Chapter 1's word counting gives every shared word one point. For "What did CT-112 record?" seven
   chunks share exactly one word: six say "record" or "did", and only R-0301 says "ct-112". Ties keep the documents'
   order (manual sections before reports), so five manual sections come first and R-0301 is 6th, just outside the top 5.
   BM25's rarity weighting exists for exactly this.
2. **Dense** search misses only the two **code** questions.
3. **Hybrid** brings both codes into the top 5 (2nd place each), but loses two questions asked in other words, the RRF
   effect from chapter 9, and its hit@1 **drops** from 77% to 58%: fusion rewards chunks that are fairly high in both
   lists, and that pushed six right answers out of first place.
4. **Hybrid + rerank** misses nothing in the top 5 and is right first time for 88% of the questions, with the best MRR
   (0.94). It is also **about 70 times slower** than dense search: about 0.4 seconds a question against about 5 ms.

So, with numbers:

| If Fieldbook needs | Choose | Because |
|---|---|---|
| the best answers, and a ranger can wait half a second | hybrid + rerank | 100% at 5, 88% first time |
| instant results (search as you type) | dense | 92% at 5 in about 5 ms, but codes need a fallback, such as your `best_of_both` from chapter 9 |
| never hybrid alone | | on these questions it is worse than dense at first place |

Fieldbook uses hybrid + rerank. Notice the third row: without this table, hybrid search "obviously" looked like an
improvement. These conclusions hold for these 26 questions and these documents; with your own data, run the same table.
:::

:::step{type=predict title="Guess first"}
:::question
You add 10 more questions, all about camera trap codes. What happens to the gap between dense and hybrid?
:::
- [ ] It stays the same, because an average does not move when you add questions
- [x] Hybrid gains on dense, because codes are where BM25 helps
- [ ] Dense gains on hybrid, because the meaning of a code is what an embedding stores
:::explain
On the three code questions already in the set, hybrid moved two right answers from 7th and 14th (dense) to 2nd. More
such questions would raise hybrid's hit@5 against dense. Which pipeline wins depends on the questions you test with,
which is why the golden set must look like real use.
:::
:::

:::step{type=try title="A better question before the search?" file="12-evaluation/rewrite.py" line="14-31"}
Hybrid search misses two questions, the dinner at the gate and the jeep. In both, the ranger's words are not the manual's words: the
ranger says *tourists* and *jeep*, the manual says *visitors* and *vehicle*. The reranker repairs this **after** the search, because
it reads the texts.

You can also try to repair it **before** the search. A language model writes the question again in better words, and the search gets
the new text. This is called **query rewriting**.

Does it help? You now have the tools to find out. `rewrite.py` rewrites all 26 questions with one call to the model and measures
again. Its instruction asks for a full question in the words of the manual. It also lists the titles of the manual's 31 sections, so
that the model knows these words.

```bash run
cd /workspace/12-evaluation && python rewrite.py
```

```text
pipeline                          hit@1  hit@5    MRR
hybrid, as asked                    58%    92%   0.74
hybrid, rewritten                   73%   100%   0.85
hybrid + rerank, as asked           88%   100%   0.94
hybrid + rerank, rewritten          88%   100%   0.94

Questions whose right chunk was, or is now, outside the first five:
  Is it all right to cook dinner at the gate in March?
    -> Is cooking dinner at a gate allowed in March during the fire season?
    the right chunk was in place 9, and is now in place 1
  Can tourists get out of the jeep to take photos?
    -> Are tourists allowed to get out of a safari vehicle to take photographs?
    the right chunk was in place 8, and is now in place 2
```

Two things to read here:

1. **Rewriting repairs hybrid search.** With "vehicle" in place of "jeep", the right section comes up. Nothing is missed any more, and
   the MRR rises.
2. **With the reranker it changes nothing.** The last two rows are equal. The reranker reads the first 20 chunks, and the right one was
   always among them, so it had repaired both questions already.

And rewriting has a price: one more call to the model before every search, about a second. The reranker takes 0.4 seconds and no
call. So Fieldbook does not rewrite.

**The instruction decides.** `rewrite.py` knows three more ways. We ran every way three times or more. This is what they do to hybrid
search:

| Command | What the search gets | hit@1 | hit@5 | MRR |
|---|---|---|---|---|
| (no rewriting) | the ranger's question | 58% | 92% | 0.74 |
| `python rewrite.py` | a full question in the manual's words | 73 to 81% | 96 to 100% | 0.83 to 0.89 |
| `python rewrite.py short` | a search query of a few words | 46 to 50% | 96% | 0.65 to 0.67 |
| `python rewrite.py expand` | the question and a few related words (**query expansion**) | 65 to 73% | 100% | 0.78 to 0.84 |
| `python rewrite.py answer` | an invented answer (**HyDE**) | 73 to 77% | 96 to 100% | 0.82 to 0.85 |

- The numbers move because the model does not choose the same words every time. Once it left the jeep a jeep, and that section came
  only from 8th place to 7th.
- **Short** looks like what people type into a search engine. At first place it is worse than no rewriting at all, because words that
  helped are gone.
- **HyDE** (hypothetical document embeddings, a paper from 2022) sounds strange. The model invents an answer, and the search looks for
  chunks that are like it. In one run it wrote "Cooking at the gate is not permitted in March; use the designated staff kitchen."
  The manual has no such kitchen. Still, the sentence sounds like the manual, and it brought the right section from 9th place to 2nd.
  Such an answer is only for the search. Never show it to anybody.

**When is it worth its price?** When the first search does not find the right chunk at all, because a reranker can only sort what it
gets. And in a conversation: "And how far from elephants?" says little without the question before it, so the program first makes a
whole question of it.

One warning about our own numbers. We tried several instructions on the same 26 questions that we measure with, and kept the best one.
That is tuning to the test. Before you trust such a winner, measure it again on new questions.
:::

:::step{type=try title="Are the answers right, too?" file="12-evaluation/check_answers.py" line="23-43"}
Hit rate and MRR measure the search. The ranger reads the answer, and an answer can be wrong although the right chunk was found.
`check_answers.py` looks at the answers themselves, in two ways:

| Question | Who checks it | Price |
|---|---|---|
| Do the cited numbers exist, and is a right chunk among them? | code: `citation_problem` finds the marks like [2] and compares | nothing |
| Do the sources say what the answer says? | a language model: `judge` | one call for every answer |

An answer is **faithful** when its sources support every statement in it. Code cannot see that: "at least 20 metres away [1]" has a
perfect citation and a wrong number. A model can compare the two texts. A model in this role is called **an LLM as a judge**. For every
statement ours first copies what the source says, and only then decides.

A judge makes mistakes, too. So the script tests it first, on four answers that we wrote and whose faults we know:

```bash run
cd /workspace/12-evaluation && python check_answers.py
```

```text
First the checks themselves, on four answers that we wrote.
How far should I stay from a wild bison?
  Stay at least 50 metres away. [1]
    citations: good
    judge: supported
  Stay at least 20 metres away. [1]
    citations: good
    judge: NOT supported
      answer: Stay at least 20 metres away.
      source: Keep at least 50 metres away
  Stay at least 50 metres away.
    citations: cites nothing
    judge: supported
  Stay at least 50 metres away, and blow your whistle to warn it. [1]
    citations: good
    judge: NOT supported
      answer: Blow your whistle to warn it.
      source: nothing about it

Now Fieldbook's own answers.
When do elephants pass through the southern beats?
  Elephants pass through the southern beats, B-05 to B-07, between October and January [1].
    citations: good
    judge: supported
What should the crew do when the treetops are burning?
  Do not fight the fire. Move everyone to a fire line or burnt area and wait for the fire to reach it. [1]
    citations: good
    judge: supported
What should I do if a big cat is right in front of me on the trail?
  If it’s a tiger, stand still, face it, and don’t run, crouch, or turn your back; back away slowly while it
  watches and leave it a clear path to move away. [1] If it’s a leopard, keep your distance and don’t crowd or
  try to drive it away; report the sighting to Vanrai Base. [4][5]
    citations: good
    judge: NOT supported
      answer: If it’s a leopard, keep your distance and don’t crowd or try to drive it away; report the
      sighting to Vanrai Base.
      source: Leopards live close to the buffer zone villages and hunt dogs, goats and calves at night. They
      are seen far more often than tigers. If a leopard is seen inside a village, keep people back, do not try
      to drive it away with crowds or stones, and call Vanrai Base.

3 answers: 3 with good citations, 2 supported by their sources
```

**Our four answers.** The two checks find different faults. The wrong distance and the invented whistle have a good citation, and only
the judge sees them. The answer without a citation is true, and only the code complains.

**The big cat.** Here the checks found a real fault in Fieldbook. The manual has a rule for meeting a tiger, and one for a leopard
**inside a village**. For a leopard on a trail it has only the general advice for all animals. The model did not say so. It stretched
a rule that it had, and used the village rule on the trail. The search was right and the citations were right, so only the judge
noticed.

Even at temperature 0 the model does not give the same answer every time. We asked this question 24 times, and 18 answers had such a
fault. The other six spoke only about the tiger, which is fine, and the judge has nothing to object to. If you see one of these, run
the script again. (One run makes 10 calls and uses about 6,400 tokens. You have 200,000 a day, for all courses and the tutor together.)

**Repair it, and measure again.** Open `fieldbook.py` in this chapter's folder and find `GROUNDED`. Put these two sentences in front of
"If the sources do not contain the answer", with a space between the sentences:

```text
A rule in a source holds only for the animal, place and time that it names. Say so when the question is about something else.
```

Save the file and run the script again. Our last answer became this:

```text
What should I do if a big cat is right in front of me on the trail?
  If it is a tiger, stand still, face it, and do not run, crouch, or turn your back; back away slowly while it
  watches you, leaving it a clear path to move away. [1] The guidance for a leopard applies to one seen inside
  a village, not a big cat on a trail. [5] I could not find trail-encounter instructions for other big cats in
  the Fieldbook.
    citations: good
    judge: supported
```

Now the ranger reads what the manual says, and also what it does not say. We asked 24 times with the new instruction, too, and no
answer had the fault. (Every chapter has its own `fieldbook.py`, and the one of chapter 13 still has the old instruction. Put the two
sentences there, too, if you want to keep them.)

`python check_answers.py all` checks the answers to all 26 questions. It makes 52 calls and uses about 34,000 tokens, a sixth of what you
have for a day. It takes a minute or two, and it shows only the answers in which one of the checks found a fault, so the terminal stays
quiet until the end. Our result with the new instruction: all 26 answers cited a right chunk, and the judge accepted all 26.

But do not trust a judge blindly. The version before this one was wrong about 7 of 48 big cat answers: it let 2 faulty ones pass, and
it objected to 5 good ones. "Go deeper" tells how we made this one.

It also cannot tell you whether an answer is complete, or whether it is the answer to the question. The LabBox course "Evals and
observability" goes on there, in chapter 11 "Writing a judge", chapter 12 "Judging the judge" and chapter 16 "Faithful is not correct".
:::

:::step{type=history title="Measuring search, from Cranfield to RAG"}
:::before{title="Opinions"}
Early retrieval systems were judged by demonstrations and by their builders' confidence. Two systems could not be
compared, because nobody had tested them on the same questions.
:::

In the **1960s** Cyril Cleverdon at the College of Aeronautics in Cranfield, England, ran the **Cranfield experiments**:
about 1,400 documents on aeronautics, a set of questions, and people's judgements of which documents answered which
question. For the first time, indexing methods were compared on the same test collection with numbers, and some cherished
methods lost. In **1992** the US National Institute of Standards and Technology started **TREC**, a yearly evaluation that gave
researchers shared collections and measures; mean reciprocal rank was used there to score question answering (**1999**).
RAG brought the same practice to new teams, along with tools that use a language model to judge answers (RAGAS, **2023**).

:::solved
**Decisions by numbers.** A golden set turns "it feels better" into "hit@1 went from 77% to 88%" (dense to hybrid +
rerank, in this chapter), and catches the change that quietly made things worse.
:::

:::timeline
- **1960s** The Cranfield experiments.
- **1992** TREC begins.
- **1999** MRR scores question answering at TREC.
- **2023** RAG evaluation tools.
:::

The entrance of the US National Institute of Standards and Technology, which has run TREC, the yearly test of search systems, since 1992.

:::photo{src="/lesson-images/rag/nist.webp" alt="A blue sign for the National Institute of Standards and Technology at a gate, with trees behind" credit="G. Edward Johnson" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File%3ANIST_sign_Gaithersburg_MD_2026-10-21_10-03-45.jpg"}
Gate A of NIST in Gaithersburg, Maryland.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A pipeline has hit@5 of 100% and MRR of 0.4. What does that tell you?
:::
- [x] The right chunk is always among the first 5, but often not first
- [ ] The right chunk is missing from the first 5 for 60% of the questions
- [ ] The right chunk comes first for 40% of the questions and never appears for the rest
:::explain
A hit@5 of 100% says that it is always there. An MRR of 0.4 is what you get when the first right chunk is usually second or
third (1/2 = 0.5, 1/3 = 0.33). A reranker could put more of them first.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must the golden set use the users' own words?
:::
- [ ] Because the embedding model has learned from questions in everyday language only
- [ ] Because everyday questions are shorter, and the test then runs faster
- [x] Because questions in the documents' words are easy and hide failures
:::explain
"How often do camera trap batteries need replacing?" is easy, because the manual uses the same words. "How often do the trail
cameras need new cells?" is the real test. If all your questions are of the easy kind, every pipeline looks good, and your users
find the failures for you.
:::
:::

:::step{type=deep-dive title="Go deeper: evaluating a RAG system"}
**How this chapter's judge was made.** The instruction in `JUDGE` is our fifth. We tested each one on answers whose faults we knew:

| The judge had to | What went wrong |
|---|---|
| name the statements that no source supports | it objected to a sentence that does stand in a source |
| copy the source's words for every statement | for "at least 20 metres away" it copied "at least 50 metres away", and let it pass |
| copy the words, then decide | it objected to the honest remark that the sources say nothing about a leopard on a trail |
| do the same, but accept a remark that the sources do not cover something | it objected to another harmless remark: "The guidance depends on which big cat it is." |
| do the same, but accept every honest remark about the sources | nothing: it was right about all 45 test answers |

Test your judge like this, and again after every change of its instruction or its model.

**More to ask about an answer.** Is it an answer to the question (**relevance**)? Does it leave out something important? For these a
judge also gets a good answer written by a person, and compares. Libraries such as RAGAS bring ready-made judges. Whatever you use,
let people grade a sample of the same answers, and see how often the judge agrees with them.

**Build the golden set from real questions.** Log what users ask (with permission), pick a few hundred, and have someone
who knows the documents mark the right chunks. Before you have users, a model can write questions from your chunks. Ask for everyday
words, and read every question: it easily repeats the chunk's own words, and then the test is too easy.

**Other measures you will meet.** **Recall at k**: how many of all the right chunks are among the first k. **Precision at k**: how
many of the first k are right. When a question has one right chunk, as most of ours do, recall at k is the same as a hit. **nDCG**
also looks at the order, and it can use grades such as "right" and "half right". "Evals and observability" calculates all of them in
chapter 15.

**Run it on every change.** Chunking, model, prompt, index settings: put the evaluation in your tests, and refuse changes
that lower the numbers, as you would refuse a change that makes a test fail.

**Watch the misses, not just the averages.** The list of missed questions above taught more than the four numbers.
:::

:::step{type=recap}
You can now:

- build a golden set of questions with known right chunks;
- compute hit rate at k and mean reciprocal rank;
- compare retrieval pipelines on the same questions and read their misses;
- choose a pipeline with numbers, including its cost in time;
- try an idea such as query rewriting, and keep it only when the numbers say so;
- check an answer's citations in code, and let a model judge whether the sources support it, after you have tested that judge.

Next, chapter 13: Fieldbook as a web service.

:::photo{src="/lesson-images/rag/rag-12-notes.webp" alt="Handwritten notes about evaluation: A golden set: test questions with known right chunks. Write the questions in the users' own words. Hit rate at k: is a right chunk in the first k? MRR: one over the rank of the first right chunk, averaged. Read the misses, not only the averages. Choose with numbers, and weigh the time too." ai="true"}
One page of notes for this chapter.
:::
:::
