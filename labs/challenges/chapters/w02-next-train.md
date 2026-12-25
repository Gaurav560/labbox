:::step{type=story title="Weekly challenge: The next train"}
:::character{name="Sunita" role="Station app developer"}
Platform 3's display shows departures as `HH:MM`. Sunita writes the function behind the "next train" line. It has to be right at every minute of the day, also when the last train of the night has just left.
:::

:::mission
Finish `next_departure(timetable, now)` in `w02-next-train/trains.py`, then press **Check**: `next_departure(["06:45", "09:10", "18:30"], "08:00")` gives `"09:10"`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Which of two times comes first? There are two good ways to ask Python here.

- As **numbers**: `06:45` is 6 * 60 + 45 = 405 minutes after midnight. A later time always has a bigger number.
- As **texts**: Python compares texts letter by letter, from the left. Every time here has two digits for the hour, so `"06:45" < "18:30"` is `True`, the order of the day. Without the zero it goes wrong: `"6:45" < "18:30"` is `False`, because `6` comes after `1`.

Either way, the day ends at midnight, and the question does not. So think of the minutes of the day at which no time in the list is later than now.
:::

:::step{type=predict title="Guess first"}
:::question
It is `23:50`, the last train has left, and the first one in the timetable is `05:10`. What does the "next train" line say?
:::
- [ ] Nothing: no train is left today
- [x] `05:10`
- [ ] `23:50`
:::explain
After the last train of today, the next one is the first train of tomorrow.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/w02-next-train && python3 -c "from trains import next_departure; print(next_departure(['06:45', '09:10', '18:30'], '08:00'))"
```

For now this prints `None`. When your function is right, it prints `09:10`.
:::

:::step{type=task task=next_departure title="The next train" file="w02-next-train/trains.py" line="1"}
Finish `next_departure(timetable, now)` in `w02-next-train/trains.py`. `timetable` is a list of times such as `"06:45"`, in any order, and `now` is one such time. Hours and minutes always have two digits, from `"00:00"` to `"23:59"`.

- The answer is the first departure that is not before `now`. A train that leaves exactly now still counts.
- When no train is left today, the answer is the first one of tomorrow: the earliest time in the timetable.
- When the timetable is empty, the answer is `None`.

| Call | Answer |
|---|---|
| `next_departure(["06:45", "09:10", "18:30"], "08:00")` | `"09:10"` |
| `next_departure(["18:30", "06:45"], "18:30")` | `"18:30"`: it leaves exactly now |
| `next_departure(["18:30", "06:45"], "23:50")` | `"06:45"`: tomorrow's first train |
| `next_departure([], "10:00")` | `None` |

Then press **Check**.
:::

:::step{type=recap}
- Before you compare, give the values an order that you can trust: minutes after midnight, or texts with all their zeros.
- The number is only for comparing. The answer is the time as it stands in the list.
- The end of the day is a case of its own, and so is an empty list.
:::
