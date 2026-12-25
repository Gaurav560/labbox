:::step{type=story title="Daily challenge: Whose turn on call?"}
:::character{name="Dev" role="On-call lead"}
Five engineers share on-call duty. Each week the list moves along by one; after a holiday it moves by three. Dev wants the rota for any number of weeks ahead.
:::

:::mission
Write `rotate(items, k)` in `d08-rotate/rota.py`, then press **Check**: `rotate(["a", "b", "c", "d", "e"], 2)` gives `["d", "e", "a", "b", "c"]`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Turning a list to the right by `k` steps brings its last `k` items to the front. As many steps as the list has items are one full turn, and then everybody stands where they were. So only the steps that are left over count, and the remainder `%` tells you how many. Slices do the rest.

```python
print(7 % 5)
```

This prints `2`: seven steps with five people are one full turn, and two steps more.
:::

:::step{type=predict title="Guess first"}
:::question
Rotating `["a", "b", "c"]` right by 4 gives...
:::
- [ ] `["b", "c", "a"]`
- [ ] An error
- [x] `["c", "a", "b"]`
:::explain
`4 % 3` is 1: one step to the right, so `c` comes to the front.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d08-rotate && python3 -c 'from rota import rotate; print(rotate(["a", "b", "c", "d", "e"], 1))'
```
:::

:::step{type=task task=rotate title="Whose turn on call?" file="d08-rotate/rota.py" line="1"}
Write `rotate(items, k)` in `d08-rotate/rota.py`. It gives back a new list, turned to the right by `k` steps: with every step, the last item comes to the front. `k` can be 0, or much larger than the list. An empty list gives `[]`.

Do not change the list that was passed in. The answer is always a new list, also when nothing moves.
:::

:::step{type=recap}
- `k % len(items)` takes out the full turns.
- Two slices make a rotation.
- Give back a new list, and do not surprise whoever called you.
:::
