:::step{type=story title="One word at a time"}
When Navin answers "Today's onion rate is Rs 1,850 per quintal.", the model behind it writes that sentence **one token
at a time**. With the tokenizer of chapter 2 the answer is 13 tokens: it picks "Today's" (one token), then, reading
everything so far, picks " onion", then " rate", and so on, each time choosing from about 200,000 possible next
tokens. A whole answer is that loop, run once per token. (Whether a model also plans ahead inside, before it writes, is
still being researched; what is certain is that the words come out one token at a time.)

Two ideas make that loop work, and both are small enough to write in plain Python. **Softmax** turns the model's raw
scores for every possible next token into probabilities, and its **temperature** decides how adventurous the choice
is. **Attention** lets each word decide which other words matter for it: what "it" refers to, which crop "the rate"
is about.

:::mission
Write softmax with a temperature and the attention weights of a transformer, and watch both change real choices.
:::
:::

:::step{type=concept title="From scores to probabilities: softmax" file="04-transformers/attention.py" line="5-8"}
At each step the model gives every token in its vocabulary a score, called a **logit**. Scores can be any number,
positive or negative; higher means "more likely next". **Softmax** turns them into probabilities that are positive and
add up to 1. `exp(x)` below is e (about 2.718) raised to the power x, which is always positive and grows fast:

```text
softmax(s)[i] = exp(s[i] / T) / (exp(s[0] / T) + exp(s[1] / T) + ...)
```

`T` is the **temperature**:

| Temperature | Effect | Used for |
|---|---|---|
| 0 | The top score wins: steady answers (a model behind an API can still change its words, chapter 8) | Facts, extraction: Navin's answers (chapter 8) |
| Low (0.2) | The top score takes almost everything | Answers that should vary only a little |
| 1.0 | The model's own probabilities | General chat |
| High (2.0) | Choices flatten out; unlikely tokens get a chance | Brainstorming |

Here is the whole calculation by hand, for the scores 2, 1 and 0 at temperature 1:

| Score | `exp(score)` | Divided by the sum |
|---|---|---|
| 2 | 7.389 | 7.389 / 11.107 = **0.665** |
| 1 | 2.718 | 2.718 / 11.107 = **0.245** |
| 0 | 1.000 | 1.000 / 11.107 = **0.090** |

"Divide each number by the sum of all of them" is how shares are always made. Three farmers bring crates to the market:

```python
crates = [30, 50, 20]
total = sum(crates)
[c / total for c in crates]     # [0.3, 0.5, 0.2]: the shares add up to 1
```

One practical detail. `exp` grows so fast that Python gives up on large scores: `math.exp(1000)` stops with
`OverflowError: math range error`. The repair is to subtract the largest score from every score first. For our three
scores that gives 0, -1 and -2, then `exp` gives 1.000, 0.368 and 0.135, and the shares are 0.665, 0.245 and 0.090
again. Nothing changes in the result: every `exp` is smaller by the same factor, and so is their sum. And no number is
ever larger than 1.

Temperature 0 cannot go into this formula, because it would divide by zero. Programs treat it as a special case: take the
token with the highest score.
:::

:::step{type=task task=softmax_temperature title="Your turn: softmax with a temperature" file="04-transformers/attention.py" line="5-8"}
`softmax(scores, temperature)` returns the scores unchanged. Make it return the list of probabilities, one for each score,
in the same order. You may expect a temperature above 0.

| Call | Must give (rounded) |
|---|---|
| `softmax([2.0, 1.0, 0.0])` | 0.665, 0.245, 0.090 |
| `softmax([2.0, 1.0], 0.5)`, a low temperature | 0.881, 0.119 |
| `softmax([2.0, 1.0], 2.0)`, a high temperature | 0.622, 0.378 |
| `softmax([1000.0, 999.0])`, large scores | 0.731, 0.269, and no `OverflowError` |

Your function returns the full numbers; there is no need to round. Put them into a new list, and leave the scores as they
came: `main.py` uses the same scores three times.

The usual slips:

- Dividing by the temperature after `exp` instead of before. Then it cancels out in the shares, and every temperature
  gives the same result.
- Taking `exp` of the scores as they are. That works for small scores and stops at 1000.

