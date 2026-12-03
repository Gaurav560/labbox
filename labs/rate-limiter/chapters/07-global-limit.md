:::step{type=story title="Ten polite partners"}
Good news: every partner now stays under its limit, exactly, on any number of servers. Bad news: Pinpoint now has ten
partners, and its database starts to struggle above 50 lookups a second **in total**. Each partner is polite. Together
they are not: ten partners at 8 a second each is 80 a second, and every one of them is within its own limit.

Per-key limits protect partners **from each other**. Nothing yet protects the **database from everyone**. Real APIs
stack several limits, and a request goes through only if every one of them allows it.

The same week, the sales team signs Pinpoint's first **pro** partner, who pays for 30 lookups a second instead of 10.
The limiter has to know who is who.

:::mission
Add a bucket for everyone together (50 a second), checked in the same atomic step as the key's own bucket, and give
each key the limits of its plan.
:::
:::

:::step{type=try title="Ten partners at once" file="07-global-limit/partners.js"}
Start this chapter's copies:

```bash run
cd /workspace/07-global-limit && bash run.sh
```

`partners.js` sends 80 lookups a second for 5 seconds, taking turns between 10 new keys, so each key sends 8 a second:

```bash run
k6 run --quiet partners.js 2>&1 | grep -E "answered|http_req_duration"
```

Captured with the starter:

```text
     answered_200...................: 400   79.855601/s
     http_req_duration..............: med=20.77ms p(95)=21.36ms
```

All 400 went through: 80 a second reached the database. (The lab's database stand-in can take 250 a second, so the
times stay good here; Pinpoint's real database is the one that struggles at 50.)
:::

:::step{type=concept title="Layers of limits"}
A request to a real API usually passes several limits, each protecting something different:

| Layer | Example | Protects |
|---|---|---|
| per key | 10 a second for each free partner | partners from each other |
| per plan | 30 a second for pro partners | the business: you get what you pay for |
| global | 50 a second for everyone | the database, or a paid service behind the API |
| per endpoint | 5 searches a second | expensive operations (chapter 3) |

The rule that joins them: **a request goes through only if every layer allows it.**

For Pinpoint that means two token buckets per request: the key's own (`bucket:<api key>`) and one shared by everyone
(`bucket:all`). Both refill as in chapter 4. And here is the subtle part: they must be checked and paid **together**.

Imagine checking them one after the other. The key's bucket says yes and takes a token; then the global bucket says
no. The request is refused, but the key has lost a token for a lookup it never got. Under load, partners would be
refused for traffic they did not even send. And checking both, then paying both, in two steps reopens chapter 6's
race. So: **one script, both buckets, all or nothing.**
:::

:::step{type=concept title="The two-bucket script" file="07-global-limit/limiter.py" line="37-67"}
Read lines 37 to 67. It is chapter 6's script, grown to two buckets:

- **Lines 45 to 50** define a small Lua `function`, `refill`, so both buckets are refilled the same way: read the two
  fields, start full when new, add the earned tokens, never above capacity.
- **Lines 52 and 53** refill the key's bucket with its own capacity and rate (`ARGV[1]`, `ARGV[2]`) and everyone's with
  the global numbers (`ARGV[3]`, `ARGV[4]`).
- **Lines 54 to 56** work out the wait. If the key's bucket is short, the wait is its missing tokens at its rate. If
  everyone's bucket is short too, the wait is the **longer** of the two (`math.max`): a request must wait until both
  can pay.
- **Lines 57 to 60**: only if nothing is short do **both** buckets pay. Otherwise neither does.
- **Lines 61 to 65** save both buckets, give both a lifetime, and return the wait.

After one lookup from a new key, both buckets have paid one token, captured in this lab:

```text
$ redis-cli HGETALL bucket:all
tokens
49
ts
1796280143.74382
$ redis-cli HGETALL bucket:x21309
tokens
9
ts
1796280143.74382
```

Same time in both, to the microsecond: they were written in the same step.

Check yourself: the key's bucket holds 3 tokens, everyone's holds 0.5, and a bulk lookup costs 2. Is it allowed, and
does the key's bucket change? (No: everyone's bucket is short. The key keeps its 3 tokens, refilled.)
:::

:::step{type=predict title="Guess first"}
:::question
Ten keys each send 8 lookups a second for 5 seconds. Each key's bucket is 10 tokens at 10 a second; everyone's bucket
is 50 tokens at 50 a second. About how many of the 400 lookups get through?
:::
- [ ] 250
- [x] 300
- [ ] 400
:::explain
No key goes over its own 10 a second, so only everyone's bucket refuses. It starts full (50) and gains 50 a second for
5 seconds (250): 300 in all.
:::
:::

:::step{type=task task=global_limit title="Your turn: a bucket for everyone"}
Make `take()` use the two-bucket script, so all keys together stay within `EVERYONE`.

Step by step:

1. In `limiter.py`, below the TODOs on line 77, call `buckets` (not `bucket`) with two keys: `bucket:<api key>` and
   `bucket:all`.
