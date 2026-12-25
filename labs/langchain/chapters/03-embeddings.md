:::step{type=story title="Same question, no words in common"}
The co-op has five questions it answers every day, written up as an FAQ. A member types "kanda bhav kay aahe aaj?" The
FAQ entry is "What is today's onion rate?". They share no word at all, yet they mean the same thing. Chapter 1's rules
could never connect them.

What connects them is an **embedding**: a list of numbers that stands for the meaning of a text, made by a model, so
that texts with similar meaning get similar numbers. With embeddings, "find the FAQ entry for this question" becomes
"find the closest list of numbers", which is plain arithmetic.

:::mission
Measure how close two embeddings are with cosine similarity, then find the closest FAQ question for five new questions,
using real embeddings from OpenAI.
:::
:::

:::step{type=concept title="Meaning as a point in space" file="03-embeddings/embeddings.py" line="1-7"}
An **embedding model** is a model that turns a text into a **vector**: a list of numbers whose length is fixed for that
model. `vectors.json` holds real ones from OpenAI's `text-embedding-3-small`, made for this chapter with 256 numbers
each (this model gives up to 1,536; other models give other sizes):

```json
"What is today's onion rate?": [-0.0303, -0.08319, 0.02585, ...256 numbers]
```

Each number on its own means nothing you could name. Together they place the text as a point in a space of 256
**dimensions** (one direction per number), where nearby points mean similar things. With only two numbers, every text
would be a dot on a sheet of paper, and texts with similar meanings would be dots close together; with 256 numbers it
is the same idea, in a space we cannot draw.

The model was trained on huge amounts of text so that this happens: texts used in similar ways end up close.
:::

:::step{type=history title="You shall know a word by the company it keeps"}
:::before{title="Words as entries in a list"}
Early language programs treated words as unrelated symbols: "onion" and "kanda" were as different as "onion" and
"loan".
:::

In **1957** the linguist J. R. Firth wrote: "You shall know a word by the company it keeps": words that appear in
similar sentences have similar meanings. In **2013** Tomas Mikolov and colleagues at Google published **word2vec**,
which learned a vector for every word from billions of words of text, so that similar words got nearby vectors.
Sentence embeddings followed. In **January 2024** OpenAI released `text-embedding-3-small` and `-large`, trained so that
the first numbers of a vector carry the most meaning: you can ask for fewer dimensions, as this chapter does, and keep
most of the quality.

:::solved
**Similar meaning, nearby numbers.** Search by meaning, also across languages (some work better than others), and the
foundation of retrieval in chapter 19.
:::

:::timeline
- **1957** Firth: meaning from context.
- **2013** word2vec.
- **2024** text-embedding-3, with shortenable vectors.
:::
:::

:::step{type=concept title="Cosine similarity" file="03-embeddings/embeddings.py" line="10-12"}
How close are two vectors? The usual measure is the **cosine similarity**: the cosine of the angle between the two
arrows from the origin to the two points.

```text
cosine(a, b) = (a1*b1 + a2*b2 + ...) / (length of a * length of b)
length of a  = square root of (a1*a1 + a2*a2 + ...)
```

| Cosine | The two vectors | Meaning |
|---|---|---|
| 1 | point the same way | the same meaning |
| 0 | at right angles | unrelated |
| -1 | point opposite ways | opposite (rare in practice) |

Only the direction counts, not the length: `[3, 4]` and `[6, 8]` have cosine 1. Worked by hand for `[3, 4]` and
`[4, 3]`: the top is 3 x 4 + 4 x 3 = 24, both lengths are 5, so the cosine is 24 / 25 = 0.96, nearly the same
direction.

The top of the formula has a name, the **dot product**: multiply the numbers in pairs and add the results. You have done
it before with a shopping bill. In Python:

```python
import math

crates = [2, 3]
prices = [40, 25]
sum(n * p for n, p in zip(crates, prices))     # 2 x 40 + 3 x 25 = 155

math.sqrt(49)                                  # 7.0, the square root
```

- `zip` walks two lists side by side: first `2` with `40`, then `3` with `25`.
- `sum(... for ...)` adds up one result for each pair.
- `math.sqrt` gives the square root, which a length needs.

Real texts rarely come near 1 or -1. With this model, in this chapter, the best match scores 0.63, and pairs that are
not matches land between -0.05 and 0.34 (the picture in "Five questions" shows them all). So there is no fixed number
that means "related": a non-match (tomatoes against grapes, 0.34) can score higher than a real match (kanda bhav, 0.155).
:::

:::step{type=task task=cosine title="Your turn: cosine similarity" file="03-embeddings/embeddings.py" line="10-12"}
`cosine(a, b)` returns 0.0 for every pair. Turn the formula of the last step into Python, for two vectors of any size:

| Call | Must give |
|---|---|
| `cosine([1, 0], [1, 0])` | 1 |
| `cosine([1, 0], [0, 1])` | 0 |
| `cosine([1, 1], [-1, -1])` | -1 |
| `cosine([3, 4], [6, 8])` | 1: only the direction counts |
| `cosine([3, 4], [4, 3])` | 0.96 |

A tiny difference, such as 0.9999999999999998 for 1, is fine. Computers round most fractions a little. Do not round the result
yourself: with only two places after the point, two close scores would become equal.

The usual slips:

- Adding the two lengths instead of multiplying them. `[3, 4]` with itself then gives 2.5.
- Writing `top / length_a * length_b`. Python works from left to right, so this divides by one length and multiplies by the
  other. Brackets around the two lengths repair it.
- Forgetting the square root in a length.

See it work before you press Check:

