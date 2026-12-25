:::step{type=story title="Daily challenge: The longest practice streak"}
:::character{name="Sana" role="Music teacher"}
Sana's students log the days they practise, as day numbers in the term (day 1, day 2, ...), in any order and sometimes twice. She gives a badge for the longest run of days in a row.
:::

:::mission
Write `longest_streak(days)` in `d16-streak/streak.py`, then press **Check**: `longest_streak([8, 1, 2, 9, 3])` gives `3`, for the days 1, 2 and 3. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Put the days in a **set**: repeats disappear, and `in` finds a day at once, however many there are. A run begins at a day whose day before is not in the set. From there, count on as long as the next day is there. So every run is counted only once, and a long list stays quick.

```python
days = {3, 4, 9}
print(2 in days, 4 in days)
```

This prints `False True`.
:::

:::step{type=predict title="Guess first"}
:::question
Days `[4, 2, 3, 3, 10, 11]`: what is the longest streak?
:::
- [ ] 4
- [x] 3
- [ ] 2
:::explain
2, 3 and 4 are a run of three, and the second 3 is the same day. 10 and 11 are a run of two.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d16-streak && python3 -c 'from streak import longest_streak; print(longest_streak([4, 2, 3, 3, 10, 11]))'
```
:::

:::step{type=task task=longest_streak title="The longest practice streak" file="d16-streak/streak.py" line="1"}
Write `longest_streak(days)` in `d16-streak/streak.py`. It gives back the number of days in the longest run: the most days that follow one another without a gap. The days come in any order, and a day that was logged twice counts once. An empty list gives `0`.

The list can hold 50,000 days, and the answer should be there in a second or two.
:::

:::step{type=recap}
- A set makes repeated questions fast.
- Count a run only from its first day, or you count it again and again.
- Repeats and an empty list belong to the problem. They are no exceptions.
:::
