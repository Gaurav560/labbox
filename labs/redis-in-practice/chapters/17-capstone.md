:::step{type=story title="Production is slow, and it is your shift"}
It is 11 pm. Basket's dashboard shows response times jumping: most requests are quick, but every few seconds a
burst of them takes ten or twenty times longer than usual. Customers are noticing. The team chat has already
started guessing: "Is it the network?" "Is Redis overloaded?" "Should we restart it?"

NASA's flight controllers made another way of working famous, here in Mission Control during Apollo 9 in 1969: watch the numbers, find the cause, fix it calmly. Production incidents are still run the same way.

:::photo{src="/lesson-images/redis/apollo-mission-control.webp" alt="Rows of flight controllers at consoles with small screens, facing a wall of large displays, in NASA's Mission Control room" credit="NASA" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Mission_Operations_Control_Room_during_Apollo_9.jpg"}
Mission Control during Apollo 9, 1969.
:::

You have everything you need to answer properly, from this whole course. Redis runs one command at a time (chapter
2). Some commands are slow by nature, and the slow log remembers them (chapter 13). Big keys are dangerous to read
and dangerous to delete (chapters 13 and 14). This capstone puts them together, the way a real incident does:
gather the facts, find the cause, fix it without making things worse, and say what should change.

This is what the team can tell you. Redis holds 30,000 customer sessions. An operations dashboard asks it every few
seconds how many customers are signed in. And "there used to be some report at night". What exactly is slow, nobody knows.
You will find out.

:::mission
Find the two commands that make everybody wait, then repair both, without making anything worse.
:::
:::

:::step{type=try title="Gather the facts" file="17-capstone/app.py" line="16-21"}
Start the dashboard's app. It is the file on the right, and it has just one endpoint:

```bash run
cd /workspace/17-capstone && uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

Leave it running, open a second terminal, and ask it the way the dashboard does:

```bash run
curl -sS -w "  %{time_total} s\n" localhost:8000/sessions/active
```

```text
{"active":30000}  0.045624 s
```

It answers, and not even slowly. But "it is fast for me" is not the question. The question is what it does to
**everybody else** while it runs, and the slow log knows that. In this Redis it catches every command that takes longer
than 1 ms (1,000 microseconds). Ask for up to 50 entries, the newest first:

```bash run
redis-cli SLOWLOG GET 50
```

Read it like in chapter 13: the third number of each entry is the duration in microseconds, and the fourth part is the
command with its key. **Two different commands** are in there. Find both, and note for each: its name, its key, and how
long it takes.

Then look closer. These questions help, and none of the commands changes anything:

| What you want to know | How to ask |
|---|---|
| What type is the key? | `TYPE key` |
| How many elements does it have? | `HLEN key` for a hash, `LLEN` for a list, `SCARD` for a set, `ZCARD` for a sorted set |
| How many bytes does it take? | `MEMORY USAGE key` |
| How often did a command run, and how long does it take on average? | `INFO commandstats` |
| Who sends it? | the code of the app on the right |

**Check yourself:** one of the two is sent by the dashboard. The other one reads one single, very large key from beginning
to end. When you know both, go on.

(Is the slow log empty, or is only one command in it? It lives in memory, and the lab's servers stop when you have been away
for a while. Play the evening again with `basket-data 17` in the terminal, then ask the dashboard once more.)
:::

:::step{type=concept title="SCAN: walk the keys in small steps"}
The dashboard's command is `KEYS session:*`. In the code on the right it is `r.keys("session:*")`. It has to look at
**every key in the database** to find the matching ones, and it does it as one command. Here that is 30,000 keys, in a few
milliseconds. The time grows in step with the number of keys: by the same rate, a Redis with 10 million keys would need about a
second, every few seconds, with nobody else served meanwhile. That is why the official documentation warns against `KEYS` in
production, and why many companies forbid it.

**SCAN** finds the same keys in **small pieces**. Each call looks at a small batch of keys and returns two things: a
**cursor**, a number that says where to continue, and the matching keys from that batch. Start with cursor `0`, and look at
about five keys:

```bash run
redis-cli SCAN 0 MATCH 'session:*' COUNT 5
```

```text
1) "24576"
2) 1) "session:s23180"
   2) "session:s17041"
   3) "session:s4904"
   4) "session:s1514"
   5) "session:s15122"