```bash run
cd /workspace/03-embeddings && python -c 'from embeddings import cosine; print(cosine([1, 0], [0, 1])); print(cosine([3, 4], [6, 8])); print(cosine([3, 4], [4, 3]))'
```

```text
0.0
1.0
0.96
```

Press **Check**.
:::

:::step{type=task task=closest_question title="Your turn: the closest FAQ question" file="03-embeddings/embeddings.py" line="15-17"}
`closest_question(query, faq)` returns an empty text. `query` is the vector of a new question. `faq` is a dictionary: each
key is an FAQ question, and its value is that question's vector. Make the function return the FAQ question whose vector
is closest to `query`, measured with your `cosine`.

- It returns the question (the key), not the score.
- It works for any dictionary of this shape, not only for the co-op's five questions.

You can walk through the dictionary and keep the best so far, as in chapter 1. Python can also do that walk for you.
`max` takes a `key=`: a small function that says which number to compare. Here is the market that pays the most:

```python
prices = {"Lasalgaon": 1850, "Nashik": 1790, "Vashi": 2100}
max(prices, key=lambda market: prices[market])      # 'Vashi'
```

`max` goes through the keys of the dictionary, asks the `lambda` for a number for each one, and gives back the key with
the highest number.

The usual slips:

- Returning the highest cosine (a number) instead of the question it belongs to.
- Starting a loop with a best score of 0. A cosine can be negative. When all of them are, no question beats the 0, and the
  loop finds none.

When your function returns a question, run it on five real ones. (With the empty text it returns at the start, `main.py`
stops with `KeyError: ''`: there is no FAQ question with that name.)

```bash run
cd /workspace/03-embeddings && python main.py
```

Press **Check**.
:::

:::step{type=try title="Five questions, five right answers, one weak one"}
```text
$ python main.py
'kanda bhav kay aahe aaj?'                   -> "What is today's onion rate?" (0.155)
'Can I keep my tomatoes cold for a week?'    -> 'How much does cold storage cost?' (0.425)
'Is the office open on Sunday?'              -> 'When is the co-op office open?' (0.613)
'I need money to buy seeds'                  -> 'How much crop loan can I get?' (0.354)
'My vines were sprayed on Monday, can I pick them on Friday?' -> 'When can I harvest grapes after spraying?' (0.628)
```

Here is every score, not just the winners:

:::diagram{name="lc-cosine-matrix"}
Real cosines between the five new questions and the five FAQ questions; the highest in each row is the match.
:::

Every question found its FAQ entry, including "I need money to buy seeds", which shares no word with "crop loan", and
the vines question, which never says "grapes" or "harvest".

Now look at the numbers. "kanda bhav kay aahe aaj?" found the right entry with a cosine of only **0.155**, just 0.043
above the next one (office hours, 0.112). It was the closest of five, but not close. This model places Marathi typed in
English letters far from the English question, so the match is weak. With a sixth FAQ entry that happened to score a
little higher, it would have picked the wrong one. Compare the office and vines questions, which win by more than
0.37. Closest is not the same as close; chapter 18 adds a threshold so a weak match can say "no answer" instead.
:::

:::step{type=predict title="Guess first"}
:::question
You make a vector for the same question with a different embedding model, and compare it with the vectors in
`vectors.json`. What happens?
:::
- [ ] It works as before: a vector is a list of numbers, whoever made it
- [ ] The cosines get a little lower, but the best match stays the same
- [x] The cosines mean nothing: each model puts texts into a space of its own
:::explain
Every model places texts in its own way, so a cosine between two models is a number without a meaning. Python does not
warn you: it calculates it happily, and when one vector is longer, `zip` just leaves the rest out. Use one model, and
one number of dimensions, for everything you compare.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Two texts have a cosine of 0.95. What does that tell you?
:::
- [x] Their meanings are very similar
- [ ] They have about 95% of their words in common
- [ ] There is a 95% chance that one is a copy of the other
:::explain
A cosine compares the directions of two meaning vectors. It is not a percentage, and it knows nothing about shared words:
two texts can be close with no word in common.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is a closest match with cosine 0.155 risky?
:::
- [ ] A cosine below 0.5 means that a vector was made wrongly
- [x] It was only the best of five questions, and may still be a wrong one
- [ ] A question in Marathi cannot be compared with English ones
:::explain
"Closest" always returns something, even when nothing fits. A threshold decides whether that something is good enough
(chapter 18). Marathi and English can be compared: this match was right, but it won by very little.
:::
:::

:::step{type=deep-dive title="Go deeper: embeddings in practice"}
**Cost.** `text-embedding-3-small` costs $0.02 per million tokens (OpenAI's list price, December 2026): the ten texts
here are 85 tokens (counted with `cl100k_base`, the tokenizer of OpenAI's embedding models), a tiny fraction of a cent.

**Dimensions.** More dimensions keep more detail but use more memory and slower search. 256 to 1,536 is usual for
small models; measure on your own data.

**Where vectors live.** Comparing a question with five vectors is instant. With a million documents you need a
**vector store** with a fast index (chapter 18).
:::

:::step{type=recap}
You can now:

- explain an embedding as a point in a space of meaning;
- compute cosine similarity, and read 1, 0 and -1;
- find the closest text by meaning, with no words in common;
- tell "closest" from "close", from real scores.

Next, chapter 4: inside a transformer, attention and how a model picks its next word.

:::photo{src="/lesson-images/langchain/lc-03-notes.webp" alt="Handwritten notes about embeddings: An embedding is a list of numbers that stands for meaning. Our model gives 256 numbers here; each model has its own size. Cosine similarity compares directions: 1 means the same. Texts with no words in common can still match. Our weakest match won by only 0.043. Closest is not the same as close." ai="true"}
One page of notes for this chapter.
:::
:::
