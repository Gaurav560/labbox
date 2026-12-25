:::step{type=story title="Daily challenge: Hide the card number"}
:::character{name="Nikhil" role="Payments support"}
Support tickets quote card numbers, and the ticket screen must never show one in full. Nikhil wants only the last four digits visible, the way a printed receipt shows them.
:::

:::mission
Write `mask_card(number)` in `d11-mask-card/mask.py`, then press **Check**: `mask_card("5500 0000 0000 0004")` gives `"************0004"`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**Masking** keeps a small, safe part of a secret and hides the rest. Clean the input first, because people type spaces and dashes. After that the answer has two parts: the stars, and the end of the number.

```python
print("1234"[-2:], "ab" * 3)
```

This prints `34 ababab`: a slice with a minus counts from the end, and `*` repeats a text.
:::

:::step{type=predict title="Guess first"}
:::question
What should `mask_card("4111-1111-1111-1234")` give?
:::
- [ ] `****-****-****-1234`
- [x] `************1234`
- [ ] `4111********1234`
:::explain
Dashes and spaces are taken out first. Then every digit but the last four becomes a `*`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d11-mask-card && python3 -c 'from mask import mask_card; print(mask_card("4111-1111-1111-1234"))'
```
:::

:::step{type=task task=mask_card title="Hide the card number" file="d11-mask-card/mask.py" line="1"}
Write `mask_card(number)` in `d11-mask-card/mask.py`. First take out all spaces and dashes. Then every digit but the last four becomes a `*`: one star for each hidden digit.

With four digits or fewer there is nothing to hide. Such a number comes back as it is, without its spaces and dashes.
:::

:::step{type=recap}
- Clean the input before you measure it.
- A slice gives the end that may be seen, and repetition makes the stars.
- Masking is for screens and logs. The real number still needs protection where it is stored.
:::
