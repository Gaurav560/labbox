:::step{type=story title="Daily challenge: A real PIN code?"}
:::character{name="Anjali" role="Logistics developer"}
Parcels keep bouncing because the address form accepts PIN codes like `012345` and `56 0001`. Anjali adds a check.
:::

:::mission
Solve it in `d07-pin-code/pin.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
An Indian PIN code has **six digits**, and the first is never 0 (it is the region, 1 to 8 today). `str.isdigit()` checks digits; a length check and a look at the first character finish the job. Spaces at the ends are trimmed first.
:::

:::step{type=predict title="Guess first"}
:::question
Is `" 560001 "` valid once trimmed?
:::
- [ ] No, it has spaces
- [x] Yes: six digits, first not 0
- [ ] Only in Karnataka
:::explain
Trimmed, it is `560001`: six digits starting with 5.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d07-pin-code && python3 -c 'from pin import valid_pin; print(valid_pin("560001"))'
```
:::

:::step{type=task task=valid_pin title="A real PIN code?" file="d07-pin-code/pin.py" line="1"}
Write `valid_pin(text)` in `d07-pin-code/pin.py`: `True` for six digits with a first digit from 1 to 9, after trimming spaces at both ends; `False` otherwise.
:::

:::step{type=recap}
- Trim before you validate.
- isdigit checks every character.
- Real formats have rules beyond length.
:::
