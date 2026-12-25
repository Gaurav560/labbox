:::step{type=story title="One rider, two customers"}
Basket delivers in slots: "today, 6 pm to 6:30 pm". Each slot has one rider, so each slot can be booked by
exactly one customer.

On a busy evening, Asha and Ravi both tap the 6 pm slot within the same few milliseconds. Both apps say "Your
slot is booked". At 6 pm, one rider has two deliveries on opposite sides of Pune, and one customer gets an angry
phone call.

The booking code checks "is this slot free?" before it books. It is the check-then-act gap from chapter 10 again,
but this time the "act" is not one number you can `DECRBY` in a script: it is a slow check that a rider is free,
then a write, possibly across several systems. What you need is a way to say: **while I am booking this slot,
nobody else may**. That is a **lock**.

Railways solved this problem in the 1870s. On a single track shared by trains in both directions, a driver may enter only
while carrying a token taken from a machine like this Tyer's tablet instrument, and the machines at both ends make sure
only one token is ever out. One token, one train: a lock.

:::photo{src="/lesson-images/redis/tablet-instrument.webp" alt="A green and red Victorian railway machine with a round brass top and a slot at the front where the tablet token comes out" credit="Sir Ross BA" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Tyer's_No._6_Tablet_Instrument.JPG"}
A Tyer's No. 6 tablet instrument, which hands out one token for a single track.
:::

:::mission
Make sure exactly one customer gets each slot, and that a request can only release its own lock.
:::
:::

:::step{type=try title="Double booking, live" file="11-locks/app.py" line="31-41"}
Look at `book()` in `11-locks/app.py`, on the right. It looks whether the slot is booked (`r.exists`), checks that a rider is
free (`time.sleep(0.05)` stands in for that, 50 ms), and stores the booking (`r.set`). Stop another chapter's app if one is still running (**Ctrl+C** in its terminal), and start
this chapter's:

```bash run
cd /workspace/11-locks && uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

Do everything else in a **second terminal** (the + button).
(If a command ever waits and nothing comes back, the app could not load your file. The last lines in the app's terminal
say which line stops it: chapter 6 shows how to read them.)

One customer at a time, it works. Asha books the 7 pm slot (1900), then Ravi tries:

```bash run
redis-cli DEL booking:slot:1900
curl -X POST "localhost:8000/book/1900?customer=asha"; echo; curl -X POST "localhost:8000/book/1900?customer=ravi"; echo
```

```text
(integer) 0
{"slot":1900,"booked_for":"asha"}
{"detail":"Already booked"}
```

(`DEL` frees the slot first, so that you can run this as often as you like.) Now `book_race.py` sends thirty customers at
the 6 pm slot (1800), all at the same moment. Run it three times:

```bash run
cd /workspace/11-locks && for i in 1 2 3; do python3 book_race.py; done
```

```text
told the slot is theirs: 30, told no: 0
the slot is stored for: c28
told the slot is theirs: 30, told no: 0
the slot is stored for: c29
told the slot is theirs: 30, told no: 0
the slot is stored for: c23
```

All thirty customers were told "it is yours", and only one of them is actually stored: the last one to write. The other
twenty-nine will find out at 6 pm. (On a busy computer the requests arrive less evenly, and fewer of them slip through. In
another run of ours it was 2, 3 and 4. One too many is enough for an angry phone call.) The number changes with timing; the
bug never goes away.
:::

:::step{type=concept title="A lock is just a key"}
A **lock** in Redis is nothing more than a key that means "taken", created with the `NX` option you used in
chapter 9 for the stampede:

```text
SET lock:booking:slot:1800 <token> NX PX 2000
```

- `NX`: create it only if it does not exist. Thirty requests send this at once; Redis runs them one at a time,
  so **exactly one** gets `OK` and holds the lock. The other 29 get `(nil)`.
- `PX 2000`: the lock's lifetime, in milliseconds (`PX` is the millisecond version of `EX`). If the holder
  crashes, the lock frees itself after 2 seconds instead of blocking the slot forever.
- `<token>`: a random value only the holder knows, such as a fresh UUID. You will see in a moment why the value
  matters.

The holder then does the real work (check the slot is still free, check a rider, write the booking) knowing
nobody else is doing the same, and finally **releases** the lock by deleting it. A request that did not get the
lock answers 409 straight away, "someone is booking this slot right now".

:::diagram{name="lock-flow"}
Exactly one SET NX succeeds; only that request books, then releases the lock if it still holds its token.
:::

Why is this a **distributed** lock? Basket runs many copies of its app on different servers. A Python lock
(`threading.Lock`) only works inside one process. A Redis lock works across every process and every server,
because they all ask the same Redis.
:::

:::step{type=example title="Worked example: one nightly report, with a release"}
Here is a complete lock on a different job: the nightly report from chapter 9, now with a proper token and a
release. This code is only to read; it is not in your project.

```python
token = uuid.uuid4().hex
if not r.set("lock:report", token, nx=True, px=600_000):
    return  # another worker has it
try:
    build_report()
finally:
    release(r, "lock:report", token)
```

1. `uuid.uuid4().hex` makes a random 32 character token, different for every attempt.
2. `r.set(..., nx=True, px=...)` takes the lock, or gives `None` if someone else holds it.
3. `try` / `finally` makes sure the lock is released even if `build_report()` raises an error. Without it, a crash
   would leave the lock until it expires, and the next worker would have to wait.
4. `release(...)` deletes the lock, but carefully, as the next steps explain.
:::

:::step{type=predict title="Guess first"}
:::question
Worker A holds `lock:report` with a 10 second lifetime, but its work takes 15 seconds. At second 10 the lock
expires and worker B takes it. At second 15, A finishes and runs a plain `DEL lock:report`. What happens?
:::
- [ ] Nothing, because A's lock was already gone
- [x] A deletes B's lock, and a third worker can take it
- [ ] Redis refuses, because the lock now belongs to B
:::explain
A plain `DEL` does not know whose lock it is. A removes B's lock while B is still working, and now B and a third worker C
both believe they hold it. That is why the lock's value is a token, and why release must check it.
:::
:::

:::step{type=task task=book_once title="Your turn: one slot, one booking"}
Make `book()` in `11-locks/app.py` safe:

- Only the request that holds the lock `lock:booking:slot:<slot>` may look at the slot and book it. The lock's value is a
  fresh random token (`uuid` needs an `import` at the top of the file), and it lives **2 seconds** at most.
- A request that does not get the lock is told 409 at once.
- With the lock in hand, the work stays as it is: check that the slot is free (409 if not), check the rider, store the
  booking.
- The lock is released in every case, also when something goes wrong in between. A plain delete is enough for now; the
  next task makes the release safe.

Run `python3 book_race.py`: it should tell exactly one customer yes, every time. Press **Check**.

The usual slip: comparing the answer of `r.set(...)` with `False`. When the lock is taken, redis-py answers `None`, not
`False`, so that test is never true and nobody is turned away. `if not r.set(...)` treats `None` as "did not get it".

Three more mistakes are easy to make, because the race looks fine with them. Check looks for each one in the commands that
your app sends to Redis:

- **The slot is looked at before the lock is taken**, and not again under it. Thirty requests in the same instant go well.
  But a customer who comes a few milliseconds later can look while the slot is still free, get the lock when the first
  booking is done, and book the slot a second time.
- **The lock has no lifetime, or a far too long one.** That works until the day a request crashes while holding it, and then
  the slot is blocked. (`px` counts milliseconds and `ex` counts seconds, so `ex=2000` is more than half an hour.) The same
  happens when a second command sets the lifetime, `SETNX` and then `EXPIRE`: a request may die between the two.
- **The release stands outside `finally`.** A booking that ends early, with an error or with a 409, then leaves its lock
  behind. To see that, Check lets one booking fail in the middle: Redis refuses to store it. The long error about memory in
  your app's terminal comes from there, and it is meant.
:::

:::step{type=concept title="Release only your own lock" file="11-locks/app.py" line="18-28"}
Look at `release_lock()` on the right, an endpoint other Basket services use to release a lock they took. It
deletes the lock, whoever holds it. Try it. Worker A takes `lock:report` with the token `token-A`. Then worker B, whose own
lock expired long ago, asks to release with `token-B`:

```bash run
redis-cli SET lock:report token-A EX 30
curl -X POST localhost:8000/locks/report/release -H "content-type: application/json" -d '{"token": "token-B"}'; echo
redis-cli GET lock:report
```

```text
OK
{"released":true}
(nil)
```

B removed A's lock. The fix is to delete the lock **only if its value is still your token**. But "check the
value, then delete" is two steps, and you know by now what happens in the gap between two steps: the lock could
expire and be taken by someone else right after your check. So it must be **one** step, which means a small Lua
script, like the ones in chapter 10.

Here is such a script for a neighbour of this problem. A long job wants **more time** for its lock, but only if the lock
is still its own:

```lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('PEXPIRE', KEYS[1], ARGV[2])
end
return 0
```

`KEYS[1]` is the lock, `ARGV[1]` the token of the worker who asks, and `ARGV[2]` the new lifetime in milliseconds. (`==`
compares, `then ... end` marks what happens when it is equal.) It answers `1` when the lock was extended and `0` when it
was not: it belongs to somebody else, or it is gone. A has the lock with `token-A`; first B asks for more time, then A:

```bash run
redis-cli SET lock:report token-A PX 30000
for who in token-B token-A; do redis-cli EVAL "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('PEXPIRE', KEYS[1], ARGV[2]) end return 0" 1 lock:report $who 60000; done
redis-cli PTTL lock:report
```

```text
OK
(integer) 0
(integer) 1
(integer) 59998
```

B was refused, A got its extra time, and the lock now has almost a minute left.
:::

:::step{type=task task=safe_unlock title="Your turn: release only your own lock"}
Make `release_lock()` safe. It may remove the lock `lock:<name>` only when the lock's value is the token in the request,
and "compare" and "delete" must be one step inside Redis. Write a script for it and register it near the top of the file,
as you did in chapter 10.

The endpoint answers `{"released": true}` when it removed the lock and `{"released": false}` when it did not. (A script
that returns 1 or 0 becomes `True` or `False` with `bool(...)`.)

Use the same script in `book()`'s `finally` too, with the token you made there. Then try the token-B release from the step
before again: the lock should survive. Press **Check**: it sets a lock for token-A, releases with token-B (the lock must
stay), then with token-A (it must go). Then it lets the lock of a slow booking change hands, and looks whether `book()`
leaves the new owner's lock alone.

The usual slip is to read the lock with `GET` in Python and to delete it with a second command. The right owner gets the
right answers, and the gap is still there. Check looks at the commands your app sends, and asks for one step.
:::

:::step{type=try title="Locked and safe"}
With both tasks done, run the race again, three times:

```bash run
cd /workspace/11-locks && for i in 1 2 3; do python3 book_race.py; done
```

```text
told the slot is theirs: 1, told no: 29
the slot is stored for: c0
told the slot is theirs: 1, told no: 29
the slot is stored for: c0
told the slot is theirs: 1, told no: 29
the slot is stored for: c2
```

One customer told yes, and it is the customer actually stored. And the release, first with B's token, then with A's:

```bash run
redis-cli SET lock:report token-A EX 30
for who in token-B token-A; do curl -X POST localhost:8000/locks/report/release -H "content-type: application/json" -d "{\"token\": \"$who\"}"; echo; redis-cli GET lock:report; done
```

```text
OK
{"released":false}
"token-A"
{"released":true}
(nil)
```

B's attempt changed nothing. A's own token released the lock, and it is gone.

The script you wrote is known in every team that uses Redis for locks: the official documentation has carried it for
years. Since version 8.4 Redis also has a command for exactly this, `DELEX` with the condition `IFEQ` ("if equal"). In
`redis-cli` it looks like this:

```text
> SET lock:report token-A EX 30
OK
> DELEX lock:report IFEQ token-B
(integer) 0
> DELEX lock:report IFEQ token-A
(integer) 1
```

`0`: not B's lock, nothing deleted. `1`: deleted. On a server that has it, this one line replaces the script. On older
servers the script is still the way, and it is the pattern for every "only if it is still mine" that has no command of
its own.

In real Python code you will often meet the lock ready made, because redis-py has one: `r.lock(...)`. Two workers want the
same one:

```bash run
python3 - <<'PY'
import os, redis
r = redis.Redis(host=os.environ["REDIS_HOST"], decode_responses=True)
r.delete("lock:report")
first = r.lock("lock:report", timeout=2, blocking=False)
second = r.lock("lock:report", timeout=2, blocking=False)
print("first:", first.acquire(), "second:", second.acquire())
print(r.get("lock:report"), "for", r.pttl("lock:report"), "ms")
first.release()
print("second, after the release:", second.acquire())
PY
```

```text
first: True second: False
dc34b239c6704327b7671e7413158617 for 1994 ms
second, after the release: True
```

Inside is what you have just written yourself: a random token (yours is another one), `SET` with `NX` and a lifetime
(`timeout=2`), and a script that releases the lock only if the token is still the same. `blocking=False` means "tell me at
once"; without it, `acquire()` waits until the lock is free. `first.extend(5)` asks for more time. Now that you know what it
does, you can use it with a good conscience.
:::

:::step{type=concept title="What a lock cannot promise"}
Your lock does its job, and most systems never need more. But it has three weak spots. They show up seldom, and always on a
bad day. All three end in the same way: somebody **writes** who no longer has the lock.

**1. The work takes longer than the lock lives.** The lock is gone after 2 seconds. If the rider check takes 5 seconds one
evening, the next customer gets the lock while the first booking is still running. You can choose a lifetime far above the
usual time of the work, and you can ask for more time while you work, with the script above. Both make it rarer.

**2. The program stands still.** A whole program can stop for seconds and not know it: the computer has too little memory
and is busy moving programs to the disk, or a virtual machine is being moved to another host. Then it wakes up and goes on
with its next line, and the next line writes. To look "is it still my lock?" just before the write does not help. The program
can stop exactly between the look and the write.

**3. Redis itself dies.** Many companies run a second Redis, a **replica**. It gets a copy of every write, and can take over
when the first one fails (chapter 16). But the copy travels **after** the answer, so this can happen:

:::trace{title="a lock that gets lost when the replica takes over"}
| moment | first Redis | replica | note |
|---|---|---|---|
| Asha takes the lock | lock: asha | empty | Redis answers OK. The copy is still on its way. |
| the first Redis dies | gone | empty | The copy never arrived. |
| the replica takes over | gone | empty | It knows nothing about Asha's lock. |
| Ravi takes the lock | gone | lock: ravi | OK again. Now two customers believe that they hold it. |
:::

The cure is not a better lock. The place where the result is **written** must look as well. So give every lock a number that
grows with each lock handed out: 1, 2, 3. This number is called a **fencing token**. Whoever writes sends the number along,
and the database remembers the highest one it has seen. A write with a lower number comes from somebody whose time is over,
and is refused.

Here it is for Basket's 6 pm slot. Asha's app takes the lock for one second, and then stands still for 1.2 seconds. The
database is SQLite, a small one that comes with Python. It takes the place of Postgres here:

```bash run
python3 - <<'PY'
import os, sqlite3, time, uuid, redis
r = redis.Redis(host=os.environ["REDIS_HOST"], decode_responses=True)
db = sqlite3.connect(":memory:")  # a small database inside this program, in place of Postgres
db.execute("CREATE TABLE slots (slot INTEGER, customer TEXT, fence INTEGER)")
db.execute("INSERT INTO slots VALUES (1800, NULL, 0)")

# In one step: take the lock for ARGV[2] ms, and draw the next number. 0 means that somebody else has the lock.
TAKE = r.register_script("""
if redis.call('SET', KEYS[1], ARGV[1], 'NX', 'PX', ARGV[2]) then
  return redis.call('INCR', KEYS[2])
end
return 0
""")

def take(customer):
    number = TAKE(keys=["lock:demo:1800", "fence:demo:1800"], args=[uuid.uuid4().hex, 1000])
    print(f"{customer}: the lock, with number {number}" if number else f"{customer}: somebody has the lock")
    return number

def store(customer, number):
    change = db.execute("UPDATE slots SET customer = ?, fence = ? WHERE slot = 1800 AND fence < ?",
                        (customer, number, number))
    print(f"{customer}: writes with number {number},", "stored" if change.rowcount else "REFUSED")

asha = take("asha")
ravi = take("ravi")
time.sleep(1.2)       # asha's app stands still, for longer than her lock lives
ravi = take("ravi")
store("ravi", ravi)
store("asha", asha)   # now it wakes up, and goes on where it stopped
print("in the database:", db.execute("SELECT customer, fence FROM slots").fetchone())
PY
```

```text
asha: the lock, with number 1
ravi: somebody has the lock
ravi: the lock, with number 2
ravi: writes with number 2, stored
asha: writes with number 1, REFUSED
in the database: ('ravi', 2)
```

Look at two places in the program:

- `TAKE` is a script like yours with one line more. It takes the lock **and** draws the next number, in one step. In two
  steps, the app could stand still in between and draw its number too late.
- In `store()`, the condition is a part of the write: `WHERE slot = 1800 AND fence < ?`. The row changes only when the new
  number is higher than the stored one. When Asha's app wakes up and writes with number 1, a 2 is already there.

(Run it again, and the numbers are 3 and 4: the counter in Redis only ever grows.)

For a booking there is a guard that is simpler still. Let the database allow each slot only once (`UNIQUE` in Postgres), and a
second booking is impossible, whatever happens to the lock. The lock is still worth having: it saves useless work, and it
gives a quick and friendly no. That is the rule to take with you: **use the lock to avoid trouble, and a rule in the database
where a mistake costs money.**

You will also read about **Redlock**. There the app takes the same lock on several independent Redis servers, usually five, and
needs at least three of them. That helps against the third weak spot, not against the first two. Experts have argued since
2016 about how safe it is. The Redis documentation links to both sides, and recommends fencing tokens.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`SET lock:booking:slot:7 t1 NX PX 2000` answers `(nil)`. What does that mean?
:::
- [x] Someone else holds the lock right now
- [ ] You took the lock, and it was free before
- [ ] The lock has expired, so you can book
:::explain
`NX` writes only when the key is missing, so `(nil)` means it exists: another request is booking slot 7. Answer
409, or wait and try again.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does a lock need a lifetime (`PX 2000`) at all?
:::
- [ ] Redis accepts `NX` only together with a lifetime
- [ ] It limits how long a customer may keep the slot
- [x] If its holder crashes, nobody else would ever remove it
:::explain
Without a lifetime, a crashed holder leaves the lock in place until someone deletes it by hand, and the slot can
never be booked. With one, the worst case is a two second wait.
:::
:::

:::step{type=design title="Design review"}
Locks are where senior engineers earn their keep. Answer each in a few sentences, in your own words.

:::ask{id=lock_expiry}
Your lock expires after 2 seconds, but a slow booking takes 5. What can go wrong, and what would you do about it?
:::

:::ask{id=redis_failover}
Redis has a replica, and the main Redis crashes right after giving you a lock, before copying it to the replica. What can happen?
:::

:::ask{id=fencing}
A lock alone cannot stop a paused server from writing after its lock expired. What extra protection can the database give?
:::
:::

:::step{type=recap}
You can now:

- explain why check-then-act across slow work needs a lock, and why a Redis lock works across many servers;
- take a lock with `SET key token NX PX ms`, and answer 409 when someone else holds it;
- release a lock safely with a compare-and-delete script, so you never remove someone else's lock;
- name the limits of a single Redis lock (slow work, a program that stands still, a failover), and guard the write itself
  with a fencing token or a rule in the database.

That completes the app chapters for now. Next, chapter 12: streams, for orders that must never be lost.

:::photo{src="/lesson-images/redis/redis-11-notes.webp" alt="Handwritten notes about locks: SET lock token NX PX 2000; (nil) = someone else has it; release only your own token; always give it a lifetime; release in finally" ai="true"}
One page of notes for this chapter.
:::
:::
