:::step{type=story title="Weekly challenge: Remember the recent ones"}
:::character{name="Arjun" role="API developer"}
Arjun's map service looks up the same few addresses again and again, and each lookup costs money. He keeps the recent answers in memory, but only a fixed number of them. When there is no room for a new one, the one that was used longest ago has to go.
:::

:::mission
Finish the class `RecentCache` in `w04-recent-cache/cache.py`, then press **Check**. `put` stores a value, `get` finds it again, and there are never more entries than the cache has room for. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A cache with a fixed size needs a rule for who has to go. The best known one is **LRU**, least recently used: the entry whose last use is longest ago makes room. What was needed a moment ago will probably be needed again soon, so that one stays.

So the cache has to know two things: the value of each key, and the order in which the keys were last used.

| Call | The keys afterwards, oldest use first |
|---|---|
| `put("fort", 18)` | fort |
| `put("port", 7)` | fort, port |
| `put("fort", 19)` | port, fort |

The third call brings a new value for a key that is there already. That is a use too, so `fort` is the newest again, and `port` would be the next to go.

A dictionary can hold both things for you, because it keeps its keys in the order in which they came in. What has to happen to a key so that it stands at the end again?
:::

:::step{type=predict title="Guess first"}
:::question
Capacity 2: put a, put b, get a, put c. Which key is gone?
:::
- [ ] a
- [x] b
- [ ] c
:::explain
Asking for a is a use as well, so b was the one used longest ago. It has to go when c arrives.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/w04-recent-cache && python3 -c "from cache import RecentCache; c = RecentCache(2); c.put('a', 1); c.put('b', 2); c.get('a'); c.put('c', 3); print(c.get('b'), c.get('a'), c.get('c'), len(c))"
```

For now this prints `None None None 0`, because the methods are still empty. When your class is right, it prints `None 1 3 2`.
:::

:::step{type=task task=recent_cache title="Remember the recent ones" file="w04-recent-cache/cache.py" line="1"}
Finish the class `RecentCache` in `w04-recent-cache/cache.py`.

- `RecentCache(capacity)` makes an empty cache with room for `capacity` entries. A `capacity` below 1 raises a `ValueError`.
- `put(key, value)` stores the value under the key. When the key is there already, the new value takes the place of the old one. When the cache now holds more than `capacity` entries, the one that was used longest ago goes.
- `get(key)` gives the value of the key, or `None` when it is not there. Asking for a key that is not there stores nothing.
- `len(cache)` gives the number of entries.

Every `put` is a use of its key, and so is every `get` that finds it. `len` is not.

A key can be anything that a dictionary takes as a key. A value is never `None`, but it can be `0` or an empty text. Every `RecentCache` has its own entries.

This is a cache with room for two, call by call:

| Call | Answer | The keys afterwards, oldest use first |
|---|---|---|
| `c = RecentCache(2)` | | |
| `c.put("a", 1)` | | a |
| `c.put("b", 0)` | | a, b |
| `c.get("a")` | `1` | b, a |
| `c.put("c", 3)` | | a, c |
| `c.get("b")` | `None` | a, c |
| `c.put("a", 9)` | | c, a |
| `len(c)` | `2` | c, a |

Then press **Check**.
:::

:::step{type=recap}
- LRU: the entry whose last use is longest ago makes room.
- The order of a dictionary can hold the order of use. `OrderedDict` from `collections` has ready-made methods for it, `move_to_end` and `popitem(last=False)`.
- Ask whether a key is there, and not whether its value counts as true: `0` is a value too.
:::