```

The first line is the cursor. Call again with **your** cursor, and the walk goes on where it stopped:

```bash run
redis-cli SCAN 24576 MATCH 'session:*' COUNT 5
```

```text
1) "28672"
2) 1) "session:s27345"
   2) "session:s19464"
   3) "session:s3961"
   4) "session:s8484"
   5) "session:s22906"
   6) "session:s2123"
```

And so on, until a call returns the cursor `0`: then every key has been visited. (The cursors jump around. They are
positions in Redis's internal table, not counts.) `COUNT` is a hint for how much work to do per call, not how many keys come
back. With `COUNT 1000`, a walk over 30,000 keys takes about 30 calls, and between two calls Redis serves everybody else, so
no client ever waits long.

In Python you do not have to handle the cursor yourself. `scan_iter` makes all the calls and gives you the keys one by one,
ready for a loop. This would print the name of every cached price, about 500 keys at a time:

```python
for key in r.scan_iter(match="price:*", count=500):
    print(key)
```

Two honest small print points. SCAN does more work in total than KEYS (many small calls instead of one), and if
keys are added or removed while it walks, it may return a key twice or miss a brand-new one. For a dashboard
count, both are fine. For anything else, design so that a duplicate does no harm.

:::diagram{name="slow-command"}
One big command has Redis to itself; with SCAN, other clients' commands run between the small steps.
:::
:::

:::step{type=task task=scan_not_keys title="Your turn: count sessions without KEYS" file="17-capstone/app.py" line="16-21"}
Change `active_sessions()` in `17-capstone/app.py`, so that it counts the `session:*` keys without `KEYS`: in small steps of
about 1000 keys, with other clients served in between. The answer must stay the same: `{"active":30000}`.

Save the file (the app restarts by itself) and ask the endpoint once more with `curl localhost:8000/sessions/active`. (No
answer at all? Then the app could not load your file, and the last lines in its terminal say which line stops it.) Then press
**Check**. It reads Redis's own statistics while your endpoint runs, so it sees which commands were used, and in how many
steps.

Four slips are common here:

- `len()` around `scan_iter(...)` fails with `object of type 'generator' has no len()`. A generator hands out one item at a
  time and does not know how many will come. So count them as they arrive.
- Calling `r.scan(...)` **once** is a single step of the walk. The endpoint then answers about `1000` instead of `30000`.
- A giant step, like `count=1000000`, walks all keys in one go, and everybody waits as long as with `KEYS`.
- Without `count`, a step looks at only about 10 keys. The number is right, but in our lab the walk then took 2,867 round trips.
:::

:::step{type=concept title="Removing a big key: DEL or UNLINK"}
Now the other command in your slow log, the one that reads a huge key in one go. You asked around, and the answer is: that
was the old nightly report. Nobody needs the key any more. So the best repair is to remove it. But **how** you remove it
matters, because freeing that much is real work.

Never find that out on the server that is in trouble. Take one that nobody uses: a small Redis on your own machine, as in
chapter 15. This one listens on port 7003, stores nothing on disk, and logs everything slower than 1 ms:

```bash run
cd /tmp && redis-server --port 7003 --bind 127.0.0.1 --save "" --slowlog-log-slower-than 1000 --daemonize yes --logfile test.log
```

Give it two hashes with 150,000 fields each, one for every way of removing it:

```bash run
python3 - <<'PY'
import redis

r = redis.Redis(port=7003)
pipe = r.pipeline(transaction=False)
for i in range(150_000):
    pipe.hset("test:first", f"field:{i}", "some value")
    pipe.hset("test:second", f"field:{i}", "some value")
pipe.execute()
print("test:first has", r.hlen("test:first"), "fields, test:second has", r.hlen("test:second"))
PY
```

```text
test:first has 150000 fields, test:second has 150000
```

Remove the first one with `DEL`, and see whether the slow log noticed:

```bash run
redis-cli -h localhost -p 7003 DEL test:first
redis-cli -h localhost -p 7003 SLOWLOG GET 1
```

```text
(integer) 1
1) 1) (integer) 1
   2) (integer) 1798063131
   3) (integer) 31076
   4) 1) "DEL"
      2) "test:first"
   5) "127.0.0.1:51440"
   6) ""
   7) (integer) 2
   8) (integer) 16619
