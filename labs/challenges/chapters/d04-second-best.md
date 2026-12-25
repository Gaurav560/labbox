:::step{type=story title="Daily challenge: The runner-up score"}
:::character{name="Tara" role="Quiz master"}
The college quiz gives a prize to the runner-up too. Scores repeat when teams tie, and sometimes only one team shows up.
:::

:::mission
Write `runner_up(scores)` in `d04-second-best/scores.py`, then press **Check**: `runner_up([85, 92, 78])` gives `85`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
The **second largest distinct** value counts every score only once, however many teams have it. A `set` drops the repeats, and `sorted` puts what is left in order. With fewer than two distinct scores there is no runner-up, and `None` says so honestly.

```python
print(sorted({3, 1, 3}))
```

This prints `[1, 3]`.
:::

:::step{type=predict title="Guess first"}
:::question
The scores are `[70, 90, 90]`. Which one is the runner-up?
:::
- [ ] `90`
- [x] `70`
- [ ] There is none
:::explain
The two 90s tie for first. The next distinct score is 70.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d04-second-best && python3 -c 'from scores import runner_up; print(runner_up([70, 90, 90]))'
```
:::

:::step{type=task task=runner_up title="The runner-up score" file="d04-second-best/scores.py" line="1"}
Write `runner_up(scores)` in `d04-second-best/scores.py`. It gives back the second largest of the distinct scores: a score that comes twice counts once. When there are fewer than two distinct scores, it gives back `None`, also for an empty list.

A score can be 0 or negative, and it counts like any other.
:::

:::step{type=recap}
- A set drops repeats.
- The runner-up is the second largest distinct value.
- Give back `None` when there is no answer, and not a number that looks like one.
:::
