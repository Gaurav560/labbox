:::step{type=story title="Daily challenge: The longest practice streak"}
:::character{name="Sana" role="Music teacher"}
Sana's students log the days they practise, as day numbers in the term (day 1, day 2, ...), in any order and sometimes twice. She gives a badge for the longest run of days in a row.
:::

:::mission
Solve it in `d16-streak/streak.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Put the days in a **set**: duplicates go and lookups are fast. A run starts at a day whose previous day is not in the set; from there, count upward while the next day is present. Each day is visited a few times at most, so it stays fast on long lists.

```python
days = {3, 4, 9}
print(2 in days, 4 in days)
```
:::

:::step{type=predict title="Guess first"}
:::question
Days `[4, 2, 3, 3, 10, 11]`: what is the longest streak?
:::
- [x] 3
- [ ] 4
- [ ] 2
:::explain
2, 3, 4 is a run of three (the repeated 3 counts once); 10, 11 is a run of two.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d16-streak && python3 -c 'from streak import longest_streak; print(longest_streak([4, 2, 3, 3, 10, 11]))'
```
:::

:::step{type=task task=longest_streak title="The longest practice streak" file="d16-streak/streak.py" line="1"}
Write `longest_streak(days)` in `d16-streak/streak.py`: the length of the longest run of consecutive day numbers. Repeats count once; an empty list gives 0.
:::

:::step{type=recap}
- Sets turn repeated lookups into fast ones.
- Start runs only at their first day to avoid recounting.
- Duplicates and empty input are part of the problem, not exceptions to it.
:::
