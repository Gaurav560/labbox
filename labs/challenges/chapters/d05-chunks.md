:::step{type=story title="Daily challenge: Seats in rows"}
:::character{name="Farah" role="Event organiser"}
Farah seats 137 guests in rows of 12 for a book launch. The list of names must be split into rows, and the last row may be short.
:::

:::mission
Solve it in `d05-chunks/rows.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A **slice** `items[a:b]` takes items from `a` up to, not including, `b`, and never fails past the end. Stepping `a` by the row size through the list gives every row.

```python
print(list(range(0, 10, 4)))
```
:::

:::step{type=predict title="Guess first"}
:::question
What is `[1, 2, 3][2:10]`?
:::
- [ ] An IndexError
- [x] `[3]`
- [ ] `[]`
:::explain
A slice stops at the end of the list without an error: `[3]`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d05-chunks && python3 -c 'from rows import chunks; print(chunks([1, 2, 3, 4, 5], 2))'
```
:::

:::step{type=task task=chunks title="Seats in rows" file="d05-chunks/rows.py" line="1"}
Write `chunks(items, size)` in `d05-chunks/rows.py`: the list split into lists of `size`, the last one possibly shorter. `size` below 1 raises `ValueError`.
:::

:::step{type=recap}
- Slices stop at the end without errors.
- range(start, stop, step) gives every row's start.
- Bad input gets a clear ValueError.
:::
