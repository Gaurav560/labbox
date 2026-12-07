:::step{type=story title="Daily challenge: Numbers on a clock tower"}
:::character{name="Kabir" role="Heritage restorer"}
The clock tower in Kolkata's old market is being restored, and its plaques give years in Roman numerals. Kabir needs the right numerals for every year on the list.
:::

:::mission
Solve it in `d03-roman/roman.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Roman numerals add symbols from largest to smallest (`M`=1000, `D`=500, `C`=100, `L`=50, `X`=10, `V`=5, `I`=1), with six subtractive pairs: `CM` 900, `CD` 400, `XC` 90, `XL` 40, `IX` 9, `IV` 4. A greedy loop over the values from largest to smallest, including the pairs, writes any number.
:::

:::step{type=predict title="Guess first"}
:::question
How is 1994 written?
:::
- [x] `MCMXCIV`
- [ ] `MDCCCCLXXXXIIII`
- [ ] `MCMLXLIV`
:::explain
1000 `M`, 900 `CM`, 90 `XC`, 4 `IV`: `MCMXCIV`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d03-roman && python3 -c 'from roman import to_roman; print(to_roman(1994))'
```
:::

:::step{type=task task=to_roman title="Numbers on a clock tower" file="d03-roman/roman.py" line="1"}
Write `to_roman(n)` in `d03-roman/roman.py` for 1 to 3999: `to_roman(1994)` returns `"MCMXCIV"`. Outside that range, raise `ValueError`.
:::

:::step{type=recap}
- Greedy works for Roman numerals when the subtractive pairs are in the list.
- Values go from largest to smallest.
- Reject input you cannot represent instead of returning nonsense.
:::
