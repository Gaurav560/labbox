:::step{type=story title="How long is a question?"}
Navin will pay for every question it reads and every answer it writes, and the bill is not counted in words or
characters. It is counted in **tokens**, the pieces a language model really reads.

Many members of the co-op write in Marathi, some in English, and many in Marathi typed with English letters ("kanda
bhav kay aahe?"). Which costs the most? Many people guess the Marathi script, because it looks the most complicated.
In this chapter you count for real, and the answer is not what most people expect.

Tokens also set a hard limit: a model can read only so many at once, its **context window**. A long conversation with
a farmer must fit, so you also write the code that keeps the newest messages and lets the oldest go.

:::mission
Count tokens with OpenAI's own tokenizer, then fit a conversation into a token budget.
:::
:::

:::step{type=concept title="Tokens: pieces of text, numbered" file="02-tokens/tokens.py" line="1-14"}
A **tokenizer** cuts text into pieces from a fixed list of pieces, its **vocabulary**, and replaces each piece with its
number in that list. OpenAI's vocabulary has a name, `o200k_base`, and about 200,000 pieces. Here it reads one word, the
co-op's village:

```python
import tiktoken
ENCODING = tiktoken.get_encoding("o200k_base")
ENCODING.encode("Pimpalgaon")      # [47, 9230, 280, 141287]
```

- `tiktoken` is OpenAI's tokenizer library; it runs on your machine, with no model call.
- `get_encoding("o200k_base")` loads that vocabulary.
- `encode(text)` returns a Python list with one number for each token. "Pimpalgaon" is rare, so it is cut into four
  pieces: `P`, `imp`, `al`, `gaon`. The model reads these four numbers, and four tokens are what you pay for.

A common word like "today" is one token. `pieces(text)` (already written) turns each number back into its text, so you
can see the cuts:

:::diagram{name="lc-tokens"}
The real pieces of the same question, three ways, from this chapter's `main.py`.
:::

Why not whole words? A vocabulary of every word in every language would be enormous and would still miss new words,
names and typos. Pieces can spell anything.

Rules of thumb for English with this tokenizer (we measured about 130 tokens per 100 words on the first page of chapter 1):

| English text | Tokens |
|---|---|
| One short word | about 1 |
| 100 words | about 130 |
| One page (about 500 words) | about 650 |

Other languages and other tokenizers give other numbers; the only reliable way is to count.

**Is this the right tokenizer for Navin's model?** The model behind Navin is OpenAI's `gpt-6-luna`. We sent it five texts
in English and Marathi, from 7 to 209 tokens long, and compared our count with the number on OpenAI's bill. For all
five the bill showed our count plus the same 6 tokens, which belong to the message around the text. So the count is
right. *Go deeper* at the end of this chapter says more about those 6.

A printer once built every page from a fixed set of small metal pieces, reused for every word. A tokenizer also works
from a fixed set of pieces, about 200,000 of them here.

:::photo{src="/lesson-images/langchain/metal-type.webp" alt="Close-up of metal movable type letters for printing, set side by side in a composing stick" credit="Willi Heidelbach" license="CC BY 2.5" source="https://commons.wikimedia.org/wiki/File%3AMetal_movable_type.jpg"}
Metal movable type for letterpress printing.
:::
:::

:::step{type=history title="A compression trick that became the alphabet of AI"}
:::before{title="Words, or letters"}
Early language systems used whole words (and failed on any word they had not seen) or single letters (and needed
very long sequences for one sentence).
:::

In **1994** Philip Gage described **byte pair encoding** (BPE) as a way to compress files: repeatedly replace the most
common pair of symbols with a new symbol. In **2016** Rico Sennrich, Barry Haddow and Alexandra Birch used the same
idea to cut rare words into pieces for translation models. OpenAI's GPT-2 (**2019**) applied it to bytes, the raw
numbers a computer stores text as, so any text in any language can be encoded. OpenAI published its fast tokenizer as
the **tiktoken** library in 2022, and the `o200k_base` vocabulary arrived with **GPT-4o** in **2024**, with many more
pieces for languages other than English.

:::solved
**Any text, a fixed vocabulary.** No word is ever unknown: anything can be spelled from pieces. The price is that the
same meaning costs a different number of tokens in different languages and spellings.
:::

:::timeline
- **1994** Byte pair encoding, for compression.
- **2016** BPE for translation models.
- **2019** Byte-level BPE in GPT-2.
- **2024** o200k_base with GPT-4o.
:::
:::

:::step{type=example title="How the pieces are found" file="02-tokens/merges.py" line="9-18"}
Nobody wrote a list of 200,000 pieces by hand. A program found them in a very large amount of text, with the one rule of byte
pair encoding: look for the two neighbours that stand side by side most often, join them into a new piece, and begin again.

`merges.py` is finished. It does this with the names of four villages. At first every letter is a piece of its own, and `|` shows
where the cuts are:

```bash run
cd /workspace/02-tokens && python merges.py
```

```text
start                      P|i|m|p|a|l|g|a|o|n M|a|l|e|g|a|o|n J|a|l|g|a|o|n K|o|p|a|r|g|a|o|n
1. g + a, seen 4 times     P|i|m|p|a|l|ga|o|n M|a|l|e|ga|o|n J|a|l|ga|o|n K|o|p|a|r|ga|o|n
2. ga + o, seen 4 times    P|i|m|p|a|l|gao|n M|a|l|e|gao|n J|a|l|gao|n K|o|p|a|r|gao|n
3. gao + n, seen 4 times   P|i|m|p|a|l|gaon M|a|l|e|gaon J|a|l|gaon K|o|p|a|r|gaon
4. a + l, seen 3 times     P|i|m|p|al|gaon M|al|e|gaon J|al|gaon K|o|p|a|r|gaon
```

Read the first name from top to bottom. `g` and `a` are neighbours in all four names, and no pair is seen more often, so they are
joined first. Next come `ga` and `o`, and then `gao` and `n`. After three rounds `gaon` is one piece. It means "village", and many
names end with it. Nobody told the program this word. It only counted.

OpenAI's vocabulary grew in the same way, from far more text and with almost 200,000 rounds. That is why it cuts "Pimpalgaon" into
`P`, `imp`, `al` and `gaon`: these four are frequent enough to have become pieces, and the whole name is too rare.

The number of a piece even tells you how early it was made. The first 256 numbers belong to the single bytes. `al` has the number 280,
so it was the 25th pair to be joined. `gaon` came much later: 141287.

Try words of your own. Which piece is found first in these four?

```bash run
cd /workspace/02-tokens && python merges.py onion onions opinion union
```
:::

:::step{type=task task=count_tokens title="Your turn: count tokens" file="02-tokens/tokens.py" line="7-9"}
`count_tokens(text)` returns 0 for everything. Make it return the number of tokens in `text`, counted with the `ENCODING`
at the top of the file:

| Text | `count_tokens` returns |
|---|---|
| "What is the onion rate today?" | 7 |
| the same question in Marathi, "आज कांद्याचा भाव काय आहे?" | 8 |
| "Pimpalgaon" | 4 |
| "", an empty text | 0 |

The usual slips:

- Counting characters or words of the text. The first question has 29 characters and 6 words. Neither is what the model
  counts.
- Returning the list of token numbers. The caller wants one number: how many there are.

See it work before you press Check:

```bash run
cd /workspace/02-tokens && python -c 'from tokens import count_tokens; [print(count_tokens(t), "|", t) for t in ("What is the onion rate today?", "आज कांद्याचा भाव काय आहे?", "Pimpalgaon")]'
```

```text
7 | What is the onion rate today?
8 | आज कांद्याचा भाव काय आहे?
4 | Pimpalgaon
```

Press **Check**.
:::

:::step{type=concept title="The context window" file="02-tokens/tokens.py" line="17-20"}
Everything a model reads in one call (the instructions, the facts, the whole conversation so far, the new question)
must fit in its **context window**. For `gpt-6-luna` that is 1,050,000 tokens: you may send at most 922,000, and one
answer can be at most 128,000 tokens long (OpenAI's model page, December 2026). You rarely want to fill the window:
every token you send is paid for again on every call.

So chat applications keep a **window** of the conversation: the newest messages that fit a **budget** (a number of
tokens you choose), oldest dropped first. The real counts for this chapter's conversation, budget 25:

:::trace{title="fit_window(chat, 25), walking backwards"}
| Message (newest first) | Tokens | Used so far | Kept? |
|---|---|---|---|
| Can I add 20 more crates next week? | 10 | 10 | yes |
| My cold storage booking is 40 crates. | 9 | 19 | yes |
| I grow onions on 3 acres. | 8 | 27 | no: over 25, stop |
| Hello, I am Ravi from Lasalgaon. | 10 | | not looked at |
:::

Notice what is lost: "I grow onions on 3 acres". Windows forget, and chapter 15 shows what that does to a conversation.

The pattern in that table, "start at the end, add up, stop in time", works for many things. Here a farmer loads his van.
The newest sacks go first, and he drives as soon as he has at least 60 kg:

```python
sacks = [40, 35, 30, 25]            # kilograms, the oldest sack first
load, total = [], 0
for weight in reversed(sacks):      # 25, then 30, then 35: from the last one backwards
    load.append(weight)
    total += weight
    if total >= 60:
        break                       # enough for a trip: stop here
print(load, total)                  # [25, 30, 35] 90
```

- `reversed(sacks)` walks a list from its end to its start. The list itself stays as it is.
- `break` leaves the loop, so nothing older is looked at.
- `load` is now in the order we picked things up, newest first. To get the old order back, turn the list around once
  more: `list(reversed(load))` gives `[35, 30, 25]`.
- The farmer asks his question **after** he has loaded a sack, and ends with 90 kg. For him that is fine. A budget is
  stricter: it must never be passed, not even by one message. Where does the question have to stand then, and what does it
  ask? That is for you to find out in the task.
:::

:::step{type=task task=fit_window title="Your turn: fit the window" file="02-tokens/tokens.py" line="17-20"}
`fit_window(messages, budget)` gets a conversation, oldest message first, and returns every message of it. Make it
return only the newest messages that fit:

- Their tokens together are **at most** `budget`. `count_tokens`, which you just wrote, counts one message.
- They come back in their original order, oldest first.
- There is no gap: once a message does not fit, nothing older is kept, even if a shorter old message would fit.
- If not even the newest message fits, the answer is an empty list.

With this chapter's four messages (`chat` in `main.py`):

| Call | Returns |
|---|---|
| `fit_window(chat, 25)` | the last two messages (19 tokens) |
| `fit_window(chat, 27)` | the last three (exactly 27 tokens) |
| `fit_window(chat, 5)` | `[]` |

The usual slips:

- Skipping a message that does not fit and carrying on with older ones. The model then reads an old message as if it
  came just before the new one.
- Returning the messages newest first.

```bash run
cd /workspace/02-tokens && python main.py
```

Press **Check**.
:::

:::step{type=try title="Which way of writing is cheapest?"}
```text
$ python main.py
  7 tokens  ['What', ' is', ' the', ' onion', ' rate', ' today', '?']
 11 tokens  ['a', 'aj', ' k', 'andy', 'acha', ' bh', 'av', ' kay', ' aa', 'he', '?']
  8 tokens  ['आज', ' कां', 'द्य', 'ाचा', ' भाव', ' काय', ' आहे', '?']

fits in 25 tokens: ['My cold storage booking is 40 crates.', 'Can I add 20 more crates next week?']
```

The same question three ways. English: 7 tokens, one for each of the six words and one for the question mark. Marathi in
Devanagari: only 8, because `o200k_base` has pieces like `भाव` (price) and `काय` (what). Marathi typed with English
letters: **11**, the most expensive, because "kandyacha" is not a common English piece and gets cut into `k`, `andy`,
`acha`.

The surprise is that the way many members actually type is the one that costs the most: 11 tokens against 7, about 57%
more than English. On Navin's scale that is a tiny amount per question; on millions of questions it is a line in a
budget. Measure, do not assume.
:::

:::step{type=predict title="Guess first"}
:::question
A conversation has grown to 1,200,000 tokens, more than the model's window. What must the application do?
:::
- [ ] Nothing: the model reads as much as fits and skips the rest
- [x] Send less of it: drop the oldest messages, or put a short summary in their place
- [ ] Send the conversation in two calls and join the two answers
:::explain
A request larger than the window is refused with an error, so the application has to choose what to send. Keeping the
newest messages (this chapter) and summaries (chapter 22) are the two common ways. Two calls do not help: each call
starts from nothing, so neither answer would know the other half.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why do tokenizers use pieces instead of whole words?
:::
- [ ] A piece is shorter than a word, so every text becomes cheaper
- [ ] A vocabulary of whole words would work for English only
- [x] Pieces can spell any word, name or typo
:::explain
The vocabulary has a fixed size and still covers everything: with pieces nothing is ever unknown. With whole words, every
new name would be.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why count tokens yourself, before calling the model?
:::
- [x] To know what the call will cost, and whether the text fits into the window
- [ ] The model refuses a request that does not state its token count
- [ ] A text that was counted first gets a more careful answer
:::explain
The model counts too, and bills you for it. Counting first lets you decide what to send.
:::
:::

:::step{type=deep-dive title="Go deeper: tokens in practice"}
**Different models, different tokenizers.** Claude, Gemini and Llama each have their own vocabulary, so the same text is
a different number of tokens for each. Count with the tokenizer of the model you call.

**Output tokens cost more.** The answer is tokens too. For `gpt-6-luna`, OpenAI's list price is $0.10 per million input
tokens and $0.50 per million output tokens (December 2026): an output token costs five times an input token. Other
models have other prices and other ratios. Some models also write hidden notes before they answer, and those are paid like
the answer (chapter 8). Chapter 9 works out what Navin's questions cost.

**The tokens around a message.** Every model reply says how many tokens it used, and chapter 6 reads that number. It is
always a little higher than `count_tokens`, because the API wraps each message in marks that say who speaks and where the
message ends. With `gpt-6-luna` we measured 4 tokens for each message and 2 more for the request: 6 extra for one
question, 18 extra for this chapter's four messages. An application that works close to a limit adds them to its count.

**Why the code names the vocabulary, not the model.** tiktoken can look a vocabulary up by the model's name, but only for
models it knows. Ours (tiktoken 0.14.0) does not list this one yet: `tiktoken.encoding_for_model("gpt-6-luna")` stops with
a `KeyError` that says "Could not automatically map gpt-6-luna to a tokeniser". That is why `tokens.py` asks for
`o200k_base`, and why we compared our counts with the bill before trusting them.

**A text that looks like a mark.** The vocabulary also has a few marks that are not normal text. `<|endoftext|>` is one: in
training it stands between two documents. If somebody types exactly these letters, `encode` stops with a `ValueError`
("Encountered text corresponding to disallowed special token"), so one such message could stop a help desk that anyone may write
to. `ENCODING.encode(text, disallowed_special=())` reads the letters like any other text: `hello <|endoftext|> world` is then 9
tokens. Check accepts your function with this addition too.
:::

:::step{type=recap}
You can now:

- explain what tokens and a tokenizer's vocabulary are, how the pieces are found, and why "gaon" is one and "Pimpalgaon" is not;
- count tokens with tiktoken and `o200k_base`;
- keep the newest messages within a token budget;
- show, with real numbers, that the same question costs different amounts in different scripts.

Next, chapter 3: embeddings. Meaning as a list of numbers, so a program can find "kanda bhav" from "onion rate".

:::photo{src="/lesson-images/langchain/lc-02-notes.webp" alt="Handwritten notes about tokens: Models read tokens, not words or letters. Each tokenizer has its own fixed vocabulary of pieces. With o200k_base, our question took 7 tokens in English and 8 in Devanagari. Marathi in English letters took 11, the most. A context window limits how many tokens fit in one call. Keep the newest messages that fit the budget." ai="true"}
One page of notes for this chapter.
:::
:::
