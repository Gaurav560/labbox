:::step{type=story title="Daily challenge: Squeeze a telemetry line"}
:::character{name="Ishaan" role="Ground station engineer"}
A weather balloon over Ladakh sends long runs of the same reading: `AAAABBBCCD`. The radio link is slow, so the station sends each run as the letter and how many times it repeats.
:::

:::mission
Write `squeeze(text)` in `d01-run-length/squeeze.py`, then press **Check**: `squeeze("AAAABBBCCD")` gives `"A4B3C2D1"`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**Run-length encoding** writes each run of one repeated character once, followed by its length: `AAAB` becomes `A3B1`. Data with long runs gets shorter, data without them gets longer.

Walk along the text and count while the character stays the same. When another one comes, the run is over, and you write it down.

```python
text = "AAB"
print(text[0] == text[1], text[1] == text[2])
```

This prints `True False`: the run of `A` goes on, and then it ends.
:::

:::step{type=predict title="Guess first"}
:::question
What should `squeeze("ZZZZ")` give?
:::
- [ ] `4Z`
- [x] `Z4`
- [ ] `ZZZZ`
:::explain
First the letter, then how many times it repeats: `Z4`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d01-run-length && python3 -c 'from squeeze import squeeze; print(squeeze("AAAABBBCCD"))'
```
:::

:::step{type=task task=squeeze title="Squeeze a telemetry line" file="d01-run-length/squeeze.py" line="1"}
Write `squeeze(text)` in `d01-run-length/squeeze.py`. Every run of one repeated character becomes that character and its count. A character that stands alone gets a `1`. Give all of it back as one text.

Every character counts, a space or a digit too, and `a` is another character than `A`. An empty text gives `""`.
:::

:::step{type=recap}
- Run-length encoding writes each run once, with its length.
- It helps data with long runs and hurts data without them.
- The last run needs a step of its own: no other character comes after it.
:::
