:::step{type=story title="Can 500 coins buy 2,000 coins' worth?"}
Basket gives loyalty **coins**: 100 coins off your next order. Asha has 500 coins, so she can redeem five times.

One evening the payments team sees something impossible: a customer with 500 coins redeemed **twenty** times,
and the balance is **minus 1,500**. Nobody broke in. A script on the customer's phone simply sent twenty
redemptions at the same instant, and every one of them was told yes.

The same evening, someone hammers the "send login code" button: Basket sends thousands of text messages to one
phone number, and pays for every one.

Both problems have the same root, and you already met it in chapter 2: **check, then act**, with a gap in between
that other requests can slip through. This chapter closes that gap, in your app, for real.

:::mission
Allow at most three login codes a minute per phone, and make it impossible to spend the same coins twice.
:::
:::

:::step{type=concept title="Check, then act: the gap"}
Look at `redeem()` in `10-atomic-operations/app.py`. It reads like perfectly sensible code:

1. **Read** the balance: `balance = int(r.get(key) or 0)`.
2. **Check** it is enough: `if balance < coins`.
3. Do some work: confirm the order with the payments service. `time.sleep(0.1)` stands in for that, 100 ms.
4. **Spend**: take the coins off with `r.decrby(key, coins)`.

Run one request at a time and it is perfect. Run twenty at once, and all twenty do step 1 before any of them
reaches step 4. All twenty read 500, all twenty pass the check, all twenty spend. This pattern is called
**check-then-act**, and it is behind one of the most common concurrency bugs in web apps (bugs that show only when
several requests run at the same time): booking systems, wallets, coupons, stock counts, "only one free trial per
customer".

:::trace{title='twenty redemptions of 100 coins, check-then-act'}
| moment | request 1 | request 2 | ... requests 3 to 20 | coins:42 | note |
|---|---|---|---|---|---|
| start |  |  |  | 500 | Twenty redemptions arrive together. |
| read | GET: 500 | GET: 500 | GET: 500 each | 500 | Everyone reads before anyone spends. |
| check | 500 >= 100: ok | 500 >= 100: ok | ok each | 500 | Every check passes, because every check saw 500. |
| work | payments, 100 ms | payments, 100 ms | the same | 500 | The gap: a tenth of a second, for every request at once. |
| spend | DECRBY: 400 | DECRBY: 300 | down to -1500 | -1500 | Twenty spends. The balance goes far below zero. |
:::

The cure is to make the check and the change **one single step** that nothing can come between. Redis gives you
two ways: commands that already do several things in one go (like `INCR`, which adds and returns the new count), and
**scripts**, which you will meet below.
:::

:::step{type=try title="Make it race" file="10-atomic-operations/race.py" line="19-32"}
Let's see it on your own app. Stop another chapter's app if one is still running (**Ctrl+C** in its terminal), and start
this chapter's:

```bash run
cd /workspace/10-atomic-operations && uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

When it says `Application startup complete.`, do everything else in a **second terminal** (the + button).
(If a command ever waits and nothing comes back, the app could not load your file. The last lines in the app's terminal
say which line stops it: chapter 6 shows how to read them.)

First, one redemption at a time. Give customer 7 three hundred coins and redeem four times:

```bash run
redis-cli SET coins:7 300
for i in 1 2 3 4; do curl -sS -X POST "localhost:8000/redeem/7?coins=100"; echo; done
```

```text
OK
{"redeemed":100,"left":200}
{"redeemed":100,"left":100}
{"redeemed":100,"left":0}
{"detail":"Not enough coins"}
```

Correct. Now `race.py` gives Asha (customer 42) 500 coins and sends twenty redemptions **at once**. Run it three times:

```bash run
cd /workspace/10-atomic-operations && for i in 1 2 3; do python3 race.py; done
```

```text
200: 20, 409: 0, coins left: -1500
200: 20, 409: 0, coins left: -1500
200: 20, 409: 0, coins left: -1500
```

`200` is the number of redemptions that went through, `409` the number that was refused. Asha's coins were enough for
**five**, and all twenty went through, every time. The balance shows it: far below zero. On a busy computer the requests
arrive less evenly, and then only some of them slip through: in another run of ours it was 8, 9 and 7. But the bug never goes
away, because the 100 ms payments check leaves a wide gap.

And the login codes: four in a row, all sent. (`-o /dev/null` throws the text of the answer away, and
`-w "%{http_code} "` prints only its status code.)

```bash run
for i in 1 2 3 4; do curl -sS -X POST -o /dev/null -w "%{http_code} " localhost:8000/otp/9000000001; done; echo
```

```text
200 200 200 200
```
:::

:::step{type=example title="Worked example: at most 5 wrong passwords a minute"}
The login-code limit is a **rate limit**: at most N actions per time window. Here is the classic Redis way to do
it, on a different problem: lock an account after 5 wrong passwords in a minute. Open `redis-cli` in the second terminal and
type along (`>` is its prompt, shortened):

```text
> INCR login:fails:asha
(integer) 1
> EXPIRE login:fails:asha 60
(integer) 1
> INCR login:fails:asha
(integer) 2
> INCR login:fails:asha
(integer) 3
> TTL login:fails:asha
(integer) 60
```

In code, every wrong password does this:

```python
fails = r.incr(f"login:fails:{user}")
if fails == 1:
    r.expire(f"login:fails:{user}", 60)
