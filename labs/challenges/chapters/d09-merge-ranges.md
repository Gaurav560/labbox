:::step{type=story title="Daily challenge: Booked hours"}
:::character{name="Leela" role="Lab scheduler"}
The university's microscope is booked in overlapping slots, `(9, 11)`, `(10, 12)`, `(14, 15)`. Leela needs the hours it is actually busy.
:::

:::mission
Write `merge(slots)` in `d09-merge-ranges/hours.py`, then press **Check**: `merge([(9, 11), (10, 12), (14, 15)])` gives `[(9, 12), (14, 15)]`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**Merging intervals** is easy once they are sorted by their start. Walk along them and keep an eye on the last busy time you have. Does the next slot start before that one ends, or exactly then? Then both are one busy time. If not, a new one begins.

```python
print(sorted([(14, 15), (9, 11), (10, 12)]))
```

This prints `[(9, 11), (10, 12), (14, 15)]`: pairs are sorted by their first number.
:::

:::step{type=predict title="Guess first"}
:::question
Merge `(1, 3)` and `(3, 5)`.
:::
- [x] `(1, 5)`
- [ ] `(1, 3), (3, 5)`
- [ ] `(3, 3)`
:::explain
They touch at 3, so the microscope is busy from 1 to 5 without a gap.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d09-merge-ranges && python3 -c 'from hours import merge; print(merge([(9, 11), (10, 12), (14, 15)]))'
```
:::

:::step{type=task task=merge title="Booked hours" file="d09-merge-ranges/hours.py" line="1"}
Write `merge(slots)` in `d09-merge-ranges/hours.py`. Every slot is a pair `(start, end)`, and the slots come in any order. Put slots together that overlap, or that only touch, like `(1, 3)` and `(3, 5)`.

Give back a list of tuples, sorted by start. No slots at all give `[]`.
:::

:::step{type=recap}
- Sort first, then one walk is enough.
- Slots that only touch belong together too.
- When a slot lies inside another one, keep the later end.
:::
