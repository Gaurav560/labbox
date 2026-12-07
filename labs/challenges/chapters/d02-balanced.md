:::step{type=story title="Daily challenge: Are the brackets balanced?"}
:::character{name="Meera" role="Config reviewer"}
The deploy tool keeps rejecting config files because someone left a `{` open somewhere in 400 lines. Meera wants a quick check before anything is pushed.
:::

:::mission
Solve it in `d02-balanced/brackets.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A **stack** is a list where you only add and remove at the end. Push every opening bracket; on a closing bracket, the top of the stack must be its partner, and you pop it. At the end the stack must be empty.

```python
stack = []
stack.append("(")
print(stack.pop())
```
:::

:::step{type=predict title="Guess first"}
:::question
Is `"([)]"` balanced?
:::
- [ ] Yes: two of each
- [x] No: `)` closes while `[` is still open
- [ ] It depends on the language
:::explain
Counts are not enough. The `)` arrives while the most recent open bracket is `[`, so the order is wrong.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d02-balanced && python3 -c 'from brackets import balanced; print(balanced("{a: [1, (2)]}"))'
```
:::

:::step{type=task task=balanced title="Are the brackets balanced?" file="d02-balanced/brackets.py" line="1"}
Write `balanced(text)` in `d02-balanced/brackets.py`: `True` when every `()`, `[]` and `{}` is closed in the right order, `False` otherwise. Other characters are ignored.
:::

:::step{type=recap}
- A stack checks nesting: the last bracket opened is the first one closed.
- Counting brackets is not enough; order matters.
- An empty stack at the end means everything was closed.
:::
