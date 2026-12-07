:::step{type=story title="Daily challenge: Whose turn on call?"}
:::character{name="Dev" role="On-call lead"}
Five engineers share on-call duty. Each week the list moves along by one; after a holiday it moves by three. Dev wants the rota for any number of weeks ahead.
:::

:::mission
Solve it in `d08-rotate/rota.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Rotating right by `k` moves the last `k` items to the front. Because rotating by the list's length gives the same list, `k % len(items)` keeps `k` small. Slicing does the rest.

```python
print(7 % 5)
```
:::

:::step{type=predict title="Guess first"}
:::question
Rotating `[a, b, c]` right by 4 gives...
:::
- [x] `[c, a, b]`
- [ ] `[b, c, a]`
- [ ] An error
:::explain
4 % 3 is 1: one step right, so `c` comes to the front.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d08-rotate && python3 -c 'from rota import rotate; print(rotate(["a", "b", "c", "d", "e"], 1))'
```
:::

:::step{type=task task=rotate title="Whose turn on call?" file="d08-rotate/rota.py" line="1"}
Write `rotate(items, k)` in `d08-rotate/rota.py`: a new list rotated right by `k` (any `k` of 0 or more). An empty list stays empty. Do not change the list passed in.
:::

:::step{type=recap}
- k % len(items) removes full turns.
- Two slices make a rotation.
- Return a new list; do not surprise the caller.
:::