2. Pass five args in the script's order: the key's capacity and rate (still the free plan's for now), `EVERYONE`'s
   capacity and rate, and the cost.
3. Return the answer as a float, as before.
4. Run `bash run.sh` and `partners.js` again. Captured with the finished code:

```text
     answered_200...................: 299   59.692225/s
     answered_429...................: 101   20.163594/s
     http_req_duration..............: med=20.77ms p(95)=21.55ms
```

299 of 400, against the guess's 300: a full bucket of 50, then 50 a second.

The usual slip: two calls, one to `bucket` for the key and one for `bucket:all`. Each is atomic, but together they are
not, and a refused request still pays the first bucket.

Press **Check**. It sends 10 keys at 8 a second each for 3 seconds.
:::

:::step{type=concept title="Plans" file="07-global-limit/limiter.py" line="8-13"}
Lines 8 to 13 hold Pinpoint's plans: free keys get bursts of 10 and 10 a second; pro keys get 30 and 30. Where does
Pinpoint find a key's plan? In a real company, in the customer database, usually cached. In this lab, in Redis: the
key `plan:<api key>` holds `pro`, and a key without one is free. `plan_of()` on lines 70 to 72 reads it:

```python
return await r.get(f"plan:{key}") or "free"
```

`r.get` returns `None` for a missing key, and `None or "free"` is `"free"`.

You can make any key pro by hand, which is what Pinpoint's sales team would do through an admin page:

```bash run
redis-cli SET plan:my-pro-key pro EX 600
```

(`EX 600` makes it expire after 10 minutes, so test keys do not pile up.)

Notice the cost: looking up the plan is one more round trip to Redis on every request, before the script. Real
systems keep plans in each server's memory for a minute or so, because plans change rarely and requests come
constantly. Pinpoint keeps it simple here.
:::

:::step{type=task task=plan_limits title="Your turn: pro keys get the pro plan"}
Make `take()` use each key's plan.

Step by step:

1. At the start of `take()`, look up the key's plan with `await plan_of(key)` and get its numbers from `PLANS`.
2. Pass that plan's capacity and rate as the first two args, instead of the free plan's.
3. Run `bash run.sh`, then compare a pro key and a free key with `one_key.js`, one at a time:

```bash run
K=pro$RANDOM; redis-cli SET plan:$K pro EX 600; k6 run --quiet -e KEY=$K -e RATE=60 one_key.js 2>&1 | grep -E "answered"
```

```bash run
k6 run --quiet -e KEY=free$RANDOM -e RATE=20 one_key.js 2>&1 | grep -E "answered"
```

Captured with the starter (pro key, then free key):

```text
     answered_200...................: 59    11.798333/s
     answered_429...................: 242   48.393164/s
```

```text
     answered_200...................: 59    11.796016/s
     answered_429...................: 42    8.397164/s
```

And with the finished code:

```text
     answered_200...................: 179   35.798189/s
     answered_429...................: 121   24.198776/s
```

```text
     answered_200...................: 59    11.796382/s
     answered_429...................: 42    8.397424/s
```

Over 5 seconds, the pro key got 179 (30 at once, then 30 a second: 180) and the free key 59 (10, then 10 a second: 60).
With the starter, both got the free plan's 59.

Press **Check**. It makes one key pro in Redis, then measures a pro key and a free key.
:::

:::step{type=design title="Design review"}
Senior engineers explain their choices. Answer each in a few sentences, in your own words. A tutor reads your answers
and gives feedback.

:::ask{id=redis_down}
Redis goes down for a minute. What does Pinpoint's limiter do now, and what should it do? Think about partners, about
the database, and about the different endpoints. (Chapter 10 measures it.)
:::

:::ask{id=two_servers}
Why did the first limiter, with a dict in the app, let a partner through at twice its limit once Pinpoint ran on two
servers?
:::

:::ask{id=burst}
With a fixed one-second window of 10, can a partner ever get more than 10 requests through within one second? How do
the sliding log and the token bucket answer that?
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Everyone's bucket is empty because of heavy traffic, and a pro partner with a full bucket of 30 sends one lookup. What
happens?
:::
- [ ] It goes through: pro partners skip the global limit
- [x] It is refused, and its own bucket keeps its tokens
- [ ] It goes through and everyone's bucket goes below zero
:::explain
Both buckets must have enough, and everyone's has none. Because the script pays all or nothing, the pro partner's 30
tokens stay where they are for when everyone's bucket refills.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the script use the longer of the two waits?
:::
- [x] A request can only go through when both buckets can pay, so it must wait for the slower one
- [ ] To punish partners who hit the global limit
- [ ] Because Lua has no min function
:::explain
If the key's bucket needs 0.1 s and everyone's needs 0.4 s, a partner that retries after 0.1 s is refused again by
everyone's bucket. The honest answer is 0.4 s.
:::
:::

:::step{type=deep-dive title="Go deeper: noisy neighbours and load shedding"}
A global limit has a weakness: whoever sends most takes most of it. If five free partners flood at their full 10 a
second, they use everyone's 50, and a sixth partner sending one lookup a minute is refused. This is called the
**noisy neighbour** problem. Real systems soften it in several ways:

- set the global limit well above the sum of normal traffic, so it only fires in emergencies;
- give each plan its own share of the global capacity (pro partners get a guaranteed part);
- **load shedding**: when the system is overloaded, refuse the least important traffic first (Stripe's 2017 post
  describes a load shedder that keeps capacity for critical requests, like creating charges, by refusing less critical
  ones first).

Limits should also be visible to the people who set them. A good dashboard shows, per key and per layer, how often
the limit fires. A per-key limit that fires all day for one partner is a sales call; a global limit that fires at all
is an engineering emergency.
:::

:::step{type=recap}
You can now:

- stack limits in layers (per key, per plan, global) and explain what each protects;
- check and pay two buckets in one atomic script, all or nothing, with the longer of two waits;
- look up a key's plan and give it that plan's capacity and rate;
- measure layered limits with k6 and check the numbers against the bucket arithmetic.

Next, Part 3, chapter 8: a daily quota, and telling partners where they stand on every answer.
:::
