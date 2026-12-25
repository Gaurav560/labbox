:::step{type=story title="Daily challenge: Fit it on the display"}
:::character{name="Pooja" role="Railway display systems"}
The platform display shows announcements on lines of a fixed width. Words must not be split across lines, and a word longer than a line gets a line of its own.
:::

:::mission
Write `wrap(text, width)` in `d18-sms-wrap/wrap.py`, then press **Check**: `wrap("Train 12627 is late", 12)` gives `["Train 12627", "is late"]`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**Greedy word wrap** puts words on a line as long as they fit, with one space between them. When the next word would stick out, a new line begins. Most programs that show text do it this way.

```python
words = "Train  12627   late".split()
print(words, " ".join(words))
```

This prints `['Train', '12627', 'late'] Train 12627 late`: `split()` takes whole gaps, however wide they are, and `join` puts one space back.
:::

:::step{type=predict title="Guess first"}
:::question
Width 10: how does `"Platform 4 changed"` wrap?
:::
- [x] `["Platform 4", "changed"]`
- [ ] `["Platform", "4 changed"]`
- [ ] `["Platform 4 c", "hanged"]`
:::explain
`Platform 4` has exactly 10 characters, so the `4` still fits. `changed` starts the next line.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d18-sms-wrap && python3 -c 'from wrap import wrap; print(wrap("Platform 4 changed", 10))'
```
:::

:::step{type=task task=wrap title="Fit it on the display" file="d18-sms-wrap/wrap.py" line="1"}
Write `wrap(text, width)` in `d18-sms-wrap/wrap.py`. It gives back a list of lines. Every line takes as many words as fit into `width` characters, and then the next line begins. The words stay in their order, with one space between two of them, however many there were in the text.

A word is never split, not even at a hyphen. When it is longer than `width`, it stands alone on its line. An empty text gives `[]`.
:::

:::step{type=recap}
- Greedy wrap fills each line before it starts the next one.
- The space between two words takes a place too.
- A long word gets a line of its own, and is never cut.
:::
