:::step{type=story title="Weekly challenge: Not too many OTPs"}
:::character{name="Harpreet" role="Security engineer"}
Attackers hammer the login page asking for OTPs to the same phone number, and each SMS costs money. Harpreet allows at most a few requests per number in any window of time, not per calendar minute, so nobody can burst at the edge of a minute.
:::

:::mission
Solve it in `w06-sliding-limit/limiter.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
A **sliding-window log** keeps the times of each key's recent requests. On a new request, drop the times that are now older than the window, then allow it only if fewer than `limit` remain. A deque per key keeps the oldest at the left, ready to drop.

```python
from collections import deque
times = deque([1, 5, 9])
while times and times[0] <= 9 - 6:
    times.popleft()
print(list(times))
```
:::

:::step{type=predict title="Guess first"}
:::question
Limit 2 per 10 seconds; requests at 0, 1 and 10. Is the one at 10 allowed?
:::
- [x] Yes
- [ ] No
- [ ] Only if it is a new key
:::explain
At time 10 the request from time 0 is a full window old and drops out, leaving one (time 1), so a second fits.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/w06-sliding-limit && python3 -c 'from limiter import *; s = SlidingLimiter(2, 10); print([s.allow('"'"'98'"'"', t) for t in (0, 1, 2, 10, 11)])'
```
:::

:::step{type=task task=sliding_limit title="Not too many OTPs" file="w06-sliding-limit/limiter.py" line="1"}
In `w06-sliding-limit/limiter.py`, finish `SlidingLimiter(limit, window)`: `allow(key, now)` returns `True` and records the request when fewer than `limit` requests for that key happened in the last `window` seconds (a request exactly `window` seconds old no longer counts), else `False` without recording it. Each key has its own count. A limit or window below 1 raises `ValueError`.
:::

:::step{type=recap}
- A sliding window has no edge to burst at, unlike a fixed minute.
- Drop expired times before counting.
- Refused requests do not count against the key.
:::