if fails > 5:
    raise HTTPException(status_code=429, detail="Too many attempts")
```

1. `INCR` adds one **and returns the new count**, in one step. There is no separate read, so there is no gap:
   twenty wrong passwords at once get the counts 1 to 20, never twenty 1s.
2. Only the **first** attempt of the window (`fails == 1`) starts the 60 second clock. Setting it every time
   would push the window forward forever, and a patient attacker would never be unlocked; nor would Asha.
3. Once the count passes the limit, answer **429 Too Many Requests**, the HTTP status made for this.
4. When the key expires, the count starts again from nothing.

This is called a **fixed window** limit: one counter per minute window. It is simple and good enough for most
limits; the deep dive mentions smarter ones.

A metro turnstile is a rate limit you can touch: it counts people through, one at a time, and stops the next one when the
rules say so.

:::photo{src="/lesson-images/redis/turnstile.webp" alt="A stainless steel metro turnstile with a round blue card reader and an arrow sign, in a Stockholm station" credit="Leo Johannes" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Turnstile_in_Stockholm_Metro_station_in_Slussen-1.jpg"}
A turnstile in the Stockholm metro.
:::
:::

:::step{type=predict title="Guess first"}
:::question
In the rate limit, what goes wrong if you call `EXPIRE key 60` after **every** `INCR`, not just the first?
:::
- [ ] Nothing: it is the same timer, only set again
- [ ] The count goes back to zero with every attempt
- [x] The window never ends while attempts keep coming
:::explain
Each `EXPIRE` restarts the clock. Someone trying once every 50 seconds would keep the counter alive forever, and
a real user who made five mistakes could stay locked out for as long as anyone keeps trying.
:::
:::

:::step{type=task task=otp_limit title="Your turn: stop the login code spam"}
In `send_otp()` in `app.py`, allow at most **3** login codes per phone number per minute:

1. Count the codes in Redis under `otp:count:<phone>`.
2. The count ends one minute after the **first** code.
3. When the count goes over 3, raise `HTTPException(status_code=429, ...)` instead of sending.

Four calls in a row (the loop from "Make it race") should now print `200 200 200 429`. To try again before the minute is
over, `redis-cli DEL otp:count:9000000001`. Press **Check**.

The usual slip is the one from the Guess first above: starting the minute again with every code. Check waits a moment
between two codes and looks whether the clock went on or began again.

The other slip is this chapter's own gap: read the count with `GET`, compare it, and add one afterwards. For four calls in a
row that looks right. So Check also sends 20 requests for one phone at the same moment, and exactly three may go through.
:::

:::step{type=concept title="Scripts: your own atomic command"}
The coins need more than `INCR`. "Spend 100 coins, but **only if** there are at least 100" is a check **and**
a change. (`DECRBY` alone would happily go below zero.)

For rules like this, Redis lets you write your own command, as a small **script** in the Lua language, and run it
**inside** Redis with `EVAL`. Redis runs a script like any other command: from start to finish, with nothing else running
in between. Whatever the script reads cannot change before it writes.

Here is a script for a different rule. The coupon `MANGO20` may be used **three times** in total, by whoever comes first.
Laid out on several lines, it is:

```lua
local used = tonumber(redis.call('GET', KEYS[1]) or '0')
if used >= tonumber(ARGV[1]) then return -1 end
return redis.call('INCR', KEYS[1])
```

1. `redis.call('GET', KEYS[1])` runs a normal Redis command from inside the script. `KEYS[1]` is the first key
   name passed in; `or '0'` treats a missing key as zero; `tonumber` turns the text into a number. `local used` keeps it in
   a variable. (Do not leave `tonumber` out. A script gets text from Redis, and text is compared character by character: as
   text, `'90'` is more than `'100'`, because 9 comes after 1.)
2. `ARGV[1]` is the first extra argument, the limit. If the coupon is used up, the script returns `-1`, our own signal
   for "no", and changes nothing.
3. Otherwise it counts one more use with `INCR` and returns the new count. (A command with more words gets them one after the
   other, with commas between them: `redis.call('EXPIRE', KEYS[1], 60)`.)

Send it to Redis four times:

```bash run
redis-cli DEL coupon:MANGO20
for i in 1 2 3 4; do redis-cli EVAL "local used = tonumber(redis.call('GET', KEYS[1]) or '0') if used >= tonumber(ARGV[1]) then return -1 end return redis.call('INCR', KEYS[1])" 1 coupon:MANGO20 3; done
```

```text
(integer) 0
(integer) 1
(integer) 2
(integer) 3
(integer) -1
```

(The first line of the answer belongs to `DEL`.) Uses 1, 2 and 3 went through, and the fourth was refused.

In the `EVAL` line, the `1` after the script says how many of the following words are **key names** (one:
`coupon:MANGO20`); the rest (`3`) are arguments. Keys are passed separately so that Redis Cluster (chapter 16) knows
which server must run the script.

From Python, `r.register_script(...)` turns a script into a function that you call with `keys=[...]` and `args=[...]`:

```python
USE_COUPON = r.register_script("""
local used = tonumber(redis.call('GET', KEYS[1]) or '0')
if used >= tonumber(ARGV[1]) then return -1 end
return redis.call('INCR', KEYS[1])
""")