See it work before you press Check. The last call has the large scores:

```bash run
cd /workspace/04-transformers && python -c 'from attention import softmax; print(softmax([2.0, 1.0, 0.0])); print(softmax([2.0, 1.0], 0.5)); print(softmax([1000.0, 999.0]))'
```

```text
[0.6652409557748218, 0.24472847105479764, 0.09003057317038046]
[0.8807970779778823, 0.11920292202211755]
[0.7310585786300049, 0.2689414213699951]
```

(The last digits can differ a little.)

Press **Check**.
:::

:::step{type=history title="Attention is all you need"}
:::before{title="Reading in a line"}
Before 2017, language models read one word after another, carrying a memory forward (recurrent networks). Long
sentences faded: by the end, the beginning was half forgotten, and nothing could run in parallel.
:::

In **2014** Dzmitry Bahdanau, Kyunghyun Cho and Yoshua Bengio added **attention** to translation models: while writing
each word, the model could look back at every word of the source sentence and weigh which ones mattered. In **June
2017**, eight researchers, most of them at Google (Ashish Vaswani and colleagues), published **"Attention Is All You
Need"**: a model made of attention alone, the **transformer**, with no recurrence at all. Every word looks at every
other word at once, which made training fast on graphics cards. GPT (**2018**) and GPT-3 (**2020**) are transformers,
and OpenAI describes GPT-4 as "a Transformer-style model". (OpenAI's page about `gpt-6-luna`, the model behind Navin, does
not say how it is built.)

:::solved
**Every word sees every word.** Long-range meaning ("it" referring to something ten words back) without forgetting,
and training that runs in parallel on huge amounts of text.
:::

:::timeline
- **2014** Attention for translation.
- **2017** The transformer.
- **2018** GPT.
- **2020** GPT-3: 175 billion **parameters** (the learned numbers inside the model).
:::
:::

:::step{type=concept title="Attention: which words matter to this word?" file="04-transformers/attention.py" line="11-13"}
Take "The farmer sprayed the vines because it rained". Which other words matter for "it"? In a transformer, every
word (every token, really) gets three vectors: a **query** (what am I looking for?), a **key** (what do I offer?) and a
**value** (what I pass on). The attention of one word on the others is:

1. score each key: the dot product of the query with that key, divided by the square root of **how many numbers** the
   query has (so that vectors with many numbers do not make the scores huge);
2. softmax the scores into weights that add up to 1.

"How many numbers" in step 1 is a plain count. It is not the length of chapter 3, for which you added up squares.

By hand, for the query `[2, 0]` and two keys. The vectors have 2 numbers, and the square root of 2 is 1.414:

| Key | Dot product with `[2, 0]` | Score | Weight after softmax |
|---|---|---|---|
| `[1, 1]` | 2 x 1 + 0 x 1 = 2 | 2 / 1.414 = 1.414 | **0.804** |
| `[0, 3]` | 2 x 0 + 0 x 3 = 0 | 0 / 1.414 = 0 | **0.196** |

The query points along the first number, and so does the first key, so it gets most of the attention.

The weights say how much of each word's value flows into the meaning of "it". A real model learns how to make the
query and key vectors during training, uses vectors of hundreds or thousands of numbers, and runs many attention
**heads** (separate attention calculations) side by side; the arithmetic of one head is the same as yours.

:::diagram{name="lc-next-token"}
The real tokens of Navin's answer. Each pass reads everything so far, scores every possible next token, and adds the
one it picks.
:::
:::

:::step{type=task task=attention_weights title="Your turn: attention weights" file="04-transformers/attention.py" line="11-13"}
`attention(query, keys)` returns a zero for each key. Make it return the attention weights: one number for each key, in
the order of `keys`, together 1. It follows the two steps of the last page, and `softmax`, which you just wrote, does the
second one (at temperature 1).

| Call | Must give (rounded) |
|---|---|
| `attention([1, 0], [[1, 0], [0, 1]])` | 0.670, 0.330 |
| `attention([1, 1, 0, 2], [[1, 0, 1, 1], [0, 1, 0, 0], [2, 0, 0, 1]])` | 0.331, 0.122, 0.547 |

