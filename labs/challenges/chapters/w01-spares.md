:::step{type=story title="Weekly challenge: The spare parts store"}
:::character{name="Gopal" role="Workshop manager"}
Gopal's bus depot keeps spare parts on shelves: brake pads, wipers, fuses. Mechanics take parts all day, and Gopal wants a small program that knows what is left and what to reorder before it runs out.
:::

:::mission
Solve it in `w01-spares/store.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A **class** keeps data and the operations on it together. Here a dictionary maps part names to quantities, and methods change it with rules: you cannot take more than there is, and quantities are never negative.
:::

:::step{type=predict title="Guess first"}
:::question
What should `take("fuse", 5)` do when 3 are left?
:::
- [ ] Leave -2
- [x] Raise an error and change nothing
- [ ] Take 3 quietly
:::explain
A store with -2 fuses is wrong data; refusing the whole request keeps the records true.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/w01-spares && python3 -c 'from store import *; s = Store(); s.add('"'"'fuse'"'"', 10); s.take('"'"'fuse'"'"', 4); print(s.count('"'"'fuse'"'"'))'
```
:::

:::step{type=task task=spare_parts title="The spare parts store" file="w01-spares/store.py" line="1"}
In `w01-spares/store.py`, finish `Store`: `add(part, qty)` adds (qty above 0, else `ValueError`); `take(part, qty)` removes, raising `ValueError` and changing nothing when there is not enough; `count(part)` returns the quantity (0 for unknown parts); `reorder(minimum)` returns the sorted names of parts below `minimum`.
:::

:::step{type=recap}
- A class keeps data and its rules together.
- Check before you change, so failures leave no half-done work.
- dict.get with a default handles unknown keys.
:::