uses = USE_COUPON(keys=["coupon:MANGO20"], args=[3])
```

You register it once, near the top of the program. redis-py loads the script into Redis and then runs it by its
fingerprint, so the text is not sent every time. `uses` is what the script returned, as an `int`.
:::

:::step{type=task task=redeem_points title="Your turn: no more free coins"}
Make `redeem()` in `app.py` safe against twenty requests at once. The check and the spend must become one step inside
Redis, so write a script of your own:

- It gets the key of the balance and the cost.
- When the balance is lower than the cost (or there is no balance at all), it changes nothing and returns `-1`.
- Otherwise it takes the cost off and returns what is left.

Then let `redeem()` use it. The answers stay as they are: a 409 when there are not enough coins, otherwise
`{"redeemed": coins, "left": ...}`.

You may keep or drop the payments check: once the spend is one step, the gap no longer matters. Run
`python3 race.py`: it should say `200: 5, 409: 15, coins left: 0`, every time. Press **Check**.

A trap worth knowing: deleting only the `time.sleep(0.1)` line and keeping the `GET`, the check and the `DECRBY`. The gap
shrinks from 100 ms to a fraction of a millisecond, and on a quiet computer the race then often goes well. The bug is
still there: on a busy server, a fraction of a millisecond is plenty of room for two requests to read the same balance.
So Check also looks at the commands that your app sends, and a `GET` followed by a second command does not pass, even when
the numbers were right this time.

The same goes for spending first and giving the coins back when there were too few. For a moment the balance is then below
zero, and another redemption that could be paid is refused for no reason. One step has no such moment.

At the end, Check tries two more customers: one with 90 coins who wants to redeem 100, and one with 1,000 coins who redeems 250.
:::

:::step{type=try title="Both fixed"}
With both tasks done, ask for four login codes again:

```bash run
redis-cli DEL otp:count:9000000001
for i in 1 2 3 4; do curl -sS -X POST -o /dev/null -w "%{http_code} " localhost:8000/otp/9000000001; done; echo
```

```text
(integer) 0
200 200 200 429
```

(The first line belongs to `DEL`.) A fifth attempt says why, in your own words from the code, and Redis shows the count
and the time that is left:

```bash run
curl -sS -X POST localhost:8000/otp/9000000001; echo; redis-cli GET otp:count:9000000001; redis-cli TTL otp:count:9000000001
```

```text
{"detail":"Too many login codes. Try again in a minute."}
"5"
(integer) 60
```

The window started with the first code and will end on its own. And the race, three times in a row:

```bash run
cd /workspace/10-atomic-operations && for i in 1 2 3; do python3 race.py; done
```

```text
200: 5, 409: 15, coins left: 0
200: 5, 409: 15, coins left: 0
200: 5, 409: 15, coins left: 0
```

Exactly five through, every time, however the requests interleave.
:::

:::step{type=try title="Several changes at once: MULTI, EXEC and WATCH"}
Both tasks changed **one** key. Sometimes two keys must change together. Ten boxes of mangoes go from the Kothrud store to
the Baner store: one number goes down, the other goes up. If the app crashes between the two commands, ten boxes have
vanished from the books.

Redis can run several commands as **one block**, called a **transaction**. `MULTI` begins it, and `EXEC` ("execute") runs
it:

```bash run
redis-cli <<'END'
MSET stock:kothrud:mangoes 30 stock:baner:mangoes 5
MULTI
DECRBY stock:kothrud:mangoes 10
INCRBY stock:baner:mangoes 10
EXEC
END
```

```text
OK
OK
QUEUED
QUEUED
1) (integer) 20
2) (integer) 15
```

(The two `END` tell the terminal where the list of commands begins and ends.) The first `OK` belongs to `MSET`, the second
one to `MULTI`. From then on Redis only writes the commands down, and answers `QUEUED`. `EXEC` runs them all, one after the
other, with no other client in between, and gives you their answers together. If the connection breaks before `EXEC`,
nothing is done at all.

Now this chapter's question again: move ten boxes, but **only if** Kothrud has at least ten. Inside a transaction you cannot
decide that, because a `GET` is only `QUEUED` too. You have to read **before** `MULTI`, and there is the gap again.

`WATCH` makes the gap harmless. It tells Redis: remember this key for me, and if anybody changes it before my `EXEC`, then
do nothing. In Python, a transaction is the pipeline of chapter 6 without `transaction=False`. This program moves ten boxes.
At its first attempt, another client sells five of them at the worst possible moment:

```bash run
python3 - <<'PY'
import os, redis
r = redis.Redis(host=os.environ["REDIS_HOST"], decode_responses=True)
kothrud, baner = "stock:kothrud:mangoes", "stock:baner:mangoes"
r.mset({kothrud: 30, baner: 5})
SOLD_MEANWHILE = 5

