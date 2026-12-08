:::step{type=story title="Daily challenge: Same letters, new word"}
:::character{name="Fatima" role="Puzzle page editor"}
The weekend paper runs an anagram puzzle, and readers send in answers by the hundred. Fatima wants a quick check of whether an answer uses exactly the clue's letters.
:::

:::mission
Solve it in `d12-anagram/anagram.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Two phrases are **anagrams** when they use the same letters the same number of times. Ignore case and spaces, then compare the letter counts: `collections.Counter` counts for you, or sort both and compare.

```python
from collections import Counter
print(Counter("listen") == Counter("silent"))
```
:::

:::step{type=predict title="Guess first"}
:::question
Are `"Dormitory"` and `"dirty room"` anagrams?
:::
- [x] Yes
- [ ] No: different lengths
- [ ] No: the case differs
:::explain
Without the space and with case ignored, both use d, o, r, m, i, t, o, r, y once each in total.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d12-anagram && python3 -c 'from anagram import is_anagram; print(is_anagram("listen", "silent"))'
```
:::

:::step{type=task task=is_anagram title="Same letters, new word" file="d12-anagram/anagram.py" line="1"}
Write `is_anagram(a, b)` in `d12-anagram/anagram.py`: `True` when the two phrases use the same letters the same number of times, ignoring case and spaces.
:::

:::step{type=recap}
- Normalise first: case and spaces.
- Compare counts, not just the set of letters.
- Counter or sorting both work.
:::
