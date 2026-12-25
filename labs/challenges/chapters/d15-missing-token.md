:::step{type=story title="Daily challenge: The missing token"}
:::character{name="Joseph" role="Bank branch manager"}
The token machine printed tokens 1 to n this morning, and the counter scanned each one as it was served. One token never reached the counter. Joseph wants to know which, without sorting a long list by hand.
:::

:::mission
Write `missing_token(seen)` in `d15-missing-token/tokens.py`, then press **Check**: `missing_token([3, 1])` gives `2`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
The numbers from 1 to n add up to `n * (n + 1) // 2` (Gauss found that as a schoolboy, or so the story goes). When exactly one of them is missing, the sum is too small by just that number. So one walk along the list is enough, and nobody has to sort it.

```python
n = 5
print(n * (n + 1) // 2)
```

This prints `15`, the sum of 1, 2, 3, 4 and 5.
:::

:::step{type=predict title="Guess first"}
:::question
Tokens 1 to 5 were printed, and the counter saw `[5, 1, 4, 2]`. Which one is missing?
:::
- [x] 3
- [ ] 6
- [ ] None
:::explain
1 to 5 add up to 15, and what the counter saw adds up to 12. 15 - 12 is 3.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d15-missing-token && python3 -c 'from tokens import missing_token; print(missing_token([5, 1, 4, 2]))'
```
:::

:::step{type=task task=missing_token title="The missing token" file="d15-missing-token/tokens.py" line="1"}
Write `missing_token(seen)` in `d15-missing-token/tokens.py`. The machine printed the tokens 1, 2, 3 and so on up to n. `seen` holds all of them but one, in any order, and nobody tells you n. Give back the number that is missing.

It can be any of them, the first one or the last one too.
:::

:::step{type=recap}
- A formula can take the place of a sort.
- What should be there, minus what is there, is what is missing.
- Think of the small cases: nothing was seen, or only one token was printed.
:::
