:::step{type=story title="Weekly challenge: Not too many OTPs"}
:::character{name="Harpreet" role="Security engineer"}
Attackers hammer the login page: again and again they ask for an OTP, a one-time password, for the same phone number, and each SMS costs money. Harpreet allows at most a few requests per number in any window of time, not per calendar minute, so nobody can burst at the edge of a minute.
:::

:::mission
Finish the class `SlidingLimiter` in `w06-sliding-limit/limiter.py`, then press **Check**. Its method `allow` answers every request with `True` or `False`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Say 2 requests are allowed in 10 seconds. The simple way is to count from 0 to 10, then again from 10 to 20, and so on. But whoever asks at 8, 9, 10 and 11 then gets four in four seconds, because a new count begins at 10.

A **sliding window** has no such edge. Every request looks back from its own time: how many were allowed in the last 10 seconds? For that, the limiter remembers the times of the allowed ones.

| Request at | Allowed and still young | Answer |
|---|---|---|
| 8 | none | yes |
| 9 | 8 | yes |
| 10 | 8 and 9 | no |
| 11 | 8 and 9 | no |
| 18 | 9 | yes |

At 18, the request from 8 is exactly 10 seconds old, and from then on it no longer counts. The oldest time is always the next one to go. A `deque` from `collections` fits well: `append` adds at the right end, and `popleft` takes from the left end.
:::

:::step{type=predict title="Guess first"}
:::question
Limit 2 per 10 seconds; requests at 0, 1 and 10. Is the one at 10 allowed?
:::
- [x] Yes
- [ ] No
- [ ] Only if it is a new key
:::explain
At time 10, the request from time 0 is a full window old and no longer counts. Only the one from time 1 is left, so a second one fits.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/w06-sliding-limit && python3 -c "from limiter import SlidingLimiter; s = SlidingLimiter(2, 10); print([s.allow('98', t) for t in (0, 1, 2, 10, 11)])"
```

For now this prints `[True, True, True, True, True]`: everybody gets through. When your class is right, it prints `[True, True, False, True, True]`.
:::

:::step{type=task task=sliding_limit title="Not too many OTPs" file="w06-sliding-limit/limiter.py" line="1"}
Finish the class `SlidingLimiter` in `w06-sliding-limit/limiter.py`.

- `SlidingLimiter(limit, window)` allows `limit` requests in any `window` seconds. A `limit` or a `window` below 1 raises a `ValueError`.
- `allow(key, now)` decides about one request for the phone number `key`, at the time `now`. When fewer than `limit` requests for this number were allowed in the last `window` seconds, it returns `True` and remembers this one. Otherwise it returns `False`.
- A request that is exactly `window` seconds old no longer counts. A refused request never counts.

`now` is a number of seconds such as `0`, `12` or `4.5`. Whoever calls `allow` says what time it is, so your class needs no clock. The time never goes back, but two requests can come at the same time. `window` can have decimals too.

Every key has a count of its own, and every `SlidingLimiter` counts for itself.

This is one limiter, `s = SlidingLimiter(2, 10)`, call by call:

| Call | Answer | Why |
|---|---|---|
| `s.allow("98", 0)` | `True` | the first one |
| `s.allow("98", 1)` | `True` | the second one |
| `s.allow("98", 2)` | `False` | 0 and 1 count |
| `s.allow("77", 2)` | `True` | another number |
| `s.allow("98", 10)` | `True` | 0 is exactly 10 seconds old, only 1 counts |
| `s.allow("98", 10.5)` | `False` | 1 and 10 count |
| `s.allow("98", 11)` | `True` | only 10 counts |

Then press **Check**.
:::

:::step{type=recap}
- A sliding window has no edge at which somebody gets twice the limit.
- First throw away what is too old, then count, then decide.
- A refused request does not count, or whoever keeps on asking would never get in again.
:::
