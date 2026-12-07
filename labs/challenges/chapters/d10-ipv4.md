:::step{type=story title="Daily challenge: A real IP address?"}
:::character{name="Nikhil" role="Network admin"}
The firewall form lets people type `192.168.1.300` and `10.0.0`. Nikhil wants them caught before they reach the rules.
:::

:::mission
Solve it in `d10-ipv4/ip.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
An IPv4 address is **four numbers from 0 to 255** separated by dots. Each part must be digits only, and a part with a leading zero, like `01`, is refused (it can be read as octal by some tools).
:::

:::step{type=predict title="Guess first"}
:::question
Is `10.0.0.01` valid here?
:::
- [ ] Yes, 01 is 1
- [x] No: a leading zero
- [ ] Only on Linux
:::explain
`01` has a leading zero, which these rules refuse to avoid octal confusion.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d10-ipv4 && python3 -c 'from ip import valid_ipv4; print(valid_ipv4("192.168.1.10"))'
```
:::

:::step{type=task task=valid_ipv4 title="A real IP address?" file="d10-ipv4/ip.py" line="1"}
Write `valid_ipv4(text)` in `d10-ipv4/ip.py`: `True` for four dot-separated parts, each digits only, 0 to 255, without leading zeros (a single `0` is fine).
:::

:::step{type=recap}
- Validate structure, then each part.
- isdigit refuses minus signs and letters.
- Leading zeros are refused to avoid octal.
:::
