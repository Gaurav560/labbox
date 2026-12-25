:::step{type=story title="Daily challenge: Same letters, new word"}
:::character{name="Fatima" role="Puzzle page editor"}
The weekend paper runs an anagram puzzle, and readers send in answers by the hundred. Fatima wants a quick check of whether an answer uses exactly the clue's letters.
:::

:::mission
Write `is_anagram(a, b)` in `d12-anagram/anagram.py`, then press **Check**: `is_anagram("listen", "silent")` gives `True`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Two phrases are **anagrams** when they use the same letters the same number of times. The order does not matter, so it has to go. There are two good ways: count each letter, or put the letters of both phrases in the same order. Before that, make everything equal that should not count: capital letters and spaces.

```python
print(sorted("cab"))
```

This prints `['a', 'b', 'c']`: a text goes in, and a list of its letters comes out.
:::

:::step{type=predict title="Guess first"}
:::question
Are `"Dormitory"` and `"dirty room"` anagrams?
:::
- [x] Yes
- [ ] No: different lengths
- [ ] No: the case differs
:::explain
Without the space, and with case ignored, both have the same nine letters: d, i, m, t and y once, o and r twice.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d12-anagram && python3 -c 'from anagram import is_anagram; print(is_anagram("listen", "silent"))'
```
:::

:::step{type=task task=is_anagram title="Same letters, new word" file="d12-anagram/anagram.py" line="1"}
Write `is_anagram(a, b)` in `d12-anagram/anagram.py`. It gives back `True` when both phrases use the same letters the same number of times, and `False` otherwise.

A capital letter is the same as a small one, and spaces do not count, wherever they stand and however many there are. There is nothing but letters and spaces in the phrases. The same word twice counts as well.
:::

:::step{type=recap}
- Make things equal first: case and spaces.
- Compare how often each letter comes, and not only which letters there are.
- Counting and sorting both work.
:::
