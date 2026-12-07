:::step{type=story title="Daily challenge: Booked hours"}
:::character{name="Leela" role="Lab scheduler"}
The university's microscope is booked in overlapping slots, `(9, 11)`, `(10, 12)`, `(14, 15)`. Leela needs the hours it is actually busy.
:::

:::mission
Solve it in `d09-merge-ranges/hours.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**Merging intervals**: sort by start; walk them; if the next one starts before (or when) the current one ends, stretch the current end; otherwise the current one is finished and the next begins.
:::

:::step{type=predict title="Guess first"}
:::question
Merge `(1, 3)` and `(3, 5)`.
:::
- [x] `(1, 5)`
- [ ] `(1, 3), (3, 5)`
- [ ] `(3, 3)`
:::explain
They touch at 3, so the machine is busy from 1 to 5 without a gap.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d09-merge-ranges && python3 -c 'from hours import merge; print(merge([(9, 11), (10, 12), (14, 15)]))'
```
:::

:::step{type=task task=merge title="Booked hours" file="d09-merge-ranges/hours.py" line="1"}
Write `merge(slots)` in `d09-merge-ranges/hours.py`: overlapping or touching `(start, end)` pairs merged, sorted by start, as a list of tuples.
:::

:::step{type=recap}
- Sort, then merge in one pass.
- Touching slots merge too.
- Keep the larger end when a slot sits inside another.
:::
