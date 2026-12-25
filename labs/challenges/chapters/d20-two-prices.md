:::step{type=story title="Daily challenge: Two items, exact budget"}
:::character{name="Deepa" role="School supplies shop"}
Parents come in with an exact amount for two items. Deepa wants the till to find the first pair of items on the shelf list that adds up to that amount, without trying every pair by hand.
:::

:::mission
Write `two_items(prices, budget)` in `d20-two-prices/budget.py`, then press **Check**: `two_items([30, 70, 45], 100)` gives `(0, 1)`, the positions of 30 and 70. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Trying every pair is slow: with 50,000 prices there are more than a billion pairs. Walk along the list once instead, and remember what you have seen. For every price there is only one partner that makes the budget exactly. Did you see it already?

A **dictionary** answers that at once, however many prices it holds, and it can keep a position with each price.

```python
seen = {120: 0}
print(120 in seen, 80 in seen)
```

This prints `True False`.
:::

:::step{type=predict title="Guess first"}
:::question
Prices `[50, 120, 80, 30]`, budget 200: which positions?
:::
- [ ] `(0, 3)`
- [x] `(1, 2)`
- [ ] `(2, 1)`
:::explain
120 at position 1 and 80 at position 2 add up to 200, and the earlier position comes first.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d20-two-prices && python3 -c 'from budget import two_items; print(two_items([50, 120, 80, 30], 200))'
```
:::

:::step{type=task task=two_items title="Two items, exact budget" file="d20-two-prices/budget.py" line="1"}
Write `two_items(prices, budget)` in `d20-two-prices/budget.py`. Find two items that cost exactly `budget` together, and give back their positions as a tuple `(i, j)`, the earlier one first. Positions start at 0. When there is no such pair, give back `None`.

When several pairs fit, take the one whose second item comes earliest in the list. An item cannot be used twice, but two items may cost the same. The list can hold 50,000 prices, and the answer should be there in a second or two.
:::

:::step{type=recap}
- A dictionary turns 'have I seen this?' into one quick look.
- One walk beats trying every pair.
- The order matters: look first, then remember.
:::
