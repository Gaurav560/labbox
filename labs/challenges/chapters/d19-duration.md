:::step{type=story title="Daily challenge: How long did the build take?"}
:::character{name="Irfan" role="Build engineer"}
The build server logs durations in seconds: 3725, 59, 86400. Irfan wants the dashboard to say 1h 2m 5s instead.
:::

:::mission
Solve it in `d19-duration/duration.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
`divmod(a, b)` gives the quotient and the remainder at once. Divide seconds by 3600 for hours, the rest by 60 for minutes; what is left is seconds. Show only the parts that are not zero.

```python
print(divmod(3725, 3600))
```
:::

:::step{type=predict title="Guess first"}
:::question
What should `human_time(3600)` give?
:::
- [x] `1h`
- [ ] `1h 0m 0s`
- [ ] `60m`
:::explain
Zero parts are left out, so an exact hour is just `1h`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d19-duration && python3 -c 'from duration import human_time; print(human_time(3725))'
```
:::

:::step{type=task task=human_time title="How long did the build take?" file="d19-duration/duration.py" line="1"}
Write `human_time(seconds)` in `d19-duration/duration.py`: hours, minutes and seconds such as `"1h 2m 5s"`, leaving out zero parts (`"2m"`, `"1h 5s"`). Zero seconds gives `"0s"`; hours may go past 24 (`"25h"`). A negative number raises `ValueError`.
:::

:::step{type=recap}
- divmod gives quotient and remainder together.
- Leave out zero parts for a readable duration.
- Reject impossible input instead of printing nonsense.
:::
