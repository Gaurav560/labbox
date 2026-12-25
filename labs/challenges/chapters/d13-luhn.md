:::step{type=story title="Daily challenge: A typo in the IMEI?"}
:::character{name="Rohit" role="Phone repair counter"}
Customers read their phone's IMEI aloud and the counter types it in. One wrong digit sends a repair to the wrong phone. The last digit of an IMEI is a check digit, so most typos can be caught before saving.
:::

:::mission
Write `luhn_ok(number)` in `d13-luhn/luhn.py`, then press **Check**: `luhn_ok("490154203237518")` gives `True`. With a wrong last digit it gives `False`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
The **Luhn check** (1954) guards card numbers and IMEIs. Go from the right to the left and double every second digit. When a doubled digit is over 9, take away 9. Add up everything. The number is valid when the sum is a multiple of 10.

A small one by hand: `59`. The 9 stays. The 5 is doubled to 10, and 10 - 9 is 1. The sum is 1 + 9 = 10, so `59` is valid.

It finds any single wrong digit, and most swaps of two neighbours.

```python
for i, d in enumerate(reversed("123")):
    print(i, d)
```

This prints `0 3`, `1 2` and `2 1`, each on its own line: counted from the right, the last digit has the number 0.
:::

:::step{type=predict title="Guess first"}
:::question
Which typo does the Luhn check always find?
:::
- [ ] Any two wrong digits
- [ ] A digit that is missing at the end
- [x] One wrong digit
:::explain
One wrong digit always changes the sum by 1 to 9, up or down. So the sum is no multiple of 10 any more.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d13-luhn && python3 -c 'from luhn import luhn_ok; print(luhn_ok("490154203237518"))'
```
:::

:::step{type=task task=luhn_ok title="A typo in the IMEI?" file="d13-luhn/luhn.py" line="1"}
Write `luhn_ok(number)` in `d13-luhn/luhn.py`. `number` is a text, and spaces in it are ignored. From the right, double every second digit, beginning with the one before the last. When the result is over 9, take away 9. Add up all digits, the doubled ones and the others.

The answer is `True` when the sum is a multiple of 10, and `False` otherwise. It is also `False` when there are fewer than two digits, or when anything else is in there, such as a letter or a dash.
:::

:::step{type=recap}
- A check digit finds typos before they reach the database.
- Luhn doubles every second digit, counted from the right.
- It finds every single wrong digit, but not every mistake.
:::
