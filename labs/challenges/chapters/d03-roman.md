:::step{type=story title="Daily challenge: Numbers on a clock tower"}
:::character{name="Kabir" role="Heritage restorer"}
The clock tower in Kolkata's old market is being restored, and its plaques give years in Roman numerals. Kabir needs the right numerals for every year on the list.
:::

:::mission
Write `to_roman(n)` in `d03-roman/roman.py`, then press **Check**: `to_roman(1994)` gives `"MCMXCIV"`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Roman numerals are written from the largest symbol to the smallest: `M` is 1000, `D` 500, `C` 100, `L` 50, `X` 10, `V` 5 and `I` 1. The same letter never comes four times in a row. Six pairs take care of that: `CM` 900, `CD` 400, `XC` 90, `XL` 40, `IX` 9 and `IV` 4. (Many clock faces show `IIII` for 4 all the same. The plaques keep to the rule.)

A **greedy** walk writes any number: go through all thirteen values from the largest to the smallest, and take each one as long as it still fits.

```python
n = 1994
print(n >= 1000, n - 1000)
```

This prints `True 994`: `M` fits, and 994 is left to write.
:::

:::step{type=predict title="Guess first"}
:::question
How is 49 written?
:::
- [x] `XLIX`
- [ ] `IL`
- [ ] `XXXXIX`
:::explain
40 is `XL` and 9 is `IX`. `IL` is not one of the six pairs, and four `X` in a row are never written.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d03-roman && python3 -c 'from roman import to_roman; print(to_roman(1994))'
```
:::

:::step{type=task task=to_roman title="Numbers on a clock tower" file="d03-roman/roman.py" line="1"}
Write `to_roman(n)` in `d03-roman/roman.py`. It gives back the Roman numeral of any whole number from 1 to 3999, in capital letters.

For every number outside of that range, 0 and negative ones too, it raises a `ValueError`.
:::

:::step{type=recap}
- Greedy works for Roman numerals when the six pairs are in the list.
- The values go from the largest to the smallest.
- Refuse what you cannot write, instead of giving back nonsense.
:::
