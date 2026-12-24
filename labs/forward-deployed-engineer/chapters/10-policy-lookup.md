:::step{type=story title="Is that in the policy?"}
Adjusters spend part of every day answering one kind of question: "is this covered?". A cracked windscreen: does the
deductible apply? A stolen scooter: what must the customer send? The answers are in Deccan Shield's **policy wording**,
the legal text of the policy, in your project as `data/policy_wording.md`, fourteen numbered clauses:

```text
C1 | Own damage | We pay for loss of or damage to the insured vehicle caused by accident, fire, explosion, lightning, flood, storm, hailstorm, earthquake or landslide.
C2 | Theft | We pay for theft of the insured vehicle. A police complaint (FIR) must be filed within 48 hours of discovering the theft, and a copy sent with the claim.
C3 | Deductible | Every own damage claim bears a compulsory deductible: Rs 1,000 for two-wheelers and Rs 2,000 for private cars. We pay the assessed loss minus the deductible.
...
```

Meera's legal team has one rule for anything that answers these questions: **every answer must point to the clause it
came from**, so a person can check it in seconds. A confident answer without a source is worse than no answer, because it
will be believed.

In this chapter Claimdesk finds the clauses a question is about, gives only those to the model, and checks that the
answer cites them, and only them.

:::mission
Find the clauses that match a question, give only those to the model, and check that every citation in its answer is
real.
:::
:::

:::step{type=concept title="Find first, then answer from what you found" file="10-policy-lookup/lookup.py" line="37-42"}
A model on its own answers from what it learned in training: general motor insurance, from many countries and many
insurers. That is exactly the wrong source here. Deccan Shield's deductible is Rs 1,000 for two-wheelers; another
insurer's may be Rs 500.

So the answer is built in two steps:

1. **Retrieve**: find the few clauses that are about the question.
2. **Generate**: give the model the question and only those clauses, and ask it to answer from them, citing each one.

This pattern is called **retrieval-augmented generation**, usually shortened to **RAG**. Sending three clauses instead of
all fourteen also makes every call cheaper (input tokens, chapter 8) and the answer easier to check.

How do you find the right clauses? The simplest method that can work: count the **meaningful words** a clause shares with
the question. `words()` (already written) lower-cases a text, keeps words of 4 letters or more, and drops very common
ones like "what" and "which" (the `STOP` set), so only words that say something are left.

Here is the real trace for one question. Its meaningful words are `cracked`, `windscreen`, `paid`, `without`, `deductible`:

:::trace{title='Scoring clauses for: Is a cracked windscreen paid without the deductible?'}
| clause | shared words | score | note |
|---|---|---|---|
| C4 Glass | windscreen, paid, without, deductible | 4 | the best match |
| C3 Deductible | deductible | 1 | one word in common |
| C9 Valid licence | without | 1 | ties with C3; C3 comes first in the wording |
| C1, C2 and the rest | none | 0 | left out |
:::

So `find_clauses` returns `['C4', 'C3', 'C9']`: the right clause first, and two weaker ones that do no harm because
the model is told to use only what answers the question.
:::

:::step{type=history title="Finding the right page"}
:::before{title="Before: reading everything"}
Before search engines, finding the passage that answered a question meant knowing the document, or reading it.
:::

In 1972 the British computer scientist **Karen Spärck Jones** published "A statistical interpretation of term specificity
and its application in retrieval". Her idea: a word that appears in few documents tells you more than a word that appears
in all of them. Weighting words this way, later called **inverse document frequency**, became part of almost every search
engine. Our `STOP` set is the crude version of her idea: words in nearly every sentence say nothing.

This is Karen Spärck Jones, photographed in 2002 outside the University of Cambridge Computer Laboratory, where she
worked for most of her career. Every time a search engine ranks a page because it shares your **rare** words, it is using
her idea. `find_clauses` in this chapter is simpler: every shared word counts one point, rare or not.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-sparck-jones.webp" alt="A woman with short white hair and glasses, in a red jacket, smiling, outdoors." credit="University of Cambridge (uploaded by Markus Kuhn)" license="CC BY 2.5" source="https://commons.wikimedia.org/wiki/File:Karen_Sp%C3%A4rck.jpg"}
Karen Spärck Jones (1935 to 2007), in summer 2002.
:::

In 2020 Patrick Lewis and colleagues at Facebook AI Research, University College London and New York University published
"Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks", combining a retriever with a language model and
naming the pattern **RAG**. It became the standard way to make a model answer from a company's own documents.

:::solved
Answer from the right source, and show it: search narrows the text, the model writes the answer, citations make it
checkable.
:::

