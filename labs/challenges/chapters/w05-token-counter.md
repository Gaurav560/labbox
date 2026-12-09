:::step{type=story title="Weekly challenge: The token counter"}
:::character{name="Lakshmi" role="Passport office"}
The passport office gives every visitor a token. Senior citizens and people with disabilities are served first, but within each group it is strictly first come, first served. Lakshmi's old system lost the order whenever a priority visitor arrived.
:::

:::mission
Solve it in `w05-token-counter/counter.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Two **queues** keep two orders: `collections.deque` adds at the right and removes from the left in constant time. Serve from the priority queue while it has anyone, otherwise from the general one. Token numbers come from one counter shared by both, so every token is unique.

```python
from collections import deque
q = deque()
q.append(1); q.append(2)
print(q.popleft())
```
:::

:::step{type=predict title="Guess first"}
:::question
Tokens: 1 general, 2 priority, 3 general. Who is called first?
:::
- [x] 2
- [ ] 1
- [ ] 3
:::explain
Priority visitors go first whatever their token number; then 1 and 3 in order.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/w05-token-counter && python3 -c 'from counter import *; t = TokenCounter(); a = t.issue('"'"'Ravi'"'"'); b = t.issue('"'"'Kamala'"'"', priority=True); c = t.issue('"'"'Sunil'"'"'); print((a, b, c, t.waiting()))'
```
:::

:::step{type=task task=token_counter title="The token counter" file="w05-token-counter/counter.py" line="1"}
In `w05-token-counter/counter.py`, finish `TokenCounter`: `issue(name, priority=False)` returns the next token number (1, 2, 3, ...); `call()` returns `(token, name)` of the next visitor (priority first, each group in arrival order), or `None` when nobody is waiting; `waiting()` is how many are waiting.
:::

:::step{type=recap}
- A deque is a fast first-in, first-out queue.
- Two queues keep two fair orders at once.
- One shared counter keeps every token unique.
:::
