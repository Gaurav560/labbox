:::step{type=story title="Daily challenge: Two items, exact budget"}
:::character{name="Deepa" role="School supplies shop"}
Parents come in with an exact amount for two items. Deepa wants the till to find the first pair of items on the shelf list that adds up to that amount, without trying every pair by hand.
:::

:::mission
Solve it in `d20-two-prices/budget.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Trying every pair is slow on long lists (n times n). Instead walk once and keep a **dict** of prices already seen with their positions: for each price, the partner you need is `budget - price`; if it was seen, you have the pair.

```python
seen = {120: 0}
print(200 - 80 in seen)
```
:::

:::step{type=predict title="Guess first"}
:::question
Prices `[50, 120, 80, 30]`, budget 200: which positions?
:::
- [x] `(1, 2)`
- [ ] `(0, 3)`
- [ ] `(2, 1)`
:::explain
120 at position 1 and 80 at position 2 add up to 200; the earlier position comes first.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d20-two-prices && python3 -c 'from budget import two_items; print(two_items([50, 120, 80, 30], 200))'
```
:::

:::step{type=task task=two_items title="Two items, exact budget" file="d20-two-prices/budget.py" line="1"}
Write `two_items(prices, budget)` in `d20-two-prices/budget.py`: the positions `(i, j)` with `i < j` of the first pair (the one whose second item comes earliest in the list) that adds up to `budget`, or `None` if no pair does. An item cannot be used twice.
:::

:::step{type=recap}
- A dict turns 'have I seen this?' into one fast lookup.
- One pass beats checking every pair.
- Order of the checks matters: look up, then store.
:::