```

It did. `DEL` frees the key **and all its fields** inside the command, one after the other: 31 milliseconds in this
run, and nobody else would have been served meanwhile. That is the same freeze you are here to end.

Now the second one, the other way:

```bash run
redis-cli -h localhost -p 7003 UNLINK test:second
redis-cli -h localhost -p 7003 SLOWLOG GET 1
```

```text
(integer) 1
1) 1) (integer) 1
   2) (integer) 1798063131
   3) (integer) 31076
   4) 1) "DEL"
      2) "test:first"
   5) "127.0.0.1:51440"
   6) ""
   7) (integer) 2
   8) (integer) 16619
```

This key is gone as well, and the newest entry in the slow log is still the old `DEL`: `UNLINK` was too quick to be caught.
It does the job in two halves. It removes the **key** from the database at once, so nobody can see it any more, and hands the
freeing of its memory to a background thread. The same result for every client, and none of the waiting.

One more way to get this wrong: `EXPIRE` with one second looks elegant, but an expired key is freed the way `DEL` does it,
all at once. (Redis can be told to free expired and deleted keys in the background as well, with the settings
`lazyfree-lazy-expire` and `lazyfree-lazy-user-del`. By default both are off.)

**Check yourself:** right after an `UNLINK`, what does `EXISTS` answer for that key? (`0`: the key is gone at once. Only the
memory is freed later.) Stop the test server, you do not need it any more:

```bash run
redis-cli -h localhost -p 7003 SHUTDOWN NOSAVE
```
:::

:::step{type=task task=unlink_culprit title="Your turn: remove the slow key"}
Back to Basket's Redis (plain `redis-cli`). Remove the key behind the other slow entries in its slow log, **without blocking
Redis** while the memory is freed. Leave the 30,000 sessions alone.

Press **Check**: it looks in the slow log and in Redis's statistics for a removal that made everybody wait.

Was it the wrong command, or the wrong key? This loads the chapter's data again. Your files stay as they are:

```bash
basket-data 17
```
:::

:::step{type=try title="After the fix"}
Prove it. Empty the slow log and the statistics, then let the dashboard ask five times:

```bash run
redis-cli SLOWLOG RESET
redis-cli CONFIG RESETSTAT
for i in 1 2 3 4 5; do curl -sS localhost:8000/sessions/active; echo; done
```

```text
OK
OK
{"active":30000}
{"active":30000}
{"active":30000}
{"active":30000}
{"active":30000}
```

The same answers as before. And what did they cost everybody else?

```bash run
redis-cli SLOWLOG LEN
redis-cli INFO commandstats | grep -E "^cmdstat_(keys|scan):"
```

```text
(integer) 0
cmdstat_scan:calls=150,usec=43671,usec_per_call=291.14,rejected_calls=0,failed_calls=0
```

The slow log stayed empty, and `KEYS` does not appear at all. Instead there are 150 small `SCAN` calls, 30 for each
question of the dashboard, and each took 0.3 milliseconds on average. (Yours may be a few more: the walk passes every key
in this Redis, also what earlier chapters left there.) That is a little more work in total, but no client ever waited
longer than one small step. The other culprit is gone, and the sessions are all there:

```bash run
redis-cli EXISTS analytics:raw
redis-cli EXISTS session:s1 session:s15000 session:s30000
```

```text
(integer) 0
(integer) 3
```

Incident over.
:::

:::step{type=concept title="Writing it up"}
A real incident ends with a short write-up, so the same thing never happens again. It is called a **post-mortem**,
and good teams write it without blame: the question is what in the **system** let this happen, not who typed
what. Here is this one, as you would write it:

| Part | What stands there |
|---|---|
| **What happened** | Every few seconds, requests to Redis took several milliseconds longer than usual. |
| **Cause** | Two O(N) commands on the single Redis thread: the dashboard's `KEYS session:*` every few seconds, and a nightly report's `HGETALL` over `analytics:raw`, a hash with 150,000 fields. |
| **How it was found** | `SLOWLOG GET`, confirmed with `HLEN`, `MEMORY USAGE` and `INFO commandstats`. |
| **Fix** | The dashboard counts with `SCAN`; the unused key was removed with `UNLINK`. |
| **So it does not happen again** | Give the dashboard a user of its own that cannot run `KEYS` (the next step does it). Keep collections bounded (trim, TTLs, one key per day). Keep the slow log on (chapter 13) and alert on it. |

Notice what the fix did **not** need: a bigger server, a restart, or a guess. Measure, find, fix, prevent.
:::

:::step{type=try title="Lock the doors: users, passwords, protected mode"}
The dashboard only wants to count sessions. Yet it could do anything it likes to Basket's Redis, because it comes in like
everybody else:

```bash run
redis-cli ACL WHOAMI
redis-cli ACL LIST
```

```text
"default"
1) "user default on nopass sanitize-payload ~* &* +@all"
```

You have been the user `default` all the time: without a password (`nopass`), allowed to touch every key (`~*`) with every
command (`+@all`). (`&*` stands for all pub/sub channels. `sanitize-payload` is a safety check inside Redis that you can leave
alone.) One wrong line in the dashboard, and all carts are gone. An **ACL**, an access control list, says which user may run
which command, on which keys. Make a user for the dashboard:

```bash run
redis-cli ACL SETUSER dashboard on '>only-counting' '~session:*' +scan +ttl
```

```text
OK
```

`on` means that this user may sign in, and `>` stands before the password. `~session:*` names the keys it may use, and `+scan`
and `+ttl` are its only two commands. A new user may do **nothing** until you allow it, so you do not have to think of everything
that is dangerous. Come in as the dashboard, and try three things. (`D` is only a short name for the long beginning of each
command, with the user and the password. `--no-auth-warning` leaves out the reminder that a password in a command line can be
seen by others.)

```bash run
D="redis-cli --user dashboard --pass only-counting --no-auth-warning"
$D TTL session:s1
$D TTL cart:42
$D KEYS session:s1
```

```text
(integer) -1
(error) NOPERM No permissions to access a key
(error) NOPERM User dashboard has no permissions to run the 'keys' command
```

The time of a session, yes. The time of a cart, no: right command, wrong key. And `KEYS` is refused before it runs, so tonight's
incident cannot come back from here. For the really dangerous commands, ask without running them:

```bash run
redis-cli ACL DRYRUN dashboard SCAN 0
redis-cli ACL DRYRUN dashboard FLUSHALL
```

```text
OK
"User dashboard has no permissions to run the 'flushall' command"
```

(`FLUSHALL` deletes everything in Redis.) `redis-cli ACL LOG` lists what was refused, and to whom. An entry you do not expect
there is worth a look. In `app.py` the user stands in the line that makes the client:

```python
r = redis.Redis(host="redis", username="dashboard", password=os.environ["REDIS_PASSWORD"], decode_responses=True)
```

The password comes from outside the code, so that it never lands in Git. (Leave your app as it is here. A user made with
`SETUSER` is forgotten at a restart, like a `CONFIG SET`, and the lab's Redis restarts after a break. A server with a
configuration file keeps its users with `CONFIG REWRITE`.) In a company, the last step is to give `default` a password as well, or
to switch it off. Do not do that here: this course and Check come in through it.

**Who can reach the server at all?** In 2016 the security company Duo counted more than 18,000 Redis servers that stood open to
the whole internet, without a password. On about 13,000 of them it found the traces of an attack. Against this, Redis has a guard
called **protected mode**. A small server of your own shows it:

```bash run
cd /tmp && redis-server --port 7004 --protected-mode yes --save "" --daemonize yes --logfile open.log
sleep 1
redis-cli -h localhost -p 7004 PING
redis-cli -h workspace -p 7004 PING | cut -c1-140
```

```text
PONG
DENIED Redis is running in protected mode because protected mode is enabled and no password is set for the default user. In this mode connec
```

`localhost` is the machine talking to itself. `workspace` is its name on the lab's network, so the second `PING` arrives the way a
stranger's would. (The message goes on for a while, with advice; `cut` keeps its first 140 letters.) With a password, the
stranger is only asked for it:

```bash run
redis-cli -h localhost -p 7004 ACL SETUSER default '>a-long-password'
redis-cli -h workspace -p 7004 PING
redis-cli -h workspace -p 7004 -a a-long-password --no-auth-warning PING
redis-cli -h localhost -p 7004 -a a-long-password --no-auth-warning SHUTDOWN NOSAVE
```

```text
OK
(error) NOAUTH Authentication required.
PONG
```

Protected mode is on by default, with one exception that you should know: the official Docker image switches it off, because in a
container every visitor comes from outside. That is why you had to ask for it above, and why Basket's Redis does without. So with
Docker, the door is your job: publish the port for your own computer only (`-p 127.0.0.1:6379:6379`, as in chapter 2), never for
the whole internet, and set a password.

One thing is still open. Between the app and Redis everything travels in plain text, the password too. Inside one private network
many teams accept that. Beyond it you need **TLS**, the encryption that https uses: "Go deeper" starts an encrypted Redis.
:::

:::step{type=try title="Before you go home: look around once more"}
An incident is the moment when somebody finally looks at a server closely. Use it. Three questions from earlier chapters,
asked of this same Redis:

```bash run
redis-cli TTL session:s1
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET appendonly
```

```text
(integer) -1
1) "maxmemory-policy"
2) "noeviction"
1) "appendonly"
2) "yes"
```

1. **Do the sessions ever end?** (Chapter 3.) `-1` means no timer: these 30,000 sessions stay for ever, and new ones are added
   every day. This is the next incident, already on its way.
2. **What happens when memory is full?** (Chapter 14.) With `noeviction`, Redis refuses every write. (Yours may say
   `volatile-lru` if you have just come from chapter 14. But that policy only removes keys with a timer, and the sessions have
   none.)
3. **Would the sessions survive a crash?** (Chapter 15.) `yes`: the append-only file is on. That one is fine.

What would you tell the team in the morning? Try the repair for the first one on a single session: give `session:s1` a
lifetime of 30 minutes, and look at its timer again. (Nothing checks this. You know how.)
:::

:::step{type=try title="On your own: a hundred boxes of mangoes" file="17-capstone/app.py" line="10-21"}
The incident is over, and the team has one more wish. On Friday at 8 pm, Basket sells the first mangoes of the year: 100 boxes for one
rupee each, one box for each customer. The whole city will press at the same second, and many will press twice. Last year's program sold
113 boxes, to 77 customers.

Build a sale that cannot go wrong. `POST /sale/{customer}` on port 8000 answers `200`, which means yes, or `409`. The packers read the
stream `mango:orders`, with one entry for each box and the field `customer` (chapter 12). This time there is no Check and no TODO.
Everything else is your design. Only let all your keys begin with `mango:`.

| On Friday | What must come out |
|---|---|
| 500 customers press twice each, 50 at the same moment | exactly 100 customers hear yes, and each of them has one order |
| a customer who has a box presses again, even when all are gone | yes again, and still one order |
| everybody else | `409` |
| the app dies in the middle of the rush. It is started again, and everybody presses once more | the same: 100 customers, 100 orders, and nobody with a yes and no order |

This writes a program that plays the 500 customers:

```bash run
cat > /workspace/17-capstone/rush.py <<'END'
"""Friday, 8 pm: 500 customers, 50 at the same moment, and everybody presses twice."""
import random
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import redis


