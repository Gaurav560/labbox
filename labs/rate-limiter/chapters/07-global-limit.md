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
k6 run --quiet /workspace/07-global-limit/partners.js 2>&1 | grep -E "answered|http_req_duration|ERRO"
```

Captured with the starter:

```text
    answered_200...................: 401   79.745994/s
    http_req_duration..............: med=21.7ms p(95)=22.84ms
```

All 401 went through: 80 a second reached the database. (k6 fits one lookup more than 400 into its 5 seconds. The lab's
database stand-in can take 250 a second, so the times stay good here; Pinpoint's real database is the one that struggles at 50.)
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
Read lines 37 to 67. It is chapter 6's script, on its way to two buckets:

- **Lines 45 to 50** define a small Lua `function`, `refill`, so both buckets are refilled the same way: read the two
  fields, start full when new, add the earned tokens, never above capacity.
- **Lines 52 and 53** refill the key's bucket with its own capacity and rate (`ARGV[1]`, `ARGV[2]`) and everyone's with
  the global numbers (`ARGV[3]`, `ARGV[4]`).
- **Lines 54 to 60** decide and pay, and they are only half written: the key's bucket decides (line 55) and pays (line 59).
  Nobody asks everyone's bucket, and it never pays. The other half is your next task.
- **Lines 61 to 65** save both buckets, give both a lifetime, and return the wait.

What does "both or neither" look like in a script? Here it is on something else. A meeting needs a room **and** a projector. There are
two rooms and one projector, and two teams want to book. The script looks at both counts first, and changes them only if both are fine:

```bash run
redis-cli SET rooms 2; redis-cli SET projectors 1; for i in 1 2; do redis-cli EVAL "local rooms = tonumber(redis.call('GET', KEYS[1])); local projectors = tonumber(redis.call('GET', KEYS[2])); if rooms >= 1 and projectors >= 1 then redis.call('DECR', KEYS[1]); redis.call('DECR', KEYS[2]); return 'booked' end; return 'refused'" 2 rooms projectors; done; redis-cli MGET rooms projectors
```

```text
OK
OK
"booked"
"refused"
1) "1"
2) "0"
```

The second team is refused because there is no projector left, and the room it did not get is still free: `rooms` is 1, not 0. Nothing
was taken from anybody for a meeting that does not happen.

Buckets need one thing more, the wait. When both buckets are short, a request has to wait until **both** can pay, so the **longer** of the
two waits is the true one. Lua's `math.max(a, b)` gives the larger of two numbers, as `math.min` gives the smaller.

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
Finish the two-bucket script, and make `take()` use it, so that all keys together stay within `EVERYONE`. The TODOs are on lines 56
and 77 of `limiter.py`; the one on line 80 is your next task.

When you are done, all of this is true for the script:

- a request goes through only if both buckets hold at least its cost, and then both pay;
- if one of them is short, neither pays: a refused request leaves both buckets as they were;
- if both are short, the script returns the longer of the two waits.

And for `take()`:

- every request is decided by **one** call of this script, which line 67 has registered as `buckets`;
- its first bucket is the key's own, `bucket:<api key>`, with the free plan's numbers for now; its second is everyone's,
  `bucket:all`, with the numbers of `EVERYONE` from line 13;
- the arguments come in the order that the comment on line 38 gives, with the cost last;
- the wait still comes back as a number.

Save the file and restart both copies:

```bash run
cd /workspace/07-global-limit && bash run.sh
```

Then send the ten partners again:

```bash run
k6 run --quiet /workspace/07-global-limit/partners.js 2>&1 | grep -E "answered|http_req_duration|ERRO"
```

Captured with the finished code:

```text
    answered_200...................: 299   59.639236/s
    answered_429...................: 102   20.345157/s
    http_req_duration..............: med=21.95ms p(95)=24.54ms