You wrote a dot product in chapter 3. Here you need one for every key.

The usual slips:

- Dividing by how many numbers the query has, and forgetting the square root.
- Using chapter 3's length of the query. For `[1, 0]` that length is 1. But the query has 2 numbers, so divide by the square
  root of 2.
- Counting the keys instead of the numbers in the query. In the second example the query has 4 numbers and there are 3
  keys, so the square root of 4 is the right one.

```bash run
cd /workspace/04-transformers && python main.py
```

Press **Check**.
:::

:::step{type=try title="Temperature and attention, in numbers"}
```text
$ python main.py
temperature 0.2: rate 0.88, price 0.12, spray 0.00, harvest 0.00
temperature 1.0: rate 0.49, price 0.33, spray 0.10, harvest 0.07
temperature 2.0: rate 0.38, price 0.31, spray 0.17, harvest 0.15

attention of 'it': farmer 0.27, vines 0.39, rained 0.34
```

The four scores in `main.py` are made up to look like a model's after "What is today's onion ...". The same four scores
give very different choices. At 0.2, "rate" wins 88% of the time and "spray" almost never (0.03%, shown as 0.00). At
2.0, "spray" gets 17%: an answer could go somewhere odd. That is why Navin will run at temperature 0 (chapter 8).

The attention numbers come from small made-up vectors, so read them as arithmetic practice: with these vectors, "it"
looks most at "vines". That is not what "it" means here: in "it rained", English uses an empty "it" that refers to
nothing. In a trained model the learned vectors decide what each word looks at. Attention is a mechanism; what it
attends to is learned.

Did you notice that "rained" comes *after* "it"? Our little program lets a word look in both directions. So does a
transformer that only reads. One that writes, like GPT, lets each token look only at the tokens before it, because the
next ones do not exist yet.
:::

:::step{type=predict title="Guess first"}
:::question
Navin should answer "What is the onion rate?" in nearly the same way every time. Which temperature fits?
:::
- [x] 0, or close to it
- [ ] 1.0, the model's own probabilities
- [ ] 2.0, so that every word gets a fair chance
:::explain
A low temperature lets the most likely token win almost always, so the answers stay steady.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is always true of the numbers that softmax returns?
:::
- [ ] They are the same scores, sorted from high to low
- [x] They add up to 1, and none is negative
- [ ] The highest of them is always more than a half
:::explain
That is what makes them probabilities, so a program can choose with them. The highest one can be well below a half: at
temperature 2.0, "rate" won with 0.38.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What made the transformer faster to train than the models before it?
:::
- [ ] It has fewer parameters, so there is less to learn
- [ ] It skips the words that do not matter for the answer
- [x] It reads all words of a text at once, instead of one after the other
:::explain
In a recurrent model every word had to wait for the word before it. A transformer handles the whole text in parallel,
which is what graphics cards are good at.
:::
:::

:::step{type=deep-dive title="Go deeper: from attention to an answer"}
**The full loop.** A transformer stacks dozens of layers of attention and small neural networks; the last layer gives a
score to every token; softmax and sampling pick one; the token is appended and the loop runs again.

**Why output tokens cost more.** The whole question is read in one pass, all its tokens together; but each output token
needs its own pass, one after another. That is a large part of why output tokens are priced higher than input tokens
(chapter 9).

**Context and cost.** Attention compares every token with every other, so its work grows with the square of the
context length. Long prompts are slower, and they cost more as well.
:::

:::step{type=recap}
You can now:

- turn scores into probabilities with softmax, and explain temperature;
- compute attention weights from a query and keys;
- describe how a transformer writes an answer one token at a time;
- choose a temperature for a help desk, and say why.

That ends Part 1. Next, chapter 5: Navin's first call to a real model, with nothing but an HTTP request.

:::photo{src="/lesson-images/langchain/lc-04-notes.webp" alt="Handwritten notes about transformers: A model writes its answer one token at a time. Softmax turns scores into probabilities that add up to 1. Temperature 0 picks the top token, so answers stay steady. Attention lets each token weigh every other token. What a model attends to is learned in training. The transformer was published in 2017." ai="true"}
One page of notes for this chapter.
:::
:::
