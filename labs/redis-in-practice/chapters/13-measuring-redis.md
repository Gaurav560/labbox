:::step{type=story title="Is Redis slow, or is something else?"}
Welcome to Part 3, where you look after Redis the way the people who run it in production do.

It is Monday morning. A message arrives in Basket's team chat: "The app was slow last night around 11 pm. Redis
again?" Someone suggests a bigger server. Someone else suggests switching Redis off and on again.

Neither is engineering. The first question is always the same: **what do the measurements say?** Was every
request slow, or a few? Was Redis slow to answer, or was the network slow, or the app? Was it one command that
froze everything for a moment?

Redis comes with excellent tools to answer exactly these questions, and you have already used two of them in
chapter 1. In this chapter you learn the rest: how throughput changes with the way you use Redis, why some
commands are slow by nature, and how to find the culprit afterwards in the **slow log**, which somebody has
switched off.

There is no code to write in this chapter. You work in a terminal with `redis-cli`, and it does not matter in which
folder that terminal is.

:::mission
Find the slowest command behind last night's trouble in the slow log, and switch the slow log back on properly.
:::
:::

:::step{type=concept title="Three things to measure"}
Performance questions about Redis come down to three measurements, and each has its own tool.

| What | The question it answers | Tool |
|---|---|---|
| **Latency** | how long does one request take, there and back? | `redis-cli --latency` (chapter 1) |
| **Throughput** | how many requests a second can Redis serve? | `redis-benchmark` (chapter 1) |
| **Slow commands** | which commands took long, and on which keys? | the **slow log**, `INFO commandstats` |

They are connected by the most important fact of the course: Redis runs **one command at a time**. If one command
takes 5 ms, every client waiting behind it gets an extra 5 ms of latency, and throughput drops while it runs. So a
single slow command shows up in all three measurements at once, which is why finding it matters so much.

Latency also has two parts you must keep apart:

- **Server time**: how long Redis spends on the command itself, usually a microsecond or two.
- **Round trip**: the server time plus the trip over the network both ways (chapter 6).

When "Redis is slow", it is very often the round trips (too many of them, or a slow network), not Redis. The slow
log only measures server time, so it tells you which of the two you are looking at.
:::

:::step{type=try title="Throughput, four ways"}
`redis-benchmark` sends a flood of commands and prints how many of them Redis answered in a second. Its options show
how much the **way** you use Redis changes that number. Run these four tests one after another. They all go to the
same Redis, with one CPU core.

**Test 1: fifty clients at once, tiny values.** This is the default. `-t get` picks the command to test, `-n` is the
number of requests, and `-q` asks for one quiet line:

```bash run
redis-benchmark -t get -n 100000 -q
```

```text
GET: 35001.75 requests per second, p50=0.711 msec
```

**Test 2: only one client** (`-c 1`). It sends one command, waits for the answer, and only then sends the next:

```bash run
redis-benchmark -t get -n 100000 -q -c 1
```

```text
GET: 22639.80 requests per second, p50=0.039 msec
```

Fewer requests per second, although each single one is answered much faster (compare the two `p50` values, 0.711 and 0.039
milliseconds). One client alone spends most of its time waiting for the network, and Redis spends most of its time waiting
for the client. With fifty clients there is always somebody with the next question.

**Test 3: fifty clients that pipeline 16 commands at a time** (`-P 16`, chapter 6):

```bash run
redis-benchmark -t get -n 1000000 -q -P 16
```

```text
GET: 586166.50 requests per second, p50=1.063 msec
```

This is the same Redis on the same computer. Pipelining lets it read and answer 16 commands per network trip, so the
trips no longer eat up the time.

**Test 4: big values**, 100 KB each instead of 3 bytes (`-d 100000`). This test needs a word of care first. The lab's
Redis also writes every change to a log file on disk (chapter 15 explains it), and 20,000 writes of 100 KB would put
2 GB into that file within seconds. That is too much for a server this small: in one of our own runs the operating
system stopped Redis for using too much memory. So this command switches the log off, runs the test, and switches
the log on again:

