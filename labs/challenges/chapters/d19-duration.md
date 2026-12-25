:::step{type=story title="Daily challenge: How long did the build take?"}
:::character{name="Irfan" role="Build engineer"}
The build server logs durations in seconds: 3725, 59, 86400. Irfan wants the dashboard to say 1h 2m 5s instead.
:::

:::mission
Write `human_time(seconds)` in `d19-duration/duration.py`, then press **Check**: `human_time(3725)` gives `"1h 2m 5s"`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
`divmod(a, b)` divides and gives you two results at once: how often `b` fits into `a`, and what is left over. Seconds divided by 3600 give the hours. What is left, divided by 60, gives the minutes. Then only the seconds are left.

```python
print(divmod(3725, 3600))
```

This prints `(1, 125)`: one hour, and 125 seconds are left.
:::

:::step{type=predict title="Guess first"}
:::question
What should `human_time(3600)` give?
:::
- [ ] `1h 0m 0s`
- [ ] `60m`
- [x] `1h`
:::explain
Parts that are zero are left out, so an hour exactly is just `1h`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d19-duration && python3 -c 'from duration import human_time; print(human_time(3725))'
```
:::

:::step{type=task task=human_time title="How long did the build take?" file="d19-duration/duration.py" line="1"}
Write `human_time(seconds)` in `d19-duration/duration.py`. It gives back a text with hours, minutes and seconds, such as `"1h 2m 5s"`, with one space between the parts. Parts that are zero are left out: `"2m"`, `"1h 5s"`. For 0 seconds the answer is `"0s"`.

There are no days, so the hours go on after 24. A negative number raises a `ValueError`.
:::

:::step{type=recap}
- `divmod` gives you the result and the rest together.
- A short text without zero parts is read faster.
- Refuse impossible input instead of printing nonsense.
:::
