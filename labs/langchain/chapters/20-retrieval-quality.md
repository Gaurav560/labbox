:::step{type=story title="Is the search any good?"}
Chapter 19 ended with a wrong answer from the right rule book, and the cause was the search: it brought half a rule, and a
heading in the place of the other half. Before changing anything (the size of the chunks, the threshold, a prompt) the co-op
needs a way to tell whether a change made the search **better or worse**, on its own questions. Otherwise every repair is a
guess, and a repair for one question can quietly break three others.

The tool is old and simple: a **golden set** of real questions, each with the document that should answer it, and a
number, the **hit rate**: how often the right document is among the first k results.

:::mission
Measure the search with a golden set and a hit rate, then improve it by giving every chunk its document's title. At the end,
ask chapter 19's question again.
:::
:::

:::step{type=history title="Testing search with known answers"}
:::before{title="Search judged by impression"}
In the 1950s library and documentation systems were judged by how they felt to the people using them. Nobody could say
whether a new indexing method was really better.
:::

In the **1960s** at the Cranfield College of Aeronautics, **Cyril Cleverdon** ran the **Cranfield experiments**: a fixed
collection of papers, a fixed set of questions, and for each question a list of the papers that answer it, judged by
people. Any indexing method could then be scored by how many right papers it found. In **1992** the US National
Institute of Standards and Technology started **TREC**, yearly search competitions on the same principle, which shaped
web search. A golden set for Navin is a tiny Cranfield collection.

:::solved
**Change, measure, keep or revert.** A number on fixed questions turns opinions about search into evidence.
:::

:::timeline
- **1960s** The Cranfield experiments.
- **1992** TREC.
- **2020s** Golden sets for RAG applications.
:::

The library of Cranfield University, the college where Cyril Cleverdon ran his experiments in testing search with known answers.

:::photo{src="/lesson-images/langchain/cranfield-library.webp" alt="The modern library building of Cranfield University, with large windows, seen from outside" credit="Cj1340" license="CC0" source="https://commons.wikimedia.org/wiki/File%3ACranfield_University_Library.jpg"}
Cranfield University Library.
:::
:::

