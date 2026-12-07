:::step{type=story title="Daily challenge: The words customers use most"}
:::character{name="Rohan" role="Support lead"}
Rohan reads a thousand support messages a week. Before the Monday meeting he wants the three words customers use most, ignoring case.
:::

:::mission
Solve it in `d06-top-words/words.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
`collections.Counter` counts items. Sorting by **two keys** settles ties: by count, highest first, then alphabetically, so the result is the same every time.

```python
from collections import Counter
print(Counter("a b a".split()))
```
:::

:::step{type=predict title="Guess first"}
:::question
`sorted(pairs, key=lambda p: (-p[1], p[0]))` sorts by...
:::
- [ ] Name, then count
- [x] Count, highest first, then name
- [ ] Count, lowest first
:::explain
The minus sign puts high counts first; the name breaks ties alphabetically.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d06-top-words && python3 -c 'from words import top_words; print(top_words("Refund refund delay app delay refund", 2))'
```
:::

:::step{type=task task=top_words title="The words customers use most" file="d06-top-words/words.py" line="1"}
Write `top_words(text, n)` in `d06-top-words/words.py`: the `n` most common words (lower case, split on spaces), most common first, ties in alphabetical order.
:::

:::step{type=recap}
- Counter counts in one line.
- A key with two parts settles ties.
- Stable rules make results repeatable.
:::
