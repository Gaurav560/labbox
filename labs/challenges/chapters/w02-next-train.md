:::step{type=story title="Weekly challenge: The next train"}
:::character{name="Sunita" role="Station app developer"}
Platform 3's display shows departures as `HH:MM`. Sunita writes the function behind the "next train" line: after the last train of the night, the answer is the first one tomorrow.
:::

:::mission
Solve it in `w02-next-train/trains.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Times are easiest as **minutes since midnight**: `06:45` is 405. Compare numbers, not strings, and when nothing is later today, wrap to the earliest departure. `divmod` turns minutes back into hours and minutes.
:::

:::step{type=predict title="Guess first"}
:::question
It is 23:50 and the first train is 05:10. The next train is...
:::
- [ ] None today, so none
- [x] 05:10 tomorrow
- [ ] 23:50
:::explain
After the last train, the next one is the first train of the next day.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/w02-next-train && python3 -c 'from trains import next_departure; print(next_departure(["06:45", "09:10", "18:30"], "08:00"))'
```
:::

:::step{type=task task=next_departure title="The next train" file="w02-next-train/trains.py" line="1"}
Write `next_departure(timetable, now)` in `w02-next-train/trains.py`: `timetable` is a list of `"HH:MM"` strings in any order, `now` a `"HH:MM"`; return the first departure at or after `now`, or the earliest one when none is left today. An empty timetable returns `None`.
:::

:::step{type=recap}
- Convert times to numbers before comparing.
- Sort with a key, keep the original strings.
- Wrap-around needs its own case.
:::
