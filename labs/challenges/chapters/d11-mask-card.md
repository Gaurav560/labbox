:::step{type=story title="Daily challenge: Hide the card number"}
:::character{name="Nikhil" role="Payments support"}
Support tickets quote card numbers, and the ticket screen must never show one in full. Nikhil wants only the last four digits visible, the way a printed receipt shows them.
:::

:::mission
Solve it in `d11-mask-card/mask.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**Masking** keeps a small, safe part of a secret and replaces the rest. Clean the input first (people type spaces and dashes), then build the masked text from two slices.

```python
digits = "1234"
print("*" * 2 + digits[-2:])
```
:::

:::step{type=predict title="Guess first"}
:::question
What should `mask_card("4111-1111-1111-1234")` give?
:::
- [x] `************1234`
- [ ] `****-****-****-1234`
- [ ] `4111********1234`
:::explain
Dashes and spaces are dropped first; then every digit but the last four becomes `*`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d11-mask-card && python3 -c 'from mask import mask_card; print(mask_card("4111-1111-1111-1234"))'
```
:::

:::step{type=task task=mask_card title="Hide the card number" file="d11-mask-card/mask.py" line="1"}
Write `mask_card(number)` in `d11-mask-card/mask.py`: drop spaces and dashes, then replace every digit except the last four with `*`. A number with four digits or fewer comes back unchanged (after cleaning).
:::

:::step{type=recap}
- Clean input before you measure it.
- Slices give the visible tail; repetition builds the stars.
- Masking is for screens and logs; the real number still needs protecting where it is stored.
:::