```

299 lookups got through, against the guess's 300: a full bucket of 50, then 50 a second.

Now look at both buckets after one lookup from a new key. The pause lets everyone's bucket fill up first:

```bash run
sleep 1.2; K=one$RANDOM; curl -s -o /dev/null -H "X-API-Key: $K" http://lb:8080/pin/411001; redis-cli HGETALL bucket:all; redis-cli HGETALL bucket:$K
```

```text
1) "tokens"
2) "49"
3) "ts"
4) "1798063081.409822"
1) "tokens"
2) "9"
3) "ts"
4) "1798063081.409822"
```

Everyone's bucket holds 49 and the key's own 9: both have paid one token. And the time in both is the same, to the microsecond,
because they were written in the same step.

The longer of two waits hardly ever shows by itself, so put both buckets into debt by hand. The key's own gets -25 tokens: at 10 a
second it takes 2.6 seconds until there is one again. Everyone's gets -79, and at 50 a second that takes 1.6. (`T` is half a minute
ahead. With this time in both buckets, nothing arrives in them before your lookup.)

```bash run
K=debt$RANDOM; T=$(($(date +%s) + 30)); redis-cli HSET bucket:$K tokens -25 ts $T > /dev/null; redis-cli HSET bucket:all tokens -79 ts $T > /dev/null; curl -si -H "X-API-Key: $K" http://lb:8080/pin/411001 | grep -i retry-after; redis-cli DEL bucket:all
```

```text
retry-after: 3
(integer) 1
```

2.6 seconds, in whole seconds 3. A 2 would mean that your script answered with the shorter wait. (The last command deletes everyone's
bucket, because its debt would keep all other keys waiting too.)

The usual slips: asking everyone's bucket without letting it pay (it stays full, and 80 a second go through as before), and two calls,
one to `bucket` for the key and one for `bucket:all`. Each call is atomic, but together they are not, and a refused request still pays
the first bucket.

Press **Check**. It sends 10 keys at 8 a second each for 3 seconds. Then it empties everyone's bucket, and after that a key's own,
and looks whether a refused lookup still cost the other bucket a token. Last, it makes both buckets short and reads the Retry-After.
:::

:::step{type=concept title="Plans" file="07-global-limit/limiter.py" line="8-13"}
Lines 8 to 13 hold Pinpoint's plans: free keys get bursts of 10 and 10 a second; pro keys get 30 and 30. Where does
Pinpoint find a key's plan? In a real company, in the customer database, usually cached. In this lab, in Redis: the
key `plan:<api key>` holds `pro`, and a key without one is free. `plan_of()` on lines 70 to 72 reads it:

```python
return await r.get(f"plan:{key}") or "free"
```

`r.get` returns `None` for a missing key, and `None or "free"` is `"free"`. `plan_of()` waits for Redis's answer, so it is an `async`
function like `take()`, and whoever calls it needs `await` too.

You can make any key pro by hand, which is what Pinpoint's sales team would do through an admin page:

```bash run
redis-cli SET plan:my-pro-key pro EX 600
```

```text
OK
```

(`EX 600` makes it expire after 10 minutes, so test keys do not pile up.)

Notice the cost: looking up the plan is one more round trip to Redis on every request, before the script. Real
systems keep plans in each server's memory for a minute or so, because plans change rarely and requests come
constantly. Pinpoint keeps it simple here.
:::

:::step{type=task task=plan_limits title="Your turn: pro keys get the pro plan"}
Make `take()` use the numbers of each key's own plan.

When you are done, all of this is true:

- the key's bucket has the capacity and the rate of the key's plan: a pro key may send 30 at once and then 30 a second, a free
  key 10 and 10;
- the plan is looked up for every request. A partner that the sales team makes pro gets its new limits at once, and nobody
  restarts anything;
- everyone's bucket has not changed.

`plan_of()` and `PLANS` from the last step are all you need. Save the file and restart both copies:

```bash run
cd /workspace/07-global-limit && bash run.sh
```

Then compare a pro key and a free key with `one_key.js`, one after the other. First a pro key that sends 60 a second for 5
seconds:

```bash run
K=pro$RANDOM; redis-cli SET plan:$K pro EX 600; k6 run --quiet -e KEY=$K -e RATE=60 /workspace/07-global-limit/one_key.js 2>&1 | grep -E "answered|ERRO"
```

Captured before this task, and then after it (`OK` is Redis's answer to `SET`):

```text
OK
    answered_200...................: 59    11.787479/s
    answered_429...................: 241   48.148853/s
```

```text
OK
    answered_200...................: 179   35.731297/s
    answered_429...................: 122   24.353174/s
```

Then a free key that sends 20 a second. For this key the task changes nothing:

```bash run
k6 run --quiet -e KEY=free$RANDOM -e RATE=20 /workspace/07-global-limit/one_key.js 2>&1 | grep -E "answered|ERRO"
```

```text
    answered_200...................: 59     11.788743/s
    answered_429...................: 42     8.391987/s