```bash run
redis-cli CONFIG SET appendonly no; redis-benchmark -t set,get -n 20000 -q -d 100000; redis-cli CONFIG SET appendonly yes
```

```text
OK
SET: 12634.24 requests per second, p50=2.199 msec
GET: 13395.85 requests per second, p50=2.023 msec
OK
```

Every request now moves a hundred thousand bytes, and you can see what that costs. Here are the four runs together:

| How Redis is used | GETs per second, this lab |
|---|---|
| one client, one command at a time | 22,640 |
| 50 clients | 35,002 |
| 50 clients, pipelines of 16 | 586,166 |
| 50 clients, 100 KB values | 13,396 |

Your own numbers will be higher or lower, and they move from run to run with whatever else the computer is doing.
What stays is the picture: pipelines far ahead of everything else, and big values far behind.

The lesson: **how you use Redis matters more than Redis itself.** Many small round trips, or big values, cost far
more than any setting on the server.

One more habit of careful people: tidy up after a test. `redis-benchmark` leaves its test key behind, still 100 KB
big. Delete it:

```bash run
redis-cli DEL key:__rand_int__
```

```text
(integer) 1
```

And never run a benchmark against a Redis that customers are using. It pushes their requests aside, and as you saw, a
heavy one can even stop the server.
:::

:::step{type=concept title="Big O: why some commands are slow by nature"}
Most Redis commands are **O(1)**, said "order one": they take the same short time whether the database holds ten
keys or ten million. `GET`, `SET`, `INCR`, `HGET`, `SADD`, `LPUSH` are all O(1).

Some commands are **O(N)**: their time grows with N, the number of elements they touch. Reading a whole
collection is O(N), and on a big collection that adds up fast. The lab's report key is big. It is a sorted set with
one member for every order of 2025. Open `redis-cli` and ask how many members it has, and how many bytes it takes:

```text
> ZCARD report:2025
(integer) 100000
> MEMORY USAGE report:2025
(integer) 2446478
```

A hundred thousand members in about 2.4 MB. (Redis 8.12 stores big sorted sets in a new, much tighter way. On Redis
7.4 the same key took 10.8 MB.) Asking for all of it at once (`ZRANGE report:2025 0 -1`) makes Redis walk all
100,000 members and build one huge answer, while every other client waits.

Between the two there is **O(log N)**, said "order log N": the time grows, but very slowly. Finding one member among a
thousand takes about 10 steps, and among a million about 20.