def move(boxes):
    attempt = 0
    while True:
        attempt += 1
        with r.pipeline() as pipe:
            pipe.watch(kothrud)              # tell me if this key changes
            have = int(pipe.get(kothrud))    # after watch, a read is answered at once
            print(f"attempt {attempt}: Kothrud has {have}")
            if have < boxes:
                return "not enough, nothing moved"
            if attempt == 1:
                r.decrby(kothrud, SOLD_MEANWHILE)  # another client is quicker
            pipe.multi()                     # from here on, commands are only queued
            pipe.decrby(kothrud, boxes)
            pipe.incrby(baner, boxes)
            try:
                return pipe.execute()
            except redis.WatchError:
                print("  somebody changed it, so nothing was done. Once more:")

print(move(10))
PY
```

```text
attempt 1: Kothrud has 30
  somebody changed it, so nothing was done. Once more:
attempt 2: Kothrud has 25
[15, 15]
```

Follow the two attempts in the code:

1. `pipe.watch(kothrud)` starts the watching. Until `pipe.multi()`, the pipeline sends each command at once, so `pipe.get`
   gives a real number: 30, which is enough.
2. `r.decrby(...)` plays the other client. It goes over a connection of its own.
3. `pipe.multi()` begins the block, and the two changes are queued.
4. `pipe.execute()` sends the block with `EXEC`. Redis sees that the watched key has changed and does **none** of it.
   redis-py turns that into a `WatchError`. (In `redis-cli`, `EXEC` answers `(nil)`.)
5. The loop starts again from the top, with a **new look**. 25 is still enough, nobody disturbs the second attempt, and
   both stores have 15 boxes.

The new look is the point. Write `SOLD_MEANWHILE = 25` in place of the 5, and run it once more: the second attempt finds 5
boxes and answers `not enough, nothing moved`. Without `WATCH`, the program would have moved ten boxes although only five
were left.

This way of working is called **optimistic locking**. Nobody is kept waiting: you hope that nobody comes in between, and
you try again if somebody did. So which tool when?

| You want to | Use |
|---|---|
| change one number | `INCRBY` or `DECRBY`, one command |
| change several keys together, without a condition | `MULTI` and `EXEC` |
| read, decide, then change | a script, or `WATCH` and another attempt |

For the last line, take a script when Redis alone can decide, as with "are there enough coins?". For twenty requests at once
that is twenty runs. With `WATCH`, most of the twenty would clash and start again, some of them many times. `WATCH` is for
decisions that need your Python code, on keys that seldom change at the same moment.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is `INCR` followed by a check of the number it returns safe, while `GET`, check, `SET` is not?
:::
- [x] Each request gets its own number, in one step
- [ ] `INCR` is so fast that no other request can slip in between
- [ ] `INCR` locks the key until the check is done
:::explain
With `INCR`, twenty requests get 1, 2, 3 and so on up to 20, and each decides on its own number. With `GET` they
can all read the same number before any of them writes.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A Lua script running inside Redis takes 200 ms because it loops over a huge list. What happens meanwhile?
:::
- [ ] Other clients are served in between, by other threads
- [x] Every other client waits until it is done
- [ ] Redis stops the script, because it takes too long
:::explain
A script runs as one command, and Redis runs one command at a time. The same property that makes a script atomic makes a
slow script freeze everyone, and Redis does not stop it for you. Keep scripts small: a few reads and writes on a few keys.
:::
:::

:::step{type=deep-dive title="Go deeper: errors in a transaction, and smarter rate limits"}
**A Redis transaction takes nothing back.** Databases such as Postgres undo the whole transaction when one step of it
fails (a **rollback**). Redis does not. Here the middle command fails, because `INCR` cannot count with a name:

```bash run
redis-cli <<'END'
SET shop:name Basket
MULTI
SET demo:one a
INCR shop:name
SET demo:two b
EXEC
END
```

```text
OK
OK
QUEUED
QUEUED
QUEUED
1) OK
2) (error) ERR value is not an integer or out of range
3) OK
```

The commands before and after it were done all the same. So make sure that every key has the right type **before** you start.
Only a command that Redis cannot even read, such as one with a missing argument, is refused at once. `EXEC` then refuses
the whole block.

**A command that knows the limit.** Since version 8.8, Redis has `INCREX`, an `INCR` with borders. The login-code limit is
one command with it:

```text
> INCREX demo:codes UBOUND 3 EX 60 ENX
1) (integer) 1
2) (integer) 1
> INCREX demo:codes UBOUND 3 EX 60 ENX
1) (integer) 2
2) (integer) 1
> INCREX demo:codes UBOUND 3 EX 60 ENX
1) (integer) 3
2) (integer) 1
> INCREX demo:codes UBOUND 3 EX 60 ENX
1) (integer) 3
2) (integer) 0
```

`UBOUND 3` says "never above 3", and `EX 60 ENX` sets a timer of 60 seconds only when the key has none yet. It answers two
numbers: the value now, and how much was really added. The fourth call added 0, so the limit is reached. This also closes
a small gap that `INCR` and `EXPIRE` leave: if the app crashes exactly between the two, the counter has no timer, and the
phone is blocked for ever. Coins work the same way with a lower border: `BYINT -100 LBOUND 0`. Older servers do not have
`INCREX`, and a script can express any rule you can think of, so it is worth knowing both.

**Functions.** Since Redis 7 you can also load scripts permanently as **functions** (`FUNCTION LOAD`), named and
versioned, instead of sending them with each deploy.

**Better rate limits.** A fixed window allows a burst at the edge: 3 codes at 10:00:59 and 3 more at 10:01:00.
A **sliding window** counts the last 60 seconds exactly, for example with a sorted set of timestamps
(`ZADD`, `ZREMRANGEBYSCORE`, `ZCARD`, all in one script). A **token bucket** allows short bursts but a steady
average. LabBox has a whole lab on rate limiters if you want to go further.

**Rate limits protect money, too.** Every login code costs Basket a text message. Rate limits on anything that
costs money per call (texts, emails, paid APIs) are as important as the ones that stop attackers.
:::

:::step{type=recap}
You can now:

- recognise check-then-act races, and reproduce one with many requests at once;
- build a fixed-window rate limit with `INCR` and an `EXPIRE` on the first hit, answering 429;
- write a small Lua script and run it with `EVAL`, or from Python with `register_script`;
- explain why a script is atomic, and why it must stay small;
- change several keys as one block with `MULTI` and `EXEC`, and use `WATCH` to try again when somebody was quicker.

Next, chapter 11: locks, for work that must happen once and only once.

:::photo{src="/lesson-images/redis/redis-10-notes.webp" alt="Handwritten notes about atomic operations: check, then act = a race; INCR + EXPIRE = a rate limit; 429 = too many requests; a Lua script runs alone; keep scripts small" ai="true"}
One page of notes for this chapter.
:::
:::