```

Check the numbers against the buckets. In 5 seconds the pro key got 179: 30 at once, then 30 a second, which would be 180. The
free key got 59: 10 at once, then 10 a second, which would be 60. Before this task, the pro key got the free plan's 59 as well.

Press **Check**. It uses a new key as a free one first, then makes it pro in Redis, and measures how much it gets through. Then it
measures a free key.
:::

:::step{type=try title="Rules in a file, changed while it runs" file="07-global-limit/rules.py" line="14-37"}
On Monday the sales team calls. A shop has a festival sale and needs 40 lookups a second until Friday. On Tuesday the database is
under repair, and pro keys have to make do with 20 for an afternoon. Pinpoint's limits stand in its code, on lines 8 to 13 of
`limiter.py`, so each of these wishes means a new version of the code and a restart of every server. Numbers that people often want to
change belong outside the code.

`rules.json` holds the same limits as data, and one more for searches:

```json
[
  {"plan": "*",   "path": "/search", "capacity": 5,  "rate": 5},
  {"plan": "pro", "path": "*",       "capacity": 30, "rate": 30},
  {"plan": "*",   "path": "*",       "capacity": 10, "rate": 10}
]
```

Each rule says whom it is for (the plan), where it holds (the path), and the two numbers of a bucket. A star fits everything.
`rule_for()`, lines 33 to 37 of `rules.py`, takes the **first rule that fits**. So the special rules stand at the top, and the last
one fits everybody: a pro key's search gets 5 a second, all its other requests get 30, and a free key gets 10.

`read_again()`, lines 14 to 30, is how a limit changes without a restart. It looks at the time when the file was last changed, and
reads the file only when that time is new. Look at lines 27 and 28 too: when the new file has a mistake, the last good rules stay. One
missing comma must never leave Pinpoint without limits.

The program calls `read_again()` once a second. Whenever there is news, it asks the two-bucket script 40 times in a row for three
kinds of requests, with the numbers of their rules, and prints how many get through. Start it; it stops after a minute:

```bash run
cd /workspace/07-global-limit && python3 rules.py
```

While it runs, open `rules.json` in the editor. Change both 30s of the pro rule to 20, save the file, and look at the terminal. Then
delete the comma at the end of line 2 and save again. Captured in this lab:

```text
rules.json: 3 rules read
    of 40 at once: free /pin 10, pro /pin 30, pro /search 5
rules.json: 3 rules read
    of 40 at once: free /pin 10, pro /pin 20, pro /search 5
rules.json has a mistake, so the old rules stay. JSONDecodeError: Expecting ',' delimiter: line 3 column 3 (char 68)
    of 40 at once: free /pin 10, pro /pin 20, pro /search 5
```

The first change arrived within a second: 20 instead of 30, and nobody restarted anything. The mistake is named with its line, and the
limits of before still hold. (Now and then you see one more, like 31: a token arrived while the program was asking. Put the comma back
when you are done.)

In Pinpoint, `take()` would ask `rule_for(plan, path)` where it now reads `PLANS[plan]`, and the app would call `read_again()` once a
second in the background. The bucket script would stay as it is.

Looking again and again is called **polling**. It is simple, but a change takes up to one round to arrive. The other way is
**pushing**: whoever changes a rule tells every server at once. Redis can carry such a message. Each program that listens to the
channel `rules` would hear this one:

```bash run
redis-cli PUBLISH rules changed
```

```text
(integer) 0
```

The answer is the number of listeners that heard it. Here nobody listens, and Redis does not keep the message for later. That is the
weak side of pushing: a server that is just restarting never hears of the change. So a system that pushes usually also polls now and
then.

With many servers, the rules also move from a file on one server to a place that all of them can read: Redis, a database, or a
configuration service. You can see all of this in `ratelimit`, the open-source limiter that is used with the Envoy proxy. It keeps its
counts in Redis, as Pinpoint does, and its rules in YAML files, and it loads them again when they change.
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
- [x] It is refused, and its own bucket keeps all of its 30 tokens
- [ ] It goes through: pro partners skip the global limit
- [ ] It goes through, and everyone's bucket goes below zero
:::explain
Both buckets must have enough, and everyone's has none. Because the script pays all or nothing, the pro partner's 30
tokens stay where they are for when everyone's bucket refills.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the script use the longer of the two waits?
:::
- [ ] The longer wait is a small penalty for partners who send too much
- [ ] Everyone's bucket always needs the longer wait, and it comes first
- [x] Both buckets must pay, so the slower one decides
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

Everyone's bucket has a second weakness: it needs one Redis server. Chapter 6 said that in a Redis Cluster all keys of one script must
live on the same server. `bucket:all` cannot live next to every partner's bucket. A system that has outgrown one Redis has two ways
out, and both are less exact. It can ask for everyone's bucket in a second call, and then a refused request may cost its key a token. Or
each part of the cluster gets its share of the 50, and then one part may refuse while another still has tokens.

Limits should also be visible to the people who set them. A good dashboard shows, per key and per layer, how often
the limit fires. A per-key limit that fires all day for one partner is a sales call; a global limit that fires at all
is an engineering emergency.
:::

:::step{type=recap}
You can now:

- stack limits in layers (per key, per plan, global) and explain what each protects;
- check and pay two buckets in one atomic script, all or nothing, with the longer of two waits;
- look up a key's plan and give it that plan's capacity and rate;
- keep limits as rules in a file, find the rule for a request, and change it while the servers run;
- measure layered limits with k6 and check the numbers against the bucket arithmetic.

Next, Part 3, chapter 8: a daily quota, and telling partners where they stand on every answer.
:::