| Command | Cost | Careful with |
|---|---|---|
| `GET`, `SET`, `INCR`, `HGET`, `SADD`, `SISMEMBER` | O(1) | big values (this chapter's 100 KB test) |
| `ZADD`, `ZINCRBY`, `ZRANK` | O(log N) | nothing, really |
| `HGETALL`, `SMEMBERS`, `LRANGE 0 -1`, `ZRANGE 0 -1` | O(N) | big collections |
| `KEYS *`, `FLUSHALL` | O(all keys) | any production server |
| `DEL` of a big key | O(N) | big hashes and sets (chapter 17) |

The fix is almost never a bigger server. It is asking for less at a time:

- `ZRANGE report:2025 0 99 REV` for the top 100. `REV` means "from the highest score down"; without it you get the
  **lowest** 100.
- `HSCAN`, `SSCAN` and `ZSCAN` to walk a big collection in small pieces.
- Splitting one giant key into many smaller ones, for example one per day or one per customer.

**Check yourself:** which is slower on a set of a million members, `SISMEMBER` or `SMEMBERS`? (`SMEMBERS`: it
returns all million; `SISMEMBER` checks one.)
:::

:::step{type=example title="Worked example: what INFO commandstats says"}
Redis keeps statistics per command: how many times each one ran, and how long it took **inside the server**. Let us
produce some numbers and read them.

First set all counters back to zero (`CONFIG RESETSTAT`). Then read one price 200 times (`-r 200` repeats a command)
and ask for the ten newest orders of the report once. We do not need to see those answers, so `> /dev/null` throws
them away:

```bash run
redis-cli CONFIG RESETSTAT
redis-cli SET price:rice 60
redis-cli -r 200 GET price:rice > /dev/null
redis-cli ZRANGE report:2025 0 9 REV > /dev/null
```

Now look at the statistics of the two commands. `INFO commandstats` prints a line for every command that ran, and
`grep` keeps the two lines we want:

```bash run
redis-cli INFO commandstats | grep -E "cmdstat_(get|zrange):"
```

```text
cmdstat_zrange:calls=1,usec=4,usec_per_call=4.00,rejected_calls=0,failed_calls=0
cmdstat_get:calls=200,usec=53,usec_per_call=0.26,rejected_calls=0,failed_calls=0
```

Read each line:

1. `calls=200`: `GET` ran 200 times.
2. `usec=53`: in total, Redis spent 53 **microseconds** on them.
3. `usec_per_call=0.26`: a fraction of a microsecond per `GET`. That is pure server time. Everything else your
   app waits for is the trip.
4. `ZRANGE` ran once and took 4 microseconds for ten members.
5. `rejected_calls` and `failed_calls` count commands that were refused before they ran, or that ended in an error.
   Both are 0 here.

Now ask for the **whole** report once, all 100,000 members, and look again:

```bash run
redis-cli ZRANGE report:2025 0 -1 > /dev/null
redis-cli INFO commandstats | grep -E "cmdstat_(get|zrange):"
```

```text
cmdstat_zrange:calls=2,usec=2604,usec_per_call=1302.00,rejected_calls=0,failed_calls=0
cmdstat_get:calls=200,usec=53,usec_per_call=0.26,rejected_calls=0,failed_calls=0
```

`ZRANGE` has now run twice, and the total jumped from 4 to 2,604 microseconds. That one big read cost Redis as much time
as about **10,000 `GET`s**, and while it ran, nobody else was served.

Look at `usec_per_call` too: it says 1302.00, although one call took 4 microseconds and the other thousands. It is an
**average**, and an average of two very different calls hides the truth. To see single calls you need the slow log.
:::

:::step{type=predict title="Guess first"}
:::question
`INFO commandstats` shows `cmdstat_get: ... usec_per_call=0.95`, but your app measures 0.6 ms for every `GET`. Where
do the other 599 microseconds go?
:::
- [ ] Into Redis: `usec_per_call` leaves out the time to find the key
- [ ] Into other commands that Redis ran at the same moment
- [x] Into the trip over the network, and into your app's own Redis library
:::explain
`usec_per_call` is the server's own work, all of it, and Redis never runs two commands at the same moment. A big gap
between that number and what the app sees points at the network or the app. (A command that has to wait behind a slow
one shows up as a rare spike, not as 0.6 ms on every single `GET`.) This is the kind of answer that stops people from
buying a bigger Redis server for nothing.
:::
:::

:::step{type=try title="Read the slow log"}
The **slow log** is a list Redis keeps of every command that took longer than a threshold, with its key, its
arguments and its duration. Here is one entry from another evening in this lab, so you know what to look for:

```text
1) 1) (integer) 4
   2) (integer) 1798059879
   3) (integer) 6337
   4) 1) "HGETALL"
      2) "stats:visits"
   5) "10.88.156.52:44732"
   6) ""
   7) (integer) 2
   8) (integer) 0
```

Each entry has eight parts:

1. a unique **id**, counting up;
2. **when** it ran, in seconds since 1 January 1970 (computers like to count time this way);
3. how long it took, in **microseconds**: the number you care about most. 6337 is about 6.3 ms;
4. the **command and its arguments**: the key is right there;
5. the **client's address**, so you can find which app sent it;
6. the client's **name**, if the app set one (`CLIENT SETNAME`), here empty;
7. how many words the command had: `HGETALL` and its key make 2;
8. how much of the time the processor really worked on it, in microseconds. Redis measures this only for commands of
   10 ms and more, so here it is 0, "not measured". A slow command with a small number here was not heavy: the
   computer was busy with something else.

(Redis servers older than version 8.10 show only the first six.)

Last night Basket's report jobs ran some heavy commands, and the slow log caught them before someone switched it off.
It still holds what it caught. Look at your own:

```bash run
redis-cli SLOWLOG GET
```

You see three entries, one for each report job. Careful: the list is **newest first**, not slowest first. The top
entry is the most recent one, not necessarily the worst. Compare the durations.

Three things to know when a log is longer than this one:

- `SLOWLOG GET` alone shows only the **10** newest entries. `SLOWLOG GET 50` shows fifty, and `SLOWLOG GET -1` all.
- `SLOWLOG LEN` says how many there are.
- The slow log lives only in memory, so it is empty after a restart.

That last point can happen to you here. The lab's servers stop when you have been away for a while, and start again
when you come back. If you see `(empty array)`, or if you want this chapter's data back for any other reason, run
`basket-data 13` in the terminal. It plays last night's jobs again and never touches your files.

:::diagram{name="slow-command"}
One big command has Redis to itself; every quick command behind it waits, and the slow log remembers.
:::
:::

:::step{type=task task=slow_key_found title="Your turn: find the slowest command"}
Using `SLOWLOG GET`, find the entry with the **longest duration** (the third part).

Store what you found in two keys:

- `answer:slow_key`: the key that command worked on;
- `answer:slow_command`: the command's name, without its arguments.

For the entry in the step before, that would be `redis-cli SET answer:slow_key stats:visits` and
`redis-cli SET answer:slow_command HGETALL`. Capitals or small letters both pass for the command's name.

Press **Check**. If it says your key is in the slow log but not the slowest, compare the durations once more:
newest is not slowest.
:::

:::step{type=concept title="Keep the slow log on"}
Why was the slow log switched off? Someone thought it costs performance. It costs almost nothing: Redis only adds
an entry when a command is **already** slow, and keeps a fixed number of them in memory. These are its settings (the
order of the four can differ on your screen):

```text
> CONFIG GET slowlog*
1) "slowlog-log-slower-than"
2) "-1"
3) "slowlog-max-len"
4) "128"
5) "slowlog-entry-max-string-len"
6) "128"
7) "slowlog-entry-max-argc"
8) "32"
```

- `slowlog-log-slower-than` is the threshold, in **microseconds**: 1 ms is 1,000 of them. Any command slower than
  this is logged. A **negative** number switches logging off, which is what happened here. `0` logs **every**
  command, which floods the log and hides the slow ones.
- `slowlog-max-len` is how many entries to keep. The default, 128, is small: one bad minute with many slow
  commands pushes out the evidence before anyone looks. Production teams keep 1,000 or more.
- `slowlog-entry-max-argc` and `slowlog-entry-max-string-len` keep single entries small: of a very long command, Redis
  stores 32 words, and of each word 128 characters. You can leave these two alone.

You change a setting while Redis runs with `CONFIG SET`, its name and the new value. For example,
`CONFIG SET slowlog-max-len 256` would keep twice as many entries as now.

One thing to remember about `CONFIG SET`: it changes the running server only. After a restart Redis is back to what its
start command and its config file say. On a real server you therefore also write the setting into the config file,
and chapter 15 shows how.

Two more commands complete the toolkit: `SLOWLOG LEN` counts the entries, and `SLOWLOG RESET` empties the log, for
example after you have dealt with an incident and want a clean start.
:::

:::step{type=task task=slowlog_config title="Your turn: switch the slow log back on"}
Turn the slow log back on, the way a production team would:

1. Log every command slower than **10 ms**. That is also what Redis does by default. Careful with the unit.
2. Keep at least the last **1,000** entries.

Look at both with `CONFIG GET slowlog*`, then press **Check**.

The usual slip: thinking the unit is milliseconds, and setting the threshold to `10`. That would log every command
slower than 10 **microseconds**, and on a busy server a great many ordinary commands are. If you do it, Check tells
you what your number means.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`slowlog-log-slower-than` is set to `10000`. Which command gets logged?
:::
- [ ] One that took 10,000 nanoseconds
- [x] One that took 12 ms
- [ ] One that took 5 ms
:::explain
The threshold is in microseconds: 10,000 µs is 10 ms. Only commands slower than that are logged, so 12 ms is in
and 5 ms is not. (10,000 nanoseconds are only 10 microseconds, a thousandth of the threshold.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A dashboard calls `HGETALL stats:all` every second, on a hash that has grown to 500,000 fields. What is the best fix?
:::
- [x] Read only the fields the dashboard needs, with `HMGET`
- [ ] Give Redis a server with a faster processor
- [ ] Put the `HGETALL` into a Lua script, so it runs as one step
:::explain
`HGETALL` is O(N), so its cost grows with the hash. `HMGET` with ten field names instead of all 500,000 is 50,000 times
less work, and splitting the hash into smaller ones helps too. A faster processor buys a little. A script (chapter 10)
would still be one long command, freezing everyone just the same.
:::
:::

:::step{type=deep-dive title="Go deeper: the latency monitor, hot keys, and measuring from the outside"}
**The latency monitor.** Besides the slow log, Redis can record **latency events**: moments when something inside
it (a slow command, a fork for a snapshot, an expiry cycle) took longer than a threshold. Turn it on with
`CONFIG SET latency-monitor-threshold 100` (milliseconds this time), then `LATENCY LATEST` lists recent spikes, and
`LATENCY DOCTOR` writes a plain-English report with advice.

**Latency over time.** `redis-cli --latency-history -i 15` prints one latency summary every 15 seconds, so you can
watch it change during a deploy or a traffic peak. `redis-cli --intrinsic-latency 30`, run on the Redis machine
itself, measures how much the machine (not Redis) delays programs, which reveals noisy neighbours on shared cloud
servers.

**Measure from the app, too.** The slow log sees server time only. Client libraries and metrics systems measure
what your app really waits for, per command, as p50, p95 and p99. A spike there with nothing in the slow log means
the network, the app, or too many round trips.

**Big keys and hot keys.** `redis-cli --bigkeys` scans the database (with `SCAN`, safely) and reports the biggest
key of each type, and `--memkeys` reports the keys using the most memory. A **hot key** is one that everybody uses:
it can be small and still keep the whole server busy. Since version 8.6, Redis can watch for them itself.
`HOTKEYS START METRICS 2 CPU NET COUNT 10` starts it, `HOTKEYS GET` lists the ten keys that cost the most processor
time and the ten that moved the most bytes, and `HOTKEYS STOP` ends it. One giant key, or one key used by everyone, is
behind many production incidents.

**Threads.** Since Redis 6, `io-threads` lets extra threads read and write network data, which helps a busy
server with many connections. Commands still run one at a time on the main thread, so a slow command still
blocks everyone.
:::

:::step{type=recap}
You can now:

- tell latency, throughput and slow commands apart, and server time from round trips;
- show with `redis-benchmark` how clients, pipelines and value sizes change throughput;
- explain O(1), O(log N) and O(N), and read `INFO commandstats` to see what each command costs inside Redis;
- read the slow log correctly (newest first, durations in microseconds), and configure it for production.

Next, chapter 14: what happens when Redis runs out of memory, live.

:::photo{src="/lesson-images/redis/redis-13-notes.webp" alt="Handwritten notes about measuring redis: latency, throughput, slow commands; pipelines: 10x the throughput; O(1) fast, O(N) careful; SLOWLOG GET: newest first; threshold in microseconds" ai="true"}
One page of notes for this chapter.
:::
:::
