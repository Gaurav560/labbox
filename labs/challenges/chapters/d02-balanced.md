:::step{type=story title="Daily challenge: Are the brackets balanced?"}
:::character{name="Meera" role="Config reviewer"}
The deploy tool keeps rejecting config files because someone left a `{` open somewhere in 400 lines. Meera wants a quick check before anything is pushed.
:::

:::mission
Write `balanced(text)` in `d02-balanced/brackets.py`, then press **Check**: `balanced("{ port: 8000")` gives `False`, because the `{` is never closed. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A **stack** is a list where you only add and take away at the end. Put every opening bracket on it. When a closing bracket comes, the last one on the stack must be its partner, and you take it off. At the end the stack must be empty.

```python
stack = []
stack.append("(")
stack.append("[")
print(stack.pop())
```

This prints `[`: the bracket that was opened last comes off first.
:::

:::step{type=predict title="Guess first"}
:::question
Is `"([)]"` balanced?
:::
- [ ] Yes: two of each
- [ ] It depends on the language
- [x] No: `)` closes while `[` is still open
:::explain
Counts are not enough. The `)` arrives while the most recent open bracket is `[`, so the order is wrong.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d02-balanced && python3 -c 'from brackets import balanced; print(balanced("{a: [1, (2)]}"))'
```
:::

:::step{type=task task=balanced title="Are the brackets balanced?" file="d02-balanced/brackets.py" line="1"}
Write `balanced(text)` in `d02-balanced/brackets.py`. It gives back `True` when every `(`, `[` and `{` is closed by its own partner and in the right order, and when no closing bracket comes without an open one. Otherwise it gives back `False`.

All other characters are ignored. So a text without any bracket is balanced, and an empty text too.
:::

:::step{type=recap}
- A stack checks nesting: the last bracket opened is the first one closed.
- Counting brackets is not enough, because their order matters.
- An empty stack at the end means that everything was closed.
:::