def press(customer):
    try:
        return customer, urlopen(Request(f"http://localhost:8000/sale/{customer}", method="POST"), timeout=30).status
    except HTTPError as e:
        return customer, e.code
    except OSError:
        return customer, "no answer"


with ThreadPoolExecutor(50) as pool:
    answers = list(pool.map(press, [c for c in random.sample(range(1, 501), 500) for _ in range(2)]))
said = [answer for _, answer in answers]
yes = {customer for customer, answer in answers if answer == 200}
orders = [int(entry["customer"]) for _, entry in redis.Redis(host="redis", decode_responses=True).xrange("mango:orders")]
print("answers:", {answer: said.count(answer) for answer in sorted(set(said), key=str)})
print("customers with a yes:", len(yes))
print("orders:", len(orders), "from", len(set(orders)), "customers")
print("a yes, but no order:", len(yes - set(orders)))
END
```

Let them press, in the second terminal:

```bash
cd /workspace/17-capstone && python3 rush.py
```

```text
answers: {200: 200, 409: 800}
customers with a yes: 100
orders: 100 from 100 customers
a yes, but no order: 0
```

Then the worst moment. Start the app without `--reload`, as a single process: `uvicorn app:app --host 0.0.0.0 --port 8000`. In the second
terminal, sweep the old sale away, begin a new one, and kill the app as soon as 30 boxes are sold:

```bash
cd /workspace/17-capstone && redis-cli --scan --pattern 'mango:*' | xargs redis-cli UNLINK
python3 rush.py & until [ "$(redis-cli XLEN mango:orders)" -ge 30 ]; do :; done; pkill -9 -f "uvicorn app:app"; wait
```

Start the app again, and let everybody press once more with `python3 rush.py`. Now the four lines must be the same as above. Do all this
five times, because not every blow hits the worst moment.

| You see | Look here |
|---|---|
| `orders: 113 from 77 customers` | somebody looked first and sold afterwards (chapter 10) |
| `a yes, but no order: 231` | the customer was written down before it was clear that a box is left |
| only after a blow, `a yes, but no order: 1` | the box and its order are two steps, and the app died between them |

Chapters 5, 10 and 12 have the pieces. Take as long as you like, tomorrow too. One way to do it is further down, in "Go deeper: where to
go from here".
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A dashboard must count the keys matching `session:*` every minute, on a Redis that other apps use too. What should it use?
:::
- [ ] `KEYS session:*`, because once a minute is rare enough
- [ ] `DBSIZE`, because it answers at once, however many keys there are
- [x] `SCAN` with `MATCH session:*`, about 1,000 keys at a time
:::explain
`SCAN` walks the keys a little at a time, so other clients are served in between. `KEYS` makes everybody wait, once a
minute just as much as once a second. `DBSIZE` is instant, but it counts every key, not only the sessions. (Better still:
keep a counter or a set of active sessions, so nothing has to be counted at all.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A hash with 5 million fields must go, on a live server. Which is safest?
:::
- [x] `UNLINK` it
- [ ] `DEL` it at night, when few customers are awake
- [ ] `EXPIRE` it in one second, so that Redis removes it by itself
:::explain
`UNLINK` takes the key away at once and frees the memory in the background. `DEL` would hold everybody up while it frees
5 million fields, at night as well. And a key that expires is freed the same way, unless somebody has changed Redis's
default.
:::
:::

:::step{type=design title="Final design review"}
You have run Redis from your first `SET` to a production incident. Show how you would run it.

:::ask{id=monitoring}
Redis is your cache, your session store and your queue. Which numbers would you watch and alert on, and why?
:::

:::ask{id=big_keys}
A product team wants one sorted set holding every event of every customer, forever. What would you tell them, and how would you design it instead?
:::

:::ask{id=not_redis}
Name a kind of data you would not keep only in Redis, and explain why.
:::
:::

:::step{type=deep-dive title="Go deeper: where to go from here"}
**One way to sell a hundred boxes.** Look here after your own try. Yours may look different and be just as good. This goes to the end of
`app.py`, and `HTTPException` into its import, as in chapter 10:

```python
SELL = r.register_script("""
if redis.call('SISMEMBER', KEYS[1], ARGV[1]) == 1 then return 1 end           -- presses again
if redis.call('SCARD', KEYS[1]) >= tonumber(ARGV[2]) then return 0 end        -- sold out
redis.call('SADD', KEYS[1], ARGV[1])
redis.call('XADD', KEYS[2], '*', 'customer', ARGV[1])
return 1
""")


