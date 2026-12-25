:::step{type=story title="Daily challenge: Boxes inside boxes"}
:::character{name="Vikram" role="Warehouse software"}
A shipment record lists items, but some entries are cartons holding items, and some cartons hold smaller cartons. Vikram needs one flat list of item codes to print the packing slip.
:::

:::mission
Write `flatten(items)` in `d17-flatten/flatten.py`, then press **Check**: `flatten([["K7", "K8"], "K9"])` gives `["K7", "K8", "K9"]`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A list that holds lists is **nested**, and nobody says how deep it goes. That is a job for **recursion**: a function that calls itself. A box inside a box is the same job once more, only smaller. So let your function open it, and use the flat list that comes back.

```python
print(isinstance([1], list), isinstance("A1", list))
```

This prints `True False`: a list is a box, and a text is not.
:::

:::step{type=predict title="Guess first"}
:::question
What is `flatten(["A", ["B", ["C"]], []])`?
:::
- [ ] `["A", ["B", ["C"]]]`
- [ ] `["A", "B", ["C"]]`
- [x] `["A", "B", "C"]`
:::explain
Every box is opened, and the empty one adds nothing.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d17-flatten && python3 -c 'from flatten import flatten; print(flatten(["A", ["B", ["C"]], []]))'
```
:::

:::step{type=task task=flatten title="Boxes inside boxes" file="d17-flatten/flatten.py" line="1"}
Write `flatten(items)` in `d17-flatten/flatten.py`. It gives back one new list with every entry that is not a list itself, in the order in which they stand there, however deep the boxes lie inside each other.

A text is an item and stays in one piece. The same item can come twice, `0` is an item too, and an empty box adds nothing. Leave `items` as it is: Vikram still needs the shipment record.
:::

:::step{type=recap}
- Recursion fits data that contains smaller copies of itself.
- `isinstance` decides which entries to open.
- An empty list is good input, and a good answer.
:::