:::timeline
- **1972** Spärck Jones describes term specificity (inverse document frequency).
- **1990s** Weighted keyword search powers early web search engines.
- **2020** Lewis and colleagues name retrieval-augmented generation.
- **Today** Most enterprise AI assistants answer from retrieved documents, with citations.
:::

:::funfact
Spärck Jones is often quoted as saying "computing is too important to be left to men". She spent much of her career
encouraging women into the field.
:::
:::

:::step{type=example title="Worked example: score, filter, sort"}
This is only to read; it is not in your project. Ranking notes by shared words with a question:

```python
def words(text):
    return {w for w in text.lower().split() if len(w) >= 4}

notes = {"N1": "monsoon parking rules", "N2": "flood claims need photos",
         "N3": "office timings"}
q = words("do flood claims need photos")
scored = [(len(q & words(t)), nid) for nid, t in notes.items()]
ranked = sorted((s for s in scored if s[0] > 0), key=lambda s: -s[0])
print([nid for _, nid in ranked[:2]])  # ['N2']
```

- `q & words(t)` is the **intersection** of two sets: the words in both. `len(...)` counts them.
- `(score, id)` pairs keep the id with its score.
- `s[0] > 0` drops notes that share nothing: returning an unrelated note is worse than returning none.
- `key=lambda s: -s[0]` sorts by score, highest first. Python's `sorted` is **stable**: equal scores stay in their original
  order, so ties are decided by the wording's order, every time.
- `ranked[:2]` keeps at most k.
:::

:::step{type=predict title="Guess first"}
:::question
The question "Do we pay for a puncture?" shares no meaningful word with any clause. What should `find_clauses` return?
:::
- [x] An empty list
- [ ] The first three clauses, so that the model always has something to read
- [ ] All fourteen clauses, so that the model can look for itself
:::explain
Returning unrelated clauses invites the model to stretch them into an answer. An empty list lets Claimdesk say plainly that
nothing was found. (Clause C12 is actually about tyres. The last try step shows why keywords missed it, and whether sending
all fourteen clauses would have helped.)
:::
:::

:::step{type=try title="Nothing found yet"}
```bash run
cd /workspace/10-policy-lookup && python lookup.py
```

```text
Q: Is a cracked windscreen paid without the deductible?
   clauses: []
   answer: 
   cited: [] ok: False
Q: My scooter was stolen. What must I send?
...
```

No clauses, no answer. Write the search first.
:::

:::step{type=task task=find_clauses title="Your turn: find the clauses a question is about"}
Write `find_clauses(question, clauses, k=3)` in `lookup.py`. It returns the ids of the clauses that share the most meaningful
words with the question.

- `clauses` maps each id to a pair, the title and the text: `clauses["C4"]` is `("Glass", "Breakage of windscreen ...")`. A
  shared word may stand in either of them.
- The best clause comes first. Clauses with the same score keep the order of the wording.
- A clause that shares no word is left out, and at most `k` ids come back.

| Question | Result |
|---|---|
| Is a cracked windscreen paid without the deductible? | `['C4', 'C3', 'C9']` |
| My scooter was stolen. What must I send? | `['C2', 'C5']` |
| Do we pay for a puncture? | `[]` |

The helper `words()` (line 32) is already written. No model is needed yet, so you can try your search as often as you like:

```bash run
cd /workspace/10-policy-lookup && python -c "from lookup import *; clauses = load_clauses(); print(find_clauses('Is a cracked windscreen paid without the deductible?', clauses)); print(find_clauses('Do we pay for a puncture?', clauses))"
```

```text
['C4', 'C3', 'C9']
[]
```

Press **Check**.
:::

:::step{type=concept title="Answers you can check" file="10-policy-lookup/lookup.py" line="45-53"}
Now the answer. The system message (lines 11 to 14) gives the model three rules: use only the clauses given, cite each one
as `[C4]`, and if they do not answer the question, say exactly `Not in the policy wording.`

The user message carries the question and the found clauses, one per line with its id:

```text
Question: Is a cracked windscreen paid without the deductible?

Clauses:
[C4] Glass: Breakage of windscreen or windows is covered under own damage. Glass-only claims are paid without the deductible.
[C3] Deductible: Every own damage claim bears a compulsory deductible: ...
[C9] Valid licence: We do not pay for loss or damage while the vehicle was driven by a person without a valid driving licence.
```

Then **Claimdesk checks the model**, instead of trusting it. It finds every clause that the answer cites, and compares them
with the clauses that were sent.

A pattern finds the citations. Here is the library's assistant, which cites shelves as `[S7]` (only to read):