@app.post("/sale/{customer}")
def buy_mangoes(customer: int):
    """One box of mangoes for each customer, 100 boxes in all."""
    if not SELL(keys=["mango:buyers", "mango:orders"], args=[customer, 100]):
        raise HTTPException(status_code=409, detail="Sold out.")
    return {"customer": customer, "box": "yours"}
```

- **Look, sell and write the order: one script.** No other customer comes in between (chapter 10). And when the app dies, the script has
  run to its end or not at all, because it runs inside Redis. In an earlier version of ours, the script sold the box, and Python wrote the
  order afterwards. Rush after rush was right. Then came the blows: after 11 of 22, a customer or two had a yes and no order.
- **The buyers are the counter.** `SCARD` says how many boxes are sold. A second number could one day say something else.
- **First "do you have one?", then "is one left?"** The other way round, a customer with a box hears no at the end of the sale.
- **What else is right.** `WATCH`, `MULTI` and `EXEC` (chapter 10) write both or nothing, too. They need more trips, and whoever is
  disturbed begins again. A lock (chapter 11) around the steps passed all our blows, but only by luck: the gap between the box and the order
  is still there, just harder to hit.
- **What it does not protect from.** If Redis itself dies, the last second of orders can be lost (chapter 15). And in a cluster, both keys
  must be in one slot, with names like `{mango}:buyers` and `{mango}:orders` (chapter 16).

You have covered what most teams use Redis for every day. Some directions for later:

**An encrypted Redis (TLS).** The server needs a certificate, a file that proves who it is, and a key that belongs to it. In a
company both come from the team that runs the network. For a try you can make them yourself, and start a small server that takes
only encrypted connections:

```bash run
cd /tmp && openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj /CN=localhost -days 30 -keyout key.pem -out cert.pem
redis-server --port 0 --tls-port 7006 --tls-cert-file cert.pem --tls-key-file key.pem --tls-auth-clients no --save "" --daemonize yes --logfile tls.log
sleep 1
redis-cli -h localhost -p 7006 PING
redis-cli --tls --cacert cert.pem -h localhost -p 7006 PING
redis-cli --tls --cacert cert.pem -h localhost -p 7006 SHUTDOWN NOSAVE
```

```text
-----
Error: Connection reset by peer
PONG
```

(The `-----` comes from `openssl`.) `--port 0` closes the ordinary door. The first `PING` speaks plain Redis, and the server hangs
up. The second one encrypts, and checks the server against the certificate. In redis-py the same is
`redis.Redis(host=..., port=..., ssl=True, ssl_ca_certs="cert.pem")`. Managed Redis services switch TLS on for you.

**More types and features.** Chapter 5 used JSON documents with a search index. The same server can do more. A **time series**
keeps one number for each moment, and works out averages by itself. Here are three temperatures of the Baner store's cold room,
at midnight, half past twelve and one o'clock, and then the average of each hour:

```bash run
redis-cli TS.ADD temp:baner 0 4.1
redis-cli TS.ADD temp:baner 1800000 4.5
redis-cli TS.ADD temp:baner 3600000 9.2
redis-cli TS.RANGE temp:baner - + AGGREGATION avg 3600000
redis-cli DEL temp:baner
```

```text
(integer) 0
(integer) 1800000
(integer) 3600000
1) 1) (integer) 0
   2) 4.3
