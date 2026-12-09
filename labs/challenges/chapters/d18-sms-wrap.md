:::step{type=story title="Daily challenge: Fit it on the display"}
:::character{name="Pooja" role="Railway display systems"}
The platform display shows announcements on lines of a fixed width. Words must not be split across lines, and a word longer than a line gets a line of its own.
:::

:::mission
Solve it in `d18-sms-wrap/wrap.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**Greedy word wrap**: keep adding words to the current line while they fit (with one space between), and start a new line when the next word would overflow. It is what most text editors do.

```python
line = "Train 12627"
print(len(line) + 1 + len("late") <= 16)
```
:::

:::step{type=predict title="Guess first"}
:::question
Width 10: how does `"Platform 4 changed"` wrap?
:::
- [x] `["Platform 4", "changed"]`
- [ ] `["Platform", "4 changed"]`
- [ ] `["Platform 4 c", "hanged"]`
:::explain
`Platform 4` is exactly 10 characters, so `4` still fits; `changed` starts the next line.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d18-sms-wrap && python3 -c 'from wrap import wrap; print(wrap("Platform 4 changed", 10))'
```
:::

:::step{type=task task=wrap title="Fit it on the display" file="d18-sms-wrap/wrap.py" line="1"}
Write `wrap(text, width)` in `d18-sms-wrap/wrap.py`: a list of lines, each at most `width` characters, words in order and never split, one space between words. A word longer than `width` sits alone on its line. Empty text gives `[]`.
:::

:::step{type=recap}
- Greedy wrap fills each line before starting the next.
- Count the space between words.
- Long words get their own line rather than being cut.
:::