```python
answer = "Both are on the first floor [S7], the atlas too [S2] [S7]."
found = re.findall(r"\[(S\d+)\]", answer)
print(found)                            # ['S7', 'S2', 'S7']

shown = ["S2", "S7", "S9"]              # the shelves that the assistant was given
print(all(s in shown for s in found))   # True
print(all(s in shown for s in []))      # True, although nothing was cited
```

- In the pattern, `\[` means a real bracket and `\d+` means one or more digits. `findall` returns what is inside the round
  brackets, for every match, repeats included.
- The last line is a trap: `all` of an empty list is `True`. "Nothing was wrong" is not the same as "something was right".

So `ok` needs two things: the answer cites **something**, and every citation is a clause it was **given**. An answer that
cites `[C12]` when C12 was not sent cannot be checked: the model made the citation up, or remembered it from elsewhere.

On the screen, `ok` becomes a small mark next to the answer: "cites a clause it was given", or "no clause to check, verify this
answer".

**What `ok` does not say.** It proves that the pointer is real. It does not read the clause. Suppose the model answers
`No, a cracked windscreen is never paid. [C4]`. C4 was sent, so `ok` is `True`, and yet C4 says the opposite. That is why the
mark must not say "correct" or "checked". Two things catch such an answer: the adjuster, who opens C4 and reads two sentences,
and tests with known right answers, which you build in chapters 14 and 15.
:::

:::step{type=task task=cited_answer title="Your turn: an answer that cites its clauses"}
Write the rest of `cited_answer(question, clauses, openai=None)`. The found ids are already in `ids`.

1. Ask the model (`MODEL`, `temperature=0`, `SYSTEM` as the system message). The user message has the question and then the
   found clauses, one per line, as shown above: `[C4] Glass: Breakage of windscreen ...`. The client works as in chapter 8.
2. Return a dict with three keys: `"answer"`, the model's text; `"cited"`, the clause ids in the answer, in order and
   without repeats; and `"ok"`.

For the windscreen question, C4, C3 and C9 are sent. Then:

| The model answers | `cited` | `ok` |
|---|---|---|
| Glass-only claims are paid without the deductible [C4], unlike others [C3] [C4]. | `['C4', 'C3']` | `True` |
| Yes, glass is always covered [C12]. | `['C12']` | `False` |
| Glass is paid without the deductible [C4], and tyres are not covered [C12]. | `['C4', 'C12']` | `False` |
| Yes, it is covered. | `[]` | `False` |
| No, a cracked windscreen is never paid. [C4] | `['C4']` | `True` (the pointer is real, the sentence is wrong) |

You can try your function before any real model answers. `pretend.py` in your folder puts a pretend model in its place, which
"answers" with the text that you write:

```bash run
cd /workspace/10-policy-lookup && python pretend.py model "Yes, glass is always covered [C12]." "No, a cracked windscreen is never paid. [C4]"
```

```text
{'answer': 'Yes, glass is always covered [C12].', 'cited': ['C12'], 'ok': False}
{'answer': 'No, a cracked windscreen is never paid. [C4]', 'cited': ['C4'], 'ok': True}
```

Then ask the real model:

```bash run
cd /workspace/10-policy-lookup && python -c "from lookup import *; print(cited_answer('My windscreen is cracked. Is there a deductible?', load_clauses()))"
```

```text
{'answer': 'No. A glass-only windscreen claim is paid without the deductible. [C4]', 'cited': ['C4'], 'ok': True}
```

(The same answer in three of our three runs; yours may use other words.) The real model behaves well here, so you will hardly
see `False`. That is why the check uses a pretend model too, with answers like those in the table. Press **Check**.
:::

:::step{type=try title="Four questions, four honest results"}
Now with the real model:

```bash run
cd /workspace/10-policy-lookup && python lookup.py
```

```text
Q: Is a cracked windscreen paid without the deductible?
   clauses: ['C4', 'C3', 'C9']
   answer: Yes. Glass-only windscreen claims are paid without the deductible. [C4]
   cited: ['C4'] ok: True
Q: My scooter was stolen. What must I send?
   clauses: ['C2', 'C5']
   answer: Send a copy of the police complaint (FIR) filed within 48 hours of discovering the theft, and report the claim within 7 days of the incident. If you report it late, explain the delay. [C2] [C5]
   cited: ['C2', 'C5'] ok: True
Q: Do we pay for a puncture?
   clauses: []
   answer: Not in the policy wording.
   cited: [] ok: False
Q: Does the policy cover a medical check-up for the driver?
   clauses: ['C11', 'C6', 'C8']
   answer: Not in the policy wording.
   cited: [] ok: False
```

