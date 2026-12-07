:::step{type=story title="Daily challenge: Squeeze a telemetry line"}
:::character{name="Ishaan" role="Ground station engineer"}
A weather balloon over Ladakh sends long runs of the same reading: `AAAABBBCCD`. The radio link is slow, so the station sends each run as the letter and how many times it repeats.
:::

:::mission
Solve it in `d01-run-length/squeeze.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**Run-length encoding** writes each run of one repeated character once, followed by its length: `AAAB` becomes `A3B1`. It shrinks data with long runs and grows data without them. Walk the string, count while the character stays the same, and write the pair when it changes.

```python
for ch in "AAB":
    print(ch)
```
:::

:::step{type=predict title="Guess first"}
:::question
What should `squeeze("ZZZZ")` give?
:::
- [x] `Z4`
- [ ] `4Z`
- [ ] `ZZZZ`
:::explain
The letter first, then how many times it repeats: `Z4`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d01-run-length && python3 -c 'from squeeze import squeeze; print(squeeze("AAAABBBCCD"))'
```
:::

:::step{type=task task=squeeze title="Squeeze a telemetry line" file="d01-run-length/squeeze.py" line="1"}
Write `squeeze(text)` in `d01-run-length/squeeze.py`: each run of a repeated character becomes the character and its count. `squeeze("AAAABBBCCD")` returns `"A4B3C2D1"`; an empty string returns `""`.
:::

:::step{type=recap}
- Run-length encoding writes each run once with its length.
- It helps data with long runs and hurts data without them.
- The last run needs writing after the loop ends.
:::
