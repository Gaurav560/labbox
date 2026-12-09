:::step{type=story title="Daily challenge: A typo in the IMEI?"}
:::character{name="Rohit" role="Phone repair counter"}
Customers read their phone's IMEI aloud and the counter types it in. One wrong digit sends a repair to the wrong phone. The last digit of an IMEI is a check digit, so most typos can be caught before saving.
:::

:::mission
Solve it in `d13-luhn/luhn.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
The **Luhn check** (1954, used by card numbers and IMEIs): from the right, double every second digit; if a doubled digit is over 9, subtract 9; add everything. The number is valid when the total is a multiple of 10. It catches any single wrong digit and most swaps of two neighbours.

```python
for i, d in enumerate(reversed("123")):
    print(i, d)
```
:::

:::step{type=predict title="Guess first"}
:::question
Which typo can the Luhn check always catch?
:::
- [x] One wrong digit
- [ ] Any two wrong digits
- [ ] A missing number at the end
:::explain
Changing one digit always changes the total by an amount that is not a multiple of 10.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d13-luhn && python3 -c 'from luhn import luhn_ok; print(luhn_ok("490154203237518"))'
```
:::

:::step{type=task task=luhn_ok title="A typo in the IMEI?" file="d13-luhn/luhn.py" line="1"}
Write `luhn_ok(number)` in `d13-luhn/luhn.py`: `True` when the digits pass the Luhn check. Spaces are ignored; anything else that is not a digit, or fewer than two digits, gives `False`.
:::

:::step{type=recap}
- A check digit catches typos before they reach the database.
- Luhn doubles every second digit from the right.
- It catches every single-digit error, not every error.
:::
