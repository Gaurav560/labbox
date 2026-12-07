:::step{type=story title="Weekly challenge: Remember the recent ones"}
:::character{name="Arjun" role="API developer"}
Arjun's map service looks up the same few addresses again and again, and each lookup costs money. He keeps the recent answers in memory, but only a fixed number: when it is full, the one used longest ago goes.
:::

:::mission
Solve it in `w04-recent-cache/cache.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
An **LRU cache** (least recently used) keeps a fixed number of entries and evicts the stalest one. Python's `dict` remembers insertion order, so moving a key to the end on every use keeps the stalest at the front.

```python
d = {"a": 1, "b": 2}
d["a"] = d.pop("a")
print(list(d))
```
:::

:::step{type=predict title="Guess first"}
:::question
Capacity 2: put a, put b, get a, put c. Which key is gone?
:::
- [ ] a
- [x] b
- [ ] c
:::explain
Getting a made it recent, so b was used longest ago and is evicted when c arrives.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/w04-recent-cache && python3 -c 'from cache import *; c = RecentCache(2); c.put('"'"'a'"'"', 1); c.put('"'"'b'"'"', 2); c.get('"'"'a'"'"'); c.put('"'"'c'"'"', 3); print((c.get('"'"'b'"'"'), c.get('"'"'a'"'"'), c.get('"'"'c'"'"')))'
```
:::

:::step{type=task task=recent_cache title="Remember the recent ones" file="w04-recent-cache/cache.py" line="1"}
In `w04-recent-cache/cache.py`, finish `RecentCache(capacity)`: `get(key)` returns the value or `None` and marks the key as just used; `put(key, value)` stores it as just used and, when over capacity, drops the least recently used key; `len(cache)` is the number of entries. A capacity below 1 raises `ValueError`.
:::

:::step{type=recap}
- LRU evicts the least recently used entry.
- A dict's order can track recency.
- Validate capacity when the cache is made.
:::
