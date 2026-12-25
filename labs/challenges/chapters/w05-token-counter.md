:::step{type=story title="Weekly challenge: The token counter"}
:::character{name="Lakshmi" role="Passport office"}
The passport office gives every visitor a token. Senior citizens and people with disabilities are served first, but within each group it is strictly first come, first served. Lakshmi's old system lost the order whenever a priority visitor arrived.
:::

:::mission
Finish the class `TokenCounter` in `w05-token-counter/counter.py`, then press **Check**. `issue` gives out the next token, `call` says who is next, and `waiting` counts who is left. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
In a **queue**, whoever came first is served first. New ones join at one end, and the next one leaves at the other. Python has `collections.deque` for that: `append` adds at the right end and `popleft` takes from the left end, each in one step.

```python
from collections import deque

line = deque()
line.append("first")
line.append("second")
print(line.popleft(), len(line))
```

This prints `first 1`: one has left, and one is still waiting.

The passport office keeps two orders at the same time, who came first and who has priority. A single queue knows only the first of them. What can you do about the second?
:::

:::step{type=predict title="Guess first"}
:::question
Tokens: 1 general, 2 priority, 3 general. Who is called first?
:::
- [x] 2
- [ ] 1
- [ ] 3
:::explain
Priority visitors go first, whatever their token number. Then come 1 and 3, in that order.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/w05-token-counter && python3 -c "from counter import TokenCounter; t = TokenCounter(); print(t.issue('Ravi'), t.issue('Kamala', priority=True), t.call(), t.waiting())"
```

For now this prints `0 0 None 0`, because the methods are still empty. When your class is right, it prints `1 2 (2, 'Kamala') 1`.
:::

:::step{type=task task=token_counter title="The token counter" file="w05-token-counter/counter.py" line="1"}
Finish the class `TokenCounter` in `w05-token-counter/counter.py`.

- `issue(name, priority=False)` gives a visitor the next token and returns its number: 1 for the first visitor, then 2, 3 and so on. Both groups share one row of numbers, and no number is given out twice, also not after calls.
- `call()` takes the visitor who is next out of the queue and returns `(token, name)`. Visitors with `priority=True` come before all the others. Within each group, whoever came first goes first. When nobody is waiting, it returns `None`.
- `waiting()` returns how many visitors are waiting, both groups together. It only counts.

Two visitors can have the same name. Every `TokenCounter` has its own visitors, and its first token is 1.

This is one counter `t`, call by call:

| Call | Answer |
|---|---|
| `t.issue("Ravi")` | `1` |
| `t.issue("Kamala", priority=True)` | `2` |
| `t.issue("Sunil")` | `3` |
| `t.call()` | `(2, "Kamala")` |
| `t.call()` | `(1, "Ravi")` |
| `t.waiting()` | `1` |
| `t.issue("Meera", priority=True)` | `4` |
| `t.call()` | `(4, "Meera")` |
| `t.call()` | `(3, "Sunil")` |
| `t.call()` | `None` |

Then press **Check**.
:::

:::step{type=recap}
- A `deque` is a fast queue: first in, first out.
- Two orders at once need two queues, and a rule for which one is asked first.
- One counter for both groups gives every visitor a number that nobody else has.
:::
