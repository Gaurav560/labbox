:::step{type=story title="Daily challenge: A real IP address?"}
:::character{name="Nikhil" role="Network admin"}
The firewall form lets people type `192.168.1.300` and `10.0.0`. Nikhil wants them caught before they reach the rules.
:::

:::mission
Write `valid_ipv4(text)` in `d10-ipv4/ip.py`, then press **Check**: `valid_ipv4("192.168.1.10")` gives `True`, and `valid_ipv4("192.168.1.300")` gives `False`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
An IPv4 address is **four numbers from 0 to 255** with dots between them. A part with a leading zero, like `010`, is refused here: some programs read it as an octal number, and then it is 8 and not 10.

```python
print("10.0..1".split("."))
```

This prints `['10', '0', '', '1']`: where two dots meet, there is an empty part.
:::

:::step{type=predict title="Guess first"}
:::question
Is `10.0.0.01` valid here?
:::
- [ ] Yes, 01 is 1
- [ ] Only on Linux
- [x] No: a leading zero
:::explain
`01` has a leading zero. These rules refuse it, so that nobody has to guess whether it is octal.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d10-ipv4 && python3 -c 'from ip import valid_ipv4; print(valid_ipv4("192.168.1.10"))'
```
:::

:::step{type=task task=valid_ipv4 title="A real IP address?" file="d10-ipv4/ip.py" line="1"}
Write `valid_ipv4(text)` in `d10-ipv4/ip.py`. It gives back `True` for exactly four parts with dots between them. Each part has digits only, is a number from 0 to 255, and has no leading zero: `0` alone is fine, `01` is not.

In every other case it gives back `False`. Nothing is trimmed here: a space anywhere makes it `False`.
:::

:::step{type=recap}
- Look at the structure first, then at each part.
- `isdigit` refuses a minus sign, a letter, a space and an empty part.
- Leading zeros are refused, because programs do not agree on them.
:::
