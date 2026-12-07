:::step{type=story title="Daily challenge: The runner-up score"}
:::character{name="Tara" role="Quiz master"}
The college quiz gives a prize to the runner-up too. Scores repeat when teams tie, and sometimes only one team shows up.
:::

:::mission
Solve it in `d04-second-best/scores.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
The **second largest distinct** value ignores repeats of the largest. A `set` removes repeats; sorting it gives the order. With fewer than two distinct values there is no runner-up, and `None` says so honestly.

```python
print(sorted({3, 1, 3}))
```
:::

:::step{type=predict title="Guess first"}
:::question
Scores are `[70, 90, 90]`. Who is runner-up?
:::
- [ ] `90`
- [x] `70`
- [ ] No one
:::explain
The two 90s tie for first; the next distinct score is 70.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d04-second-best && python3 -c 'from scores import runner_up; print(runner_up([70, 90, 90]))'
```
:::

:::step{type=task task=runner_up title="The runner-up score" file="d04-second-best/scores.py" line="1"}
Write `runner_up(scores)` in `d04-second-best/scores.py`: the second largest distinct score, or `None` when there are fewer than two distinct scores.
:::

:::step{type=recap}
- A set removes repeats.
- The runner-up is the second largest distinct value.
- Return None when the answer does not exist.
:::
