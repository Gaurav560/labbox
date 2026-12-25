:::step{type=story title="Daily challenge: A real PIN code?"}
:::character{name="Anjali" role="Logistics developer"}
Parcels keep bouncing because the address form accepts PIN codes like `012345` and `56 0001`. Anjali adds a check.
:::

:::mission
Write `valid_pin(text)` in `d07-pin-code/pin.py`, then press **Check**: `valid_pin("560001")` gives `True`, and `valid_pin("012345")` gives `False`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
An Indian PIN code has **six digits**. The first one names the postal zone, and it is never 0. Two methods help you: `strip()` cuts the spaces off both ends, and `isdigit()` says whether every character is a digit.

```python
print("56 0001".isdigit(), "560001".isdigit())
```

This prints `False True`: a space is no digit.
:::

:::step{type=predict title="Guess first"}
:::question
Is `" 560001 "` a good PIN code?
:::
- [ ] No, it has spaces
- [x] Yes, once it is trimmed
- [ ] Only in Karnataka
:::explain
Trimmed, it is `560001`: six digits, and the first one is 5.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d07-pin-code && python3 -c 'from pin import valid_pin; print(valid_pin("560001"))'
```
:::

:::step{type=task task=valid_pin title="A real PIN code?" file="d07-pin-code/pin.py" line="1"}
Write `valid_pin(text)` in `d07-pin-code/pin.py`. First trim the spaces at both ends. What is left is good when it is exactly six digits, and the first of them is 1 to 9: then the answer is `True`.

In every other case the answer is `False`, for an empty text too. A space in the middle is not trimmed.
:::

:::step{type=recap}
- Trim before you check.
- `isdigit` looks at every character.
- A real format has more rules than its length.
:::
