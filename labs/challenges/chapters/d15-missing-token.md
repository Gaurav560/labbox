:::step{type=story title="Daily challenge: The missing token"}
:::character{name="Joseph" role="Bank branch manager"}
The token machine printed tokens 1 to n this morning, and the counter scanned each one as it was served. One token never reached the counter. Joseph wants to know which, without sorting a long list by hand.
:::

:::mission
Solve it in `d15-missing-token/tokens.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
The numbers 1 to n add up to `n * (n + 1) // 2` (Gauss, as a schoolboy, or so the story goes). With exactly one missing, the expected total minus the actual total is the missing number. One pass, no sorting.

```python
n = 5
print(n * (n + 1) // 2)
```
:::

:::step{type=predict title="Guess first"}
:::question
Tokens 1 to 5 were printed and the counter saw `[5, 1, 4, 2]`. Which is missing?
:::
- [x] 3
- [ ] 6
- [ ] None
:::explain
1 to 5 add up to 15; the counter's add up to 12; 15 - 12 = 3.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d15-missing-token && python3 -c 'from tokens import missing_token; print(missing_token([5, 1, 4, 2]))'
```
:::

:::step{type=task task=missing_token title="The missing token" file="d15-missing-token/tokens.py" line="1"}
Write `missing_token(seen)` in `d15-missing-token/tokens.py`: `seen` holds every token from 1 to n except one, in any order (so n is `len(seen) + 1`). Return the missing one.
:::

:::step{type=recap}
- A formula can replace a sort.
- Expected minus actual finds one missing value.
- Check the edge cases: nothing seen, or only one token printed.
:::
