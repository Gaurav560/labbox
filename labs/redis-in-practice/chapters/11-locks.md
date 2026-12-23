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

:::step{type=try title="Double booking, live" file="11-locks/app.py" line="18-28"}
Look at `book()` in `11-locks/app.py`: check that the slot is not booked (line 24), check a rider (line 26, 50 ms),
store the booking (line 27). Stop another chapter's app if one is still running (**Ctrl+C** in its terminal), and start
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

Check also refuses a lock without a lifetime: it works until the day a request crashes while holding it, and then the
slot is blocked for ever. One mistake Check cannot see, so watch for it yourself: a release outside `finally`. An error
while booking would then leave the lock behind for its full lifetime.
:::

:::step{type=concept title="Release only your own lock" file="11-locks/app.py" line="35-41"}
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
stay), then with token-A (it must go).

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
- name the limits of a single Redis lock: expiry during slow work, failover, and paused processes.

That completes the app chapters for now. Next, chapter 12: streams, for orders that must never be lost.

:::photo{src="/lesson-images/redis/redis-11-notes.webp" alt="Handwritten notes about locks: SET lock token NX PX 2000; (nil) = someone else has it; release only your own token; always give it a lifetime; release in finally" ai="true"}
One page of notes for this chapter.
:::
:::