2) 1) (integer) 3600000
   2) 9.2
(integer) 1
```

(Times are in milliseconds, and `3600000` is one hour. A real sensor sends `'*'` as the time, which means "now".) 4.3 degrees in
the first hour, 9.2 in the second: somebody has left the door open. A **Bloom filter** answers "have I seen this before?" for
millions of names in very little memory. Its yes is now and then wrong, its no never. Before version 8 all this was a separate
download called Redis Stack.

**Vector search.** Redis can store embeddings (lists of numbers that describe text or images) and find the most
similar ones fast, which is how many AI apps add "search by meaning" and caching of model answers. A cache in front of a
slow, paid AI model is chapters 7 and 8 all over again, with bigger savings.

**Client-side caching.** Redis 6 added a protocol (RESP3 with tracking) that lets apps keep a copy of hot keys in
their own memory, and Redis tells them when a key changes, removing even the round trip.

**Running it yourself versus managed.** Self-hosting means owning upgrades, failover, backups and security.
Managed services do most of that for a fee.
Either way, the questions in this course are the ones you will be asked: what does it save, what does it cost,
what happens when it is full, and what happens when it dies.
:::

:::step{type=recap}
You can now:

- investigate a slow Redis from facts: `SLOWLOG GET`, `INFO commandstats`, `HLEN` and its relatives, `MEMORY USAGE`;
- replace `KEYS` with `SCAN` (`scan_iter` in Python), and explain the trade-off;
- remove a big key without freezing Redis, with `UNLINK`;
- write a blameless post-mortem: what happened, cause, how it was found, fix, and prevention;
- give each app a Redis user of its own with only the commands and keys it needs, and keep strangers out with protected mode, a
  password and TLS.

You have finished Redis in practice: from why a millisecond matters, through caching that pays for itself, to
running Redis in production. Well done.

:::photo{src="/lesson-images/redis/redis-17-notes.webp" alt="Handwritten notes about production is slow: 1. SLOWLOG GET; 2. INFO commandstats; SCAN, never KEYS; UNLINK big keys; measure, find, fix, prevent" ai="true"}
One page of notes for this chapter.
:::
:::