(Your sentences may differ a little. In our four runs the clauses, the citations and the `ok` values were always these.)

The first two are what Meera's legal team wanted: correct, short, with the clause. But look at **why** the theft clause was
found. "Stolen" is not the word "theft", and "send" is not "sent". The only word that the question shares with C2 is "must".
That was luck.

The last one is good behaviour: the clauses shared only general words ("cover", "policy", "driver") with the question, and
the model refused to stretch them.

The puncture is the instructive failure. Clause **C12** says Deccan Shield does not pay for "tyres damaged without other
damage", which answers the question. But the question says "puncture" and the clause says "tyres": no shared word, so
nothing was retrieved, and Claimdesk honestly said "not in the policy wording". Honest, and wrong. Keyword search cannot
know that a puncture is about a tyre.

Would it help to send all fourteen clauses every time, with no search at all? Test it. `pretend.py` can also stand in for the
search: you name the clauses, and the real model answers. First all fourteen, then three, with C12 among them:

```bash run
cd /workspace/10-policy-lookup && python pretend.py search all; python pretend.py search C12 C1 C7
```

```text
{'answer': 'Not in the policy wording.', 'cited': [], 'ok': False}
{'answer': 'We do not pay for a puncture if the tyre is damaged without other damage to the vehicle. [C12]', 'cited': ['C12'], 'ok': True}
```

In both runs the model had C12 in front of it. Among fourteen clauses it overlooked C12 in all eight of our runs; among three it
used C12 in all six. So more text is not safer, not even when it is short. What this question needs is a better search, one that
puts C12 near the top. "Go deeper" names it.

Notice also **how** you found that out: you replaced one part, kept the rest, and looked again. When an answer is wrong, do this
first. It tells you whether to repair the search or the instructions to the model.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The model answers "Glass is always covered [C12]", but C12 was not among the clauses sent. What should Claimdesk do?
:::
- [ ] Show it: the model may know this policy
- [x] Mark it as not ok, because that clause was never sent
- [ ] Accept it when the wording has a clause C12
:::explain
A citation is only useful if it can be checked against what was actually given. Here it cannot, so a person must verify.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why send only the best few clauses instead of the whole wording?
:::
- [ ] The model can read only about three clauses in one message
- [ ] The gateway refuses messages that are longer than a few lines
- [x] It costs less, and unrelated clauses cannot distract the model
:::explain
A real policy wording is dozens of pages, and you saw that even fourteen short clauses were enough to hide C12. Retrieval keeps
the input small and on topic; citations let a person check the answer.
:::
:::

:::step{type=deep-dive title="Go deeper: retrieval in production"}
**Embeddings.** The puncture problem is solved by searching by **meaning**: an embedding model turns text into numbers so
that "puncture" lands near "tyres". We tried it on our fourteen clauses with the gateway's embedding model: for the puncture
question C12 came first. The LabBox course "RAG and vector databases" teaches it in depth. Many teams combine both (keyword
and meaning), called **hybrid search**.

**BM25.** The standard keyword ranking in search engines (Elasticsearch, OpenSearch) builds on Spärck Jones's weighting,
and also accounts for how long each document is.

**Nothing found, nothing asked.** When `find_clauses` returns an empty list, our code still asks the model. You could answer
"Not in the policy wording." without a call, and save the money. Both are right; the check accepts both.

**Chunking.** Real wordings are long documents. They are split into passages (often by clause or section) before search;
the split decides what can be found.

**Measure retrieval separately.** If the right clause is not retrieved, no prompt can fix the answer. Chapter 14's golden
set can include questions with their correct clauses, so you measure search and answers apart.
:::

:::step{type=recap}
You can now:

- explain retrieval-augmented generation, and why answers must come from the customer's own documents;
- rank passages by shared meaningful words, leave out the ones that share nothing, and break ties the same way every time;
- give the model only the found clauses, and check that every citation in its answer is one it was given;
- say what that check proves (the pointer is real) and what it does not (that the sentence is right);
- replace one part with a pretend one to find out whether the search or the model is at fault;
- recognise the limits of keyword search (a puncture is about tyres, "stolen" is not "theft") and know what comes next.

Next, chapter 11: questions that need live data. "Is this policy in force today?" cannot be answered from the wording, so
the model gets a tool.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-10-notes.webp" alt="Handwritten notes about answering from the policy wording: Find the clauses first, then answer from them. Score clauses by the words they share. Leave out clauses that share nothing. Every answer must cite its clause. A citation to an unsent clause is not ok. Keywords miss synonyms: puncture is about tyres." ai="true"}
One page of notes for this chapter.
:::
:::
