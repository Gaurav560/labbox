:::step{type=story title="A question the model cannot answer"}
Deep in the Western Ghats lies the Vanrai Hills Wildlife Sanctuary: 212 square kilometres of evergreen forest, grassland
and river valley, with tigers, leopards, gaur, sloth bears and a small herd of wild elephants. Forty rangers and guards
look after it. Everything they need to know is written in two places: the **field manual** (31 numbered sections, from
"FM-1.1 The three zones" to "FM-9.2 Radios and phones") and a pile of **patrol reports**.

A new guard on night patrol has a question: *how often do we change the batteries in the camera traps?* The answer is in
section FM-3.2. But it is 2 a.m., the manual is back at the office, and the guard has only a phone.

In this course you build **Fieldbook**, an assistant that answers the rangers' questions from their own documents. You
will build every part of it yourself, by hand first, so that nothing stays magic: finding the right pages, turning text
into numbers, the indexes inside a vector database, and answers that say where they came from. (Vanrai Hills and its
manual are made up for this course; the animals, the forest and the engineering are real.)

Let's start with the obvious idea: just ask a language model.

Some of the manual's most important sections are about this animal: FM-4.2 "Meeting a tiger" tells a guard exactly what
to do when one is close. A wrong answer about it is dangerous, which is why Fieldbook must answer from the manual and
nothing else.