:::step{type=concept title="A golden set and a hit rate" file="20-retrieval-quality/quality.py" line="4-13"}
`GOLDEN` has eight questions as members ask them, each with the file that answers it. Some are easy ("How much loan can I
get for 4 acres?"), some share no word with their rule ("Who can tell me what is wrong with my vines?"), and one is Marathi
in English letters.

**hit@k** is the share of questions whose expected file is among the first k results. Here it is by hand, for three questions:

| Question | Expected file | The first three results | hit@1 | hit@3 |
|---|---|---|---|---|
| How much loan can I get for 4 acres? | loans.txt | loans, loans, membership | yes | yes |
| What papers do I need to join? | membership.txt | loans, membership, spraying | no | yes |
| kanda thevaycha aahe, kiti paise lagtil? | storage.txt | membership, market, loans | no | no |
| **the share** | | | 1 of 3 = 0.33 | 2 of 3 = 0.67 |

In Python, "the first k" is a **slice**, and `in` asks whether something is in a list:

```python
found = ["loans.txt", "membership.txt", "spraying.txt"]
print(found[:2])                       # ['loans.txt', 'membership.txt']: the first two
print("membership.txt" in found[:2])   # True
print("membership.txt" in found[:1])   # False
```

`hit_rate` does not know anything about stores. It gets a **function**, `sources_for`, and calls it with a question to get the
files of the results, the best one first. So the same measurement works for any store, any way of cutting and any setting you
want to compare.
:::

:::step{type=task task=hit_rate title="Your turn: the hit rate" file="20-retrieval-quality/quality.py" line="16-19"}
`hit_rate(sources_for, golden, k)` returns 0.0, whatever the search does. Make it return the share of the golden questions that
are hits.

- `golden` is a list of pairs: a question, and the file that should answer it.
- `sources_for(question)` gives the files that the search found, the best one first.
- A question is a hit if its file is among the **first k** of them.

The result is a share, a number from 0 to 1, not a count and not a percentage.

The usual slip: `found[k]`, which is one single result, in place k. "Among the first k" needs the slice.

See it work before you press Check. This line has the three questions of the table above, with their results written down, so
no store and no model is needed:

```bash run
cd /workspace/20-retrieval-quality && python -c 'from quality import hit_rate; found = {"loan": ["loans.txt", "loans.txt", "membership.txt"], "join": ["loans.txt", "membership.txt", "spraying.txt"], "kanda": ["membership.txt", "market.txt", "loans.txt"]}; golden = [("loan", "loans.txt"), ("join", "membership.txt"), ("kanda", "storage.txt")]; print(hit_rate(found.get, golden, 1), hit_rate(found.get, golden, 3))'
```

```text
0.3333333333333333 0.6666666666666666
```

One of three, and two of three, as in the table.

Press **Check**.
:::

:::step{type=concept title="Chunks that say what they are about" file="20-retrieval-quality/quality.py" line="22-25"}
Look at one chunk from the middle of `loans.txt`: "To apply, bring the 7/12 land record, the member's passbook and an estimate
...". Apply for what? The word "loan" comes only later, and the heading "Crop loans" stands in another chunk. A person who
reads the file from the top knows it. The embedding of this one chunk does not.

The repair is simple: put the title of the document in front of every chunk. Then each piece carries its own context, for the
search and for the model. This is often called **contextual chunks**, and it costs a few words per chunk.

Here is the technique with something else, notices that should say which month they are from:

```python
notice = Document(page_content="The office closes at 13:00 on Saturday.", metadata={"month": "May", "board": "gate"})
text = f"{notice.metadata['month']}: {notice.page_content}"
better = Document(page_content=text, metadata=dict(notice.metadata))

print(better.page_content)     # May: The office closes at 13:00 on Saturday.
print(notice.page_content)     # The office closes at 13:00 on Saturday.
```

It makes a **new** Document and leaves the old one as it was. `dict(...)` copies the metadata, so that the two do not share one
dictionary. If you wrote `notice.page_content = text` instead, the old notice would be gone, for everyone who still uses it.

One more tool: `text.startswith("May")` is `True` if a text begins with those letters.
:::

:::step{type=task task=titled_chunks title="Your turn: titled chunks" file="20-retrieval-quality/quality.py" line="22-25"}
`titled_chunks(chunks, titles)` gives the chunks back as they came. Make it return new chunks that begin with the title of
their document. `titles` is a dictionary from the name of a file to its title: `{"storage.txt": "Cold storage", ...}`.

| The old chunk, from storage.txt | The new text |
|---|---|
| `Crates must be clean ...` | `Cold storage: Crates must be clean ...` |
| `Cold storage` (the heading itself) | `Cold storage`: it begins with its title, so it stays as it is |

- Each chunk knows its file: it stands in its metadata, under `source`.
- The metadata of the new chunk is the same as before.
- The old chunks do not change.

The usual slip is about the last point. `main.py` builds two stores from the same chunks, one plain and one titled, and
compares them. If your function changes the old chunks, both stores are titled, and the comparison says nothing.

See it work before you press Check. This prints the first words of your new chunks:

```bash run
cd /workspace/20-retrieval-quality && python -c 'from pathlib import Path; from loader import load_rules, split; from quality import titled_chunks; docs = load_rules(Path("rules")); titles = {d.metadata["source"]: d.page_content.splitlines()[0] for d in docs}; [print(repr(c.page_content[:60])) for c in titled_chunks(split(docs), titles)]'
```

```text
'Crop loans\n\nMembers can borrow up to Rs 50,000 per acre for '
'Crop loans: To apply, bring the 7/12 land record, the member'
"Selling through the co-op\n\nThe co-op sells members' onions, "
"Selling through the co-op: Payment reaches the member's bank"
'Membership\n\nAny farmer with land in Pimpalgaon or the six ne'
'Membership: Members vote at the annual meeting in August and'
'Spraying and harvest\n\nMembers must record every spray in the'
'Spraying and harvest: The co-op does not advise on products '
'Cold storage'
"Cold storage: The co-op's cold store at Pimpalgaon keeps oni"
"Cold storage: crates need the manager's approval, which usua"
'Cold storage: Crates must be clean and labelled with the mem'
```

Then measure. `main.py` compares both kinds of chunks, and tries two more ideas:

```bash run
cd /workspace/20-retrieval-quality && python main.py
```

Press **Check**.
:::

:::step{type=try title="Measured: what helped, and what did not"}
A real run. The hit rates and the chunks are the same every time; the two rewritten questions at the end come from the model
and can differ:

```text
$ python main.py
plain chunks : hit@1 75%, hit@3 88%
    miss@1 'What papers do I need to join?': ['loans.txt', 'membership.txt', 'spraying.txt']
    miss@1 'kanda thevaycha aahe, kiti paise lagtil?': ['membership.txt', 'market.txt', 'loans.txt']
titled chunks: hit@1 88%, hit@3 100%
    miss@1 'kanda thevaycha aahe, kiti paise lagtil?': ['membership.txt', 'market.txt', 'storage.txt']

split at line breaks: the chunks about more than 50 crates:
    "The co-op's cold store at Pimpalgaon keeps onions, tomatoes and grapes. The charge is Rs 2 per crate per day, paid\nwhen the crates are taken out. Bookings of up to 50 crates are confirmed at the counter. Bookings of more than 50"
    "crates need the manager's approval, which usually takes one working day."

split at sentences: the chunks about more than 50 crates:
    ". Bookings of more than 50\ncrates need the manager's approval, which usually takes one working day."

rewritten: 'kanda thevaycha aahe, kiti paise lagtil?' -> 'Cooperative rules for obtaining a loan and required fees': ['loans.txt', 'loans.txt', 'market.txt']

rewritten: 'kanda thevaycha aahe, kiti paise lagtil?' -> 'How much does it cost to store onions?': ['storage.txt', 'storage.txt', 'storage.txt']
```

Three experiments, three results:

1. **Titled chunks** raised hit@1 from 75% to 88%, and hit@3 from 88% to 100%. "What papers do I need to join?" now finds
   `membership.txt` first, because its chunks say "Membership". And the Marathi question has `storage.txt` among its three.
2. **Cutting at sentences** keeps chapter 17's rule in one piece: "Bookings of more than 50 crates need the manager's
   approval, which usually takes one working day" is one chunk now. The splitter got its own list of places to cut,
   `"\n\n", ". ", "\n"`, so that it prefers a full stop to the end of a line. (The ". " at the start of the chunk is the
   place where it was cut. With the setting `keep_separator="end"` it would stay with the sentence before.) We measured these
   chunks too, and the hit rate did not move: 75% and 88%, as before. So the number does not see this repair at all. The next
   step shows why it matters all the same.
3. **Rewriting the question** is not good by itself. The member asks in Marathi what it costs to store onions. Asked to
   "rewrite this farmer's question as a search query", the model wrote about loans, and the search went to the wrong
   rules. We tried this prompt 10 times: about loans, shares, membership and deposits, and never about storing onions. The
   second prompt says that the farmer writes Marathi in English letters, and explains two words. With it, 10 of 10
   rewrites were right, and all three results came from `storage.txt`.

None of these was obvious in advance. Each one was decided by a number.

One honest limit: with only eight questions, one question moves a hit rate by 12.5 points (88% is 7 of 8, rounded). Real golden
sets have dozens or hundreds of questions, so that a change in one question is not mistaken for a trend.
:::

:::step{type=try title="The question that the hit rate did not see" file="20-retrieval-quality/short_question.py" line="15-28"}
Look at the first line of `GOLDEN`: "Can I store 80 crates of onions?". That is the short question that Navin got wrong in
chapter 19. And the plain chunks have a **hit** for it, because the first result is from `storage.txt`, the right file. The
golden set asks only for the file, so it cannot see that the rule in it was cut in half.

`short_question.py` looks closer. For both kinds of chunks it prints the best four with their scores, and then lets Navin
answer from the first three:

```bash run
cd /workspace/20-retrieval-quality && python short_question.py
```

A real run (the scores are steady, Navin's words will differ):

```text
Can I store 80 crates of onions?
plain chunks, the best four (search gives the first three to the model):
  1. 0.609 'Crates must be clean and labelled with the me'
  2. 0.531 "The co-op's cold store at Pimpalgaon keeps on"
  3. 0.346 'Cold storage'
  4. 0.341 "crates need the manager's approval, which usu"   <- the manager's approval
  Navin: The rule says bookings of up to 50 crates are confirmed at the counter; it doesn’t say whether 80 crates can be stored. [storage.txt]
titled chunks, the best four:
  1. 0.596 'Cold storage: Crates must be clean and labell'
  2. 0.515 "Cold storage: The co-op's cold store at Pimpa"
  3. 0.428 "Cold storage: crates need the manager's appro"   <- the manager's approval
  4. 0.346 'Cold storage'
  Navin: Yes, but 80 crates need the manager’s approval, which usually takes one working day. Keep crates clean and labelled with your member number. [storage.txt]
```

With the plain chunks, the half with the manager's approval is in place 4, behind the lonely heading. With its title in front it
scores 0.428 instead of 0.341, moves to place 3, and reaches the model. We ran this program 10 times. With the plain chunks, no
answer named the manager. With the titled ones, all 10 did, with the working day. (The chunks that were cut at sentences also
gave 10 right answers of 10 in chapter 19's agent.)

One small change to the documents did that. The model and its prompt stayed as they were.

And remember the other half of this story: a number tells you only what it measures. A stricter golden set would name a few
words that must be in the found chunk, such as "manager's approval", and not only the file.
:::

:::step{type=predict title="Guess first"}
:::question
A change raises hit@3 from 88% to 100%, but lowers hit@1 from 88% to 75%. Navin's tool sends the best 3 chunks to the model.
Is the change good?
:::
- [ ] No: only the first result says how good a search really is
- [x] Probably: the right file now always reaches the model
- [ ] It makes no difference: the average of the two numbers is almost the same
:::explain
Measure the k that you really use. The model reads all three chunks, so what counts is whether the right one is among them.
If your tool sent only one chunk, hit@1 would be the number to watch.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
"Can I store 80 crates of onions?" was a hit from the start, and Navin's answer was still wrong. How can that be?
:::
- [ ] The golden set names the wrong file for this question
- [ ] The threshold had thrown the right file away
- [x] It was the right file, but not the right piece of it
:::explain
The golden set asks for `storage.txt`, and three pieces of it came. The piece with the manager's approval was in place 4. A
number measures what you ask it to measure, and nothing else.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The first rewriting prompt turned a question about storing onions into one about loans. What do you learn from that?
:::
- [x] A rewrite can be wrong too, so you measure it before you keep it
- [ ] Marathi questions cannot be used with an English rule book
- [ ] The model should answer first, and the search come after it
:::explain
Every step that you give to a model is a new place for mistakes. A better prompt repaired this one, and only the measurement
showed both.
:::
:::

:::step{type=deep-dive title="Go deeper: better retrieval"}
**Grow the golden set from real questions.** Every question a member asked that went wrong becomes a golden question,
so the same mistake cannot return unnoticed.

**The answer, not only the search.** A hit rate checks that the right rule was found. Chapter 26 checks that the answer
built from it is right.

**A number for the place.** hit@3 does not say whether the right file came first or third. The **mean reciprocal rank** (MRR)
does. A question gets 1 if the right file is in place 1, 1/2 for place 2, 1/3 for place 3, and 0 if it is missing. Then you take
the average. For our eight questions it is 0.81 with the plain chunks, and 0.92 with the titled ones.

**More techniques.** Hybrid search (keywords plus vectors), re-ranking the top results with a second model, and
searching smaller chunks but sending their larger parent section. The course **RAG and vector databases** builds the first two.
Add each one only when the numbers say it helps.
:::

:::step{type=recap}
You can now:

- build a golden set and measure a search with hit@k;
- improve chunks by giving each one its document's title;
- keep rules whole by cutting at sentences;
- treat a rewritten question as a model output that has to be measured, after a real mistranslation;
- say what a hit rate does not see.

Next, chapter 21: MCP. The co-op's tools as a server any AI application can use.

:::photo{src="/lesson-images/langchain/lc-20-notes.webp" alt="Handwritten notes about retrieval quality: A golden set is questions with the file that should answer each. hit@k: how often the right file is in the first k results. Putting the title in front of chunks raised our hit@1 from 75% to 88%. Splitting at sentences kept the 50-crate rule whole. A query rewrite can be wrong too: measure it. With eight questions, one question moves the rate by 12.5 points." ai="true"}
One page of notes for this chapter.
:::
:::
