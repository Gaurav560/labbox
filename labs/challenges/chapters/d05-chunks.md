:::step{type=story title="Daily challenge: Seats in rows"}
:::character{name="Farah" role="Event organiser"}
Farah seats 137 guests in rows of 12 for a book launch. The list of names must be split into rows, and the last row may be short.
:::

:::mission
Write `chunks(items, size)` in `d05-chunks/rows.py`, then press **Check**: `chunks([1, 2, 3, 4, 5], 2)` gives `[[1, 2], [3, 4], [5]]`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A **slice** `items[a:b]` takes the items from `a` up to `b`, without `b` itself, and it never fails past the end of the list. When `a` goes through the list in steps of the row size, every slice is one row.

```python
print(list(range(0, 10, 4)))
```

This prints `[0, 4, 8]`: the places where rows of four begin.
:::

:::step{type=predict title="Guess first"}
:::question
What is `[1, 2, 3][2:10]`?
:::
- [x] `[3]`
- [ ] `[]`
- [ ] An IndexError
:::explain
A slice stops at the end of the list without an error: `[3]`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d05-chunks && python3 -c 'from rows import chunks; print(chunks([1, 2, 3, 4, 5], 2))'
```
:::

:::step{type=task task=chunks title="Seats in rows" file="d05-chunks/rows.py" line="1"}
Write `chunks(items, size)` in `d05-chunks/rows.py`. It gives back a list of rows: the items in their order, cut into lists of `size`. The last row may be shorter. An empty list has no rows, so it gives `[]`.

A `size` below 1 raises a `ValueError`. Leave `items` itself as it is: Farah still needs her list of names.
:::

:::step{type=recap}
- Slices stop at the end of the list without an error.
- `range(start, stop, step)` gives the start of every row.
- Impossible input gets a clear `ValueError`.
:::