:::photo{src="/lesson-images/rag/tiger.webp" alt="A Bengal tiger walking through dry grass at the edge of a forest, looking towards the camera" credit="Tisha Mukherjee" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ABengal_tiger_in_Sanjay_Dubri_Tiger_Reserve_December_2024_by_Tisha_Mukherjee_11.jpg"}
A Bengal tiger in Sanjay Dubri Tiger Reserve, Madhya Pradesh.
:::
:::mission
See what a model answers when it has never read the manual, then give it a way to look things up: a keyword search over
the manual, and a prompt that hands it the sections it found.
:::
:::

:::step{type=concept title="What a model knows, and what it does not"}
A **language model** is a program trained to continue text: given some words, it writes the words most likely to come
next. That is how chat assistants like ChatGPT work. It learned by reading a huge amount of public text, up to a
**cut-off date** (the last day of the text it was trained on).

The text you send to a model is called the **prompt**. The model answers from two things only: what it learned in
training, and what is in the prompt. So two kinds of knowledge are missing from it, and Fieldbook needs both:

| Missing | Example | Why the model cannot know |
|---|---|---|
| **Private** | the sanctuary's own field manual | it was never on the public internet, so it was never in the training text |
| **New** | last night's patrol report | it was written after the model's cut-off date |

What does a model do when you ask about something it does not know? One of three things:

- **It says so.** We asked this lab's model which radio channel the control room of the Vanrai Hills Wildlife Sanctuary
  uses. It wrote: "I couldn't verify a radio channel for the control room of Vanrai Hills Wildlife Sanctuary from reliable
  sources." That is honest, and of no help to the guard.
- **It answers in general.** Ask a question that sounds general, and it tells you what is usual somewhere in the world.
  Nothing in the answer says that it has never seen *your* rules.
- **It makes something up.** It writes the answer that sounds most likely: fluent, confident, and false. This is called a
  **hallucination**. Newer models do it less often than older ones, but all of them still do it sometimes.

For a ranger, a confident wrong answer about a tiger or a snakebite is worse than no answer at all.

There are two ways to give a model knowledge it does not have:

| Way | How | Good for | Problem |
|---|---|---|---|
| Train it more (**fine-tuning**) | run more training on your own documents | a writing style, a format, a skill | takes time and money, is out of date as soon as a document changes, and cannot say which document an answer came from |
| **Look it up (RAG)** | for each question, find the right passages and put them in the prompt | facts, private documents, things that change | the search has to find the right passages |

The second way is called **retrieval-augmented generation**, or **RAG**. The name is the three steps:

1. **Retrieve:** search your documents for the passages that match the question.
2. **Augment:** add those passages to the prompt, next to the question.
3. **Generate:** the model writes the answer, reading the passages you gave it.

The picture shows the three steps with the question you are about to run, and what really comes out. This whole course
is about doing step 1 well, because the answer can only be as good as the passages it is given.

:::diagram{name="rag-flow"}
RAG for the battery question: the search finds three sections, they go into the prompt with the question, and the model
answers from them, naming FM-3.2. The three sections are what this chapter's search really finds; the words of the
model's answer change a little from run to run.
:::
:::

:::step{type=example title="See it: the model on its own" file="01-why-rag/ask.py" line="9-14"}
Open `01-why-rag/ask.py`. It asks the model the battery question twice. Here is the first time, the question alone:

```python
client = OpenAI()   # LabBox sets OPENAI_BASE_URL and OPENAI_API_KEY: the call goes through the lab's AI gateway

alone = client.chat.completions.create(model="lab-chat", temperature=0,
                                       messages=[{"role": "user", "content": question}])
```

- `OpenAI()` creates a client from the official `openai` Python library. You see no address and no key in the code:
  LabBox puts both in your lab's environment, so every call goes to the lab's **AI gateway**, a small service that
  passes the call to a real model and counts what it costs. You never need your own API key.
- `model="lab-chat"` is a name the gateway knows. The gateway decides which real model answers (at the moment OpenAI's
  gpt-6-luna). When that changes, your code does not have to.
- `temperature=0` asks for the most likely answer each time, so runs stay close to each other. (They can still differ
  a little; you will see that below.) In a project of your own, with your own key, write `reasoning_effort="none"` beside it:
  gpt-6-luna otherwise thinks before it answers, and a model that does so refuses a temperature. The lab's gateway sets that for you.
- `messages` is the conversation. Here it holds just one message: the question, from the `user`.

Run it:

```bash run
cd /workspace/01-why-rag && python ask.py
```

```text
Without the manual:
It depends on the camera model, battery type, temperature, and how often the camera is triggered. As a practical starting point, check the batteries every **2–4 weeks** and replace them when the camera’s battery indicator is low ...

For a new setup, check after the first week to learn how quickly that particular camera drains its batteries. Use fresh, recommended batteries, and bring spares whenever you visit the traps.

Traceback (most recent call last):
  File "/workspace/01-why-rag/ask.py", line 16, in <module>
    found = keyword_search(question, load_sections())
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/workspace/01-why-rag/fieldbook.py", line 34, in keyword_search
    raise NotImplementedError("task keyword_search")
NotImplementedError: task keyword_search
```

(Shortened with "..." where the sentence goes on. The model writes its answer anew each time, so your words will differ.)

Read the answer carefully. It is sensible, and it is not the answer. The guard asked for the rule of this sanctuary, and
the manual has one (FM-3.2): change the batteries **every 21 days**, whatever the indicator says, and swap the memory card
at the same visit. The model said "it depends", then "every 2 to 4 weeks", then "when the indicator is low". It has never
seen this manual, so it wrote what camera trap batteries *usually* need, somewhere in the world. And it did not say that
it was guessing: a guard who follows it changes the batteries on the wrong day and leaves the full memory card in the
camera.

Then the program stopped with an error, a **traceback**. Read a traceback from the bottom: the last line says what went
wrong (`keyword_search` is not written yet), and the lines above say where. Writing it is your first task.
:::

:::step{type=concept title="Finding sections by their words" file="01-why-rag/fieldbook.py" line="23-34"}
The simplest search there is: **a section is a good match when it shares many words with the question.** Let's build it
from two small pieces of `fieldbook.py`.

**Piece 1: `words(text)`** turns a text into its meaningful words:

```python
def words(text):
    return {w for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()) if len(w) > 2 and w not in STOPWORDS}
```

Reading it from the inside out:

1. `text.lower()` makes everything lower case, so "Camera" and "camera" count as the same word.
2. `re.findall(...)` cuts the text into words made of letters and digits. The pattern also keeps a hyphen **inside** a
   word, so a camera code like `CT-117` stays one word, `ct-117`, instead of becoming `ct` and `117`.
3. `len(w) > 2` drops words of one or two letters ("a", "we", "do").
4. `w not in STOPWORDS` drops common words like "the", "how", "should" and "what". `STOPWORDS` is a list at the top of
   the file. These words appear in almost every sentence, so they say nothing about the topic.
5. The curly braces make a **set**: a collection where each word appears once and the order does not matter.

```python
>>> words("How often should we change the batteries in the camera traps?")
{'often', 'change', 'batteries', 'camera', 'traps'}
```

**Piece 2: the score.** For each section, count how many of the question's words also appear in the section's title
and text. Two sets have a ready-made operation for "the items in both": `a & b`, the **intersection**. Its length is the
score. Here are four real sections scored for the battery question:

:::trace{title="Four sections scored for the battery question"}
| section | words shared with the question | score |
|---|---|---|
| FM-3.2 Batteries and memory cards | change, batteries, camera | 3 |
| FM-3.1 Camera traps | camera, traps | 2 |
| FM-7.1 Snares and traps | often, traps | 2 |
| FM-4.2 Meeting a tiger | (none) | 0 |
:::

FM-3.2 also contains the word "trap", twice. It does not count: the question says "traps", and to `words()` a plural is
simply another word. Bigger search programs cut the endings off first, so that "traps" and "trap" become the same word.
That is called **stemming**. Fieldbook leaves it out: search by meaning, from chapter 2 on, does not need it.

The highest score comes first, and sections with a score of 0 are left out. When two sections score the same (FM-3.1
and FM-7.1 both score 2), they stay in the manual's order, so the same question always gives the same result.

Python's `sorted` can do exactly that. Here it puts three animals in order of how often they were seen:

```python
>>> seen = [("gaur", 2), ("tiger", 5), ("leopard", 2)]
>>> sorted(seen, key=lambda animal: -animal[1])
[('tiger', 5), ('gaur', 2), ('leopard', 2)]
```

`key=` is a small function that says what to sort by. Here that is the count, with a minus sign, so that the largest
count comes first. The gaur and the leopard were seen equally often, and they keep the order they had in the list:
`sorted` never swaps two items whose keys are equal.

Look at FM-7.1, "Snares and traps". It is about poachers' wire snares, not cameras at all. It scores 2 because it uses
the words "often" and "traps" in another sense. That is the weakness of matching words: a word can match while the
meaning does not. Keep it in mind; you will see the opposite problem in a moment.
:::

:::step{type=task task=keyword_search title="Your turn: find sections by their words" file="01-why-rag/fieldbook.py" line="28-34"}
**The goal:** Fieldbook's first search. `keyword_search(question, sections, k=3)` gets a question and the manual's
sections, and returns a list of the `k` sections that share the most words with the question, best first.

- `sections` is the list that `load_sections()` returns: one dict per section, with `"id"`, `"title"` and `"text"`. Leave this
  list as it is: the next question searches it again.
- Compare the question's `words(...)` with the words of the section's title **and** its text.
- A section that shares no word is left out. Equal scores keep the manual's order.
- Return the section dicts themselves, not their ids or scores: the next task needs their text.

These calls must work:

| Call | Gives | Why |
|---|---|---|
| `keyword_search("How often do we change the camera trap batteries?", sections)` | FM-3.2, FM-1.3, FM-3.1 | FM-3.2 shares four words. Five sections share two; the first two of them in the manual fill the list |
| `keyword_search("monsoon closure", sections)` | FM-6.5 | both words are in its title, and nowhere in its text |
| `keyword_search("big cat", sections)` | `[]` | no section shares a word |
| `keyword_search("fire season towers", sections, k=4)` | FM-5.2, FM-5.1, FM-2.3, FM-4.7 | `k` says how many sections at most |

Write it in place of the TODO and the `raise` line in `01-why-rag/fieldbook.py`. Then call it yourself, with three
questions from the table:

```bash run
cd /workspace/01-why-rag
python - <<'EOF'
from fieldbook import keyword_search, load_sections
sections = load_sections()
for question in ("How often do we change the camera trap batteries?", "monsoon closure", "big cat"):
    print([s["id"] for s in keyword_search(question, sections)], question)
EOF
```

```text
['FM-3.2', 'FM-1.3', 'FM-3.1'] How often do we change the camera trap batteries?
['FM-6.5'] monsoon closure
[] big cat
```

(`python -` runs the lines up to `EOF` as a small program, without a file. You can change them and run them again as often
as you like.) If a result surprises you, print the scores of a few sections and compare them with the table in the step
before. When all three lines are right, press **Check**.
:::

:::step{type=history title="Finding the right page, from card catalogues to RAG"}
:::before{title="Libraries of cards"}
For most of history, finding information meant a librarian, a card catalogue, and a subject heading that somebody had
chosen by hand. If your words were not the cataloguer's words, you did not find the book.
:::

In the **1950s** Hans Peter Luhn at IBM had computers read the text itself: count the words in a document, and let the
important ones index it. In the **1960s** Gerard Salton, first at Harvard and then at Cornell, built **SMART**, a
retrieval system that treated every document and every question as a list of word counts, a **vector**, and ranked
documents by how closely their vector pointed the same way as the question's. In **1972** Karen Spärck Jones showed that
rare words deserve more weight than common ones, an idea that search engines still use (you will use it in chapter 9).
Web search grew from these ideas in the **1990s**.

Then language models arrived: fluent, but unaware of anything outside their training text. In **2020** Patrick Lewis and
his colleagues at Facebook AI Research, University College London and New York University joined the two worlds in a
paper called *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*: a retriever finds passages, and a
generator writes the answer from them. After ChatGPT appeared in **November 2022**, RAG became a common way to make
a model answer from a company's own documents.

:::solved
**Answers from your documents, not from the model's memory.** Change a document and the next answer changes with it: no
training, and every answer can point to its source.
:::

:::timeline
- **1950s** Luhn: computers index text by its words.
- **1960s** Salton's SMART: documents and questions as vectors.
- **1972** Spärck Jones: rare words weigh more.
- **2020** The RAG paper (Lewis and others).
- **2022** ChatGPT; RAG becomes everyday engineering.
:::

:::usedby{title="Used for"}
- Help desks that answer from a company's manuals
- Search over internal wikis, tickets and contracts
- Assistants for doctors and lawyers over their own literature
- Code assistants that read your repository
:::

:::funfact
Patrick Lewis has said that he and his co-authors would have put more thought into the name if they had known how widely
"RAG" would be used.
:::

This is the problem keyword search inherits. In a subject catalogue like this one, every book is filed under headings a
librarian chose. Look under "big cats" when the librarian wrote "tigers", and you open the wrong drawer. Your search
has the same weakness, as you will see in a moment.

:::photo{src="/lesson-images/rag/card-catalogue.webp" alt="Rows of wooden drawers with labels, one pulled out to show packed index cards" credit="Dr. Marcus Gossler" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3ASchlagwortkatalog.jpg"}
The subject catalogue of the University Library of Graz.
:::
:::

:::step{type=concept title="Augmented: the sections go into the prompt" file="01-why-rag/fieldbook.py" line="37-47"}
Finding the sections is the first half of RAG. The second half is giving them to the model, and that is nothing more
mysterious than putting text in the prompt.

A request to a chat model is a list of **messages**. Each message has a **role** that says who it comes from:

| Role | Holds | In Fieldbook |
|---|---|---|
| `system` | the rules the assistant must follow | `SYSTEM`: answer only from the sections, in at most three sentences, name the section used, and say so when the manual does not cover the question |
| `user` | what the person asks | the sections found, then the question |

Here is `SYSTEM`, from the top of `fieldbook.py`:

```python
SYSTEM = ("You are Fieldbook, the assistant for rangers of the Vanrai Hills Wildlife Sanctuary. Answer only from the "
          "manual sections you are given, in at most three sentences, and name the section you used, like [FM-4.2]. "
          "If the sections do not answer the question, say that the manual does not cover it.")
```

Each rule has a reason. "Answer only from the sections" stops the model mixing in what it remembers. "Name the section"
lets a ranger check the answer. "Say the manual does not cover it" gives the model an honest way out, instead of making
something up.

The `user` message that `build_prompt` makes looks like this (shortened):

```text
Manual sections:

[FM-3.2] Batteries and memory cards
Change the batteries of every camera trap every 21 days, and swap the memory card at the same visit. ...

[FM-3.1] Camera traps
The sanctuary runs 60 camera traps, numbered CT-101 to CT-160, ...

Question: How often should we change the batteries in the camera traps?
```

Each section starts with its number in square brackets. That is what lets the model write `[FM-3.2]` after its answer,
and what lets you, or a ranger, open that section and check.

A text like this is easiest to build from a list of pieces. `join` puts a separator between the pieces of a list, and
`"\n"` is the sign for a new line, so `"\n\n"` leaves one empty line between them:

```python
>>> notes = ["Beat B-01", "quiet night", "Beat B-02\nsmoke in the north"]
>>> print("\n\n".join(notes))
Beat B-01

quiet night

Beat B-02
smoke in the north
```

And to put values into a text, write `f` before its opening quote. In such an **f-string**, Python replaces every pair of
curly braces with the value of what stands inside:

```python
>>> patrol = {"beat": "B-02", "guards": 3}
>>> f"Beat {patrol['beat']}: {patrol['guards']} guards on patrol"
'Beat B-02: 3 guards on patrol'
```

The keys are in single quotes here because the text itself is in double quotes.
:::

:::step{type=task task=context_prompt title="Your turn: put the sections in the prompt" file="01-why-rag/fieldbook.py" line="42-47"}
**The goal:** `build_prompt(question, sections)` returns the list of messages for the model. There are two, each a dict
with the keys `"role"` and `"content"`:

- the `system` message, whose content is `SYSTEM`;
- the `user` message, whose content is one text with the sections and the question, laid out like the example in the step
  before.

What the user text must look like:

- it starts with the line `Manual sections:`;
- then comes every section, in the order it was given: `[FM-3.2] Batteries and memory cards` on one line, its text on
  the next;
- it ends with `Question: ` and the question;
- one empty line stands between all these pieces.

It must also work when the search found nothing: with an empty list of sections, the text has only the first line and the
question. (How many empty lines stand between those two then does not matter.)

Look at your own message first, with two short sections:

```bash run
cd /workspace/01-why-rag
python - <<'EOF'
from fieldbook import build_prompt
sections = [{"id": "FM-1.3", "title": "The control room", "text": "It listens on radio channel 4."},
            {"id": "FM-3.2", "title": "Batteries", "text": "Change them every 21 days."}]
system, user = build_prompt("When do we change the batteries?", sections)
print(system["role"], "/", user["role"])
print(user["content"])
EOF
```

```text
system / user
Manual sections:

[FM-1.3] The control room
It listens on radio channel 4.

[FM-3.2] Batteries
Change them every 21 days.

Question: When do we change the batteries?
```

If yours looks the same, press **Check**. Then run `ask.py` again; now both halves of RAG work:

```bash run
cd /workspace/01-why-rag && python ask.py
```
:::

:::step{type=try title="The same question, with the manual"}
This is what `python ask.py` prints now:

```text
Without the manual:
It depends on the camera model, battery type, temperature, and how often the camera is triggered. As a practical starting point, check the batteries every **2–4 weeks** and replace them when the camera’s battery indicator is low ...

Keyword search found: ['FM-3.2', 'FM-3.1', 'FM-7.1'] 

With the manual:
Change the batteries every 21 days. [FM-3.2]
```

(Shortened with "...". The first answer was not word for word the same as last time: even at `temperature=0`, a model's
answers can vary a little from run to run.)

Same model, same question. The only difference is the text you added to the prompt. "It depends" became the sanctuary's
rule, with the section where a ranger can check it. That is the whole idea of RAG.

Notice that the search also found FM-7.1, "Snares and traps", as the trace showed. It did no harm: the model ignored
it, because FM-3.2 answered the question. With more documents, though, wrong sections can crowd out the right one.

Now try a question in a ranger's own words:

```bash run
cd /workspace/01-why-rag && python ask.py "A big cat is watching me. What now?"
```

```text
Without the manual:
Get inside a sturdy building or vehicle **now**, and keep a solid barrier between you and the cat. Don’t approach, run, crouch, or turn your back. Face it, stay calm, and slowly back away only if you can do so without getting closer to it. Don’t feed it or try to photograph it.

Once safe, call emergency services or local wildlife authorities and give them your location. If it’s already very close, stay still and use a firm voice; if it attacks, fight back with anything available, aiming for the face and eyes.

Keyword search found: [] 

With the manual:
The manual does not cover what to do if a big cat is watching you.
```

(Your words will differ here too.) Two lessons in one run.

**Without the manual**, the model gives good general advice, and part of it is even in our manual: do not run, do not
crouch, do not turn your back. But compare it with the sanctuary's procedure for tigers, FM-4.2. The model starts with
"get inside a building or vehicle", and a guard on a forest path has neither. FM-4.2 says to leave the tiger a clear path
to move away; the answer does not. FM-4.2 says to report to Vanrai Base with the beat and grid reference; the answer says
"emergency services". The guard cannot see which parts are the sanctuary's rules and which are not.

**With the manual**, keyword search looked for "big", "cat", "now" and "watching". The manual says *tiger* and
*leopard*, never "big cat", so no section shared a word, nothing was found, and the model, following its rules, said that
the manual does not cover it. Honest, but useless: FM-4.2 is exactly what the guard needed.

Phrase it a little differently, and it goes wrong in another way:

```bash run
cd /workspace/01-why-rag && python ask.py "What should I do about a big cat right ahead of me?"
```

```text
...
Keyword search found: ['FM-4.7', 'FM-5.3', 'FM-8.2'] 

With the manual:
The manual does not cover what to do about a big cat.
```

(Shortened with "...": the answer without the manual was general advice again.) The search found FM-4.7 (Elephants) and
FM-5.3 (Fighting a ground fire) because they contain "ahead", and FM-8.2 (Helping a claim) because it contains "about".
None of them is about big cats.

So keyword search fails in both directions: it misses the right section when the words differ, and it finds wrong
sections when a word happens to match. A ranger does not talk the way the manual is written. Chapter 2 fixes this with
search by **meaning**.
:::

:::step{type=predict title="Guess first"}
:::question
A ranger asks "When does the monsoon closure end?" Which section will keyword search put first?
:::
- [x] FM-6.5 The monsoon closure, which shares two words
- [ ] FM-5.1 The fire season, because both sections give the dates of a season
- [ ] None at all, because no section's text contains the word "monsoon"
:::explain
"When", "does" and "the" are dropped as common words; "monsoon", "closure" and "end" remain. No section has "monsoon" or
"closure" in its text, but FM-6.5 has both in its title, and your search reads the title too. FM-1.3 and FM-2.3 follow
with one word each: "end". Keyword search works well when the question uses the document's own words.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does RAG put the sections in the prompt instead of training the model on the manual?
:::
- [ ] Training a model needs millions of pages, and the manual has only 31 sections
- [ ] A model that was trained on the manual could no longer read a system message
- [x] A changed page counts at the next question, and the answer can name its section
:::explain
More training (fine-tuning) works with small amounts of text too, and it is good for style and skills. For facts that
change, looking them up at question time is faster and cheaper than training again, and only a looked-up passage can be
named as the source.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What happens when the search finds the wrong sections?
:::
- [ ] The model notices that they do not fit and starts a second, better search
- [x] The answer is wrong, or it says that the manual does not cover the question
- [ ] The model answers from what it learned about the manual during its training
:::explain
The model can only use what it is given. Here it cannot search by itself (chapter 11 lets it try), and it has never seen the
manual. An answer can only be as good as the search before it. That is why most of this course is about searching.
:::
:::

:::step{type=deep-dive title="Go deeper: RAG in the real world"}
**Models can read long prompts now, so why search?** It is a fair question. Models count text in **tokens**, words and
pieces of words, and the model behind this lab accepts about a million of them in one prompt. We tried it with the whole
manual: 2,908 tokens with the question, about 0.03 cents, and the model found FM-4.2 for the big cat by itself. For 31
sections that is a perfectly good solution.

It stops being one when the documents grow. Ten patrol reports a day for ten years are more than two million tokens: twice
what fits in one prompt. You pay for every token of the prompt again with every question, and the model needs time to
read it. Studies also show that many models pay less attention to the middle of a very long prompt (chapter 11 comes
back to this). Retrieval sends only the few passages that matter: the three sections of the battery question were 361
tokens.

**Where RAG goes wrong.** There are two kinds of failure. In a retrieval failure, the right passage was not found, was cut
in half, or was pushed down by a similar wrong one. In a generation failure, the model ignored the passage or mixed it with
what it remembered. Chapters 2 to 10 work on the first kind, chapter 11 on the second, and chapter 12 measures the first.

**Privacy.** The model sees only what you put in the prompt. The search runs on your own machine (from chapter 2, so do
the embeddings), so a document the question does not need never leaves it.
:::

:::step{type=recap}
You can now:

- explain why a model cannot answer from private or new documents, and what a hallucination is;
- say what retrieval-augmented generation is: retrieve, augment, generate;
- search sections by the words they share with a question, and see it fail both ways: missing the right section, and
  finding wrong ones;
- build a prompt that hands the model numbered sections to answer from, with rules that keep it honest.

Next, chapter 2: turning text into numbers that capture meaning.

:::photo{src="/lesson-images/rag/rag-01-notes.webp" alt="Handwritten notes about why RAG: A model knows only its training text and your prompt. It cannot know private or new documents. RAG: retrieve, augment, generate. Keyword search matches words, not meaning. Big cat finds nothing: the manual says tiger. The answer is only as good as the search." ai="true"}
One page of notes for this chapter.
:::
:::
