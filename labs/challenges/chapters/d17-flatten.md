:::step{type=story title="Daily challenge: Boxes inside boxes"}
:::character{name="Vikram" role="Warehouse software"}
A shipment record lists items, but some entries are cartons holding items, and some cartons hold smaller cartons. Vikram needs one flat list of item codes to print the packing slip.
:::

:::mission
Solve it in `d17-flatten/flatten.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A list that holds lists is **nested**. **Recursion** handles any depth: for each entry, if it is a list, flatten it and add its items; otherwise add the entry itself.

```python
print(isinstance([1], list), isinstance("A1", list))
```
:::

:::step{type=predict title="Guess first"}
:::question
What is `flatten(["A", ["B", ["C"]], []])`?
:::
- [x] `["A", "B", "C"]`
- [ ] `["A", ["B", ["C"]]]`
- [ ] `["A", "B", ["C"]]`
:::explain
Every level is opened, and the empty carton adds nothing.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d17-flatten && python3 -c 'from flatten import flatten; print(flatten(["A", ["B", ["C"]], []]))'
```
:::

:::step{type=task task=flatten title="Boxes inside boxes" file="d17-flatten/flatten.py" line="1"}
Write `flatten(items)` in `d17-flatten/flatten.py`: one flat list with every non-list entry, in order, however deep the nesting. Strings are items, not lists to open.
:::

:::step{type=recap}
- Recursion fits data that contains smaller copies of itself.
- isinstance decides which entries to open.
- An empty list is a valid input and a valid output.
:::
