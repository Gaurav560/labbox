:::step{type=story title="Weekly challenge: The spare parts store"}
:::character{name="Gopal" role="Workshop manager"}
Gopal's bus depot keeps spare parts on shelves: brake pads, wipers, fuses. Mechanics take parts all day, and Gopal wants a small program that knows what is left and what to order, before a bus has to wait for a fuse.
:::

:::mission
Finish the class `Store` in `w01-spares/store.py`, then press **Check**. It has four methods: `add`, `take`, `count` and `reorder`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A **class** keeps data together with the methods that work on it. Code outside does not touch the data. It calls a method, and the method decides whether that may happen. So a class is the right place for rules.

A method with a rule has two jobs, and their order matters:

1. **Look.** May this happen? If not, `raise ValueError("...")` ends the method right there.
2. **Change.** Only now touch the data.

In this order, a refused call leaves everything as it was. The other way round it leaves half a change behind, and from then on the numbers are wrong.
:::

:::step{type=predict title="Guess first"}
:::question
What should `take("fuse", 5)` do when 3 are left?
:::
- [ ] Leave -2
- [x] Raise an error and change nothing
- [ ] Take 3 quietly
:::explain
A store with -2 fuses is wrong data. And a mechanic who asks for 5 and quietly gets 3 finds out at the bus. Refusing the whole request keeps the numbers true.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/w01-spares && python3 -c "from store import Store; s = Store(); s.add('fuse', 10); s.take('fuse', 4); print(s.count('fuse'), s.reorder(8))"
```

For now this prints `0 []`, because the methods are still empty. When your class is right, it prints `6 ['fuse']`.
:::

:::step{type=task task=spare_parts title="The spare parts store" file="w01-spares/store.py" line="1"}
Finish the class `Store` in `w01-spares/store.py`. A part is a text such as `"fuse"`, and `qty` and `minimum` are whole numbers.

- `add(part, qty)` puts `qty` of this part into the store, on top of what is there.
- `take(part, qty)` takes `qty` out. When there are fewer than that, it raises a `ValueError`. Taking the last ones is fine.
- `add` and `take` also raise a `ValueError` when `qty` is not above 0.
- `count(part)` gives the quantity that is there, and 0 for a part that the store has never had.
- `reorder(minimum)` gives a list with the names of all parts that have fewer than `minimum` left, from A to Z. A part that has run out has 0 left, so it is on the list too.

A call that ends with a `ValueError` changes nothing in the store, and neither do `count` and `reorder`. Every `Store()` is a store of its own.

This is one store `s`, call by call:

| Call | What comes out |
|---|---|
| `s.add("pad", 2)` | nothing: 2 pads are in now |
| `s.add("fuse", 3)` | nothing: 3 fuses are in now |
| `s.take("pad", 5)` | a `ValueError`: there are only 2 |
| `s.count("pad")` | `2`, as before |
| `s.take("pad", 2)` | nothing: the last two are out |
| `s.reorder(3)` | `["pad"]`: 0 is fewer than 3, and 3 is not |
| `s.count("bolt")` | `0` |

Then press **Check**.
:::

:::step{type=recap}
- A class keeps data and its rules together.
- Look before you change, so that a refused call leaves nothing half done.
- `dict.get` with a second value answers for keys that are not there, and does not add them.
:::
