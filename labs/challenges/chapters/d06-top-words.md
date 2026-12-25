:::step{type=story title="Daily challenge: The words customers use most"}
:::character{name="Rohan" role="Support lead"}
Rohan reads a thousand support messages a week. Before the Monday meeting he wants the three words customers use most, ignoring case.
:::

:::mission
Write `top_words(text, n)` in `d06-top-words/words.py`, then press **Check**: `top_words("Refund refund delay app delay refund", 2)` gives `["refund", "delay"]`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
`collections.Counter` counts for you. After that the words have to be put in order by **two rules**: first the count, the highest in front, and on a tie the alphabet. With both rules the list is the same every time.

```python
from collections import Counter
print(Counter("a b a".split()))
```

This prints `Counter({'a': 2, 'b': 1})`.
:::

:::step{type=predict title="Guess first"}
:::question
What does `sorted([(2, "late"), (1, "app"), (2, "delay")])` put first?
:::
- [ ] `(2, "late")`
- [ ] `(2, "delay")`
- [x] `(1, "app")`
:::explain
Pairs are compared part by part: the smaller number comes first, and on a tie the word that is earlier in the alphabet. You want the highest count first, so think about what to do with that number.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d06-top-words && python3 -c 'from words import top_words; print(top_words("Refund refund delay app delay refund", 2))'
```
:::

:::step{type=task task=top_words title="The words customers use most" file="d06-top-words/words.py" line="1"}
Write `top_words(text, n)` in `d06-top-words/words.py`. It gives back a list of the `n` most common words, the most common one first. Words that come equally often stand in alphabetical order. When there are fewer than `n` different words, all of them are in the list.

`Refund` and `refund` are the same word: give it back in small letters. Words have spaces between them, and several spaces in a row count as one. There are no commas and no full stops in the text.
:::

:::step{type=recap}
- `Counter` counts in one line.
- Two rules, count and alphabet, settle every tie.
- The same input gives the same list every time. People can compare such lists.
:::
