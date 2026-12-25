:::step{type=story title="Why does a page take two seconds?"}
Open almost any shopping app and count. Before the first screen appears, the app has asked its servers dozens of
questions: what is in stock, what does it cost, who is this customer, what is in their cart, which offers apply.
Every question is a little wait. Add the waits up, and that is how long the screen stays blank.

In this course you will build the backend of **Basket**, a 10-minute grocery delivery app in Pune with two dark
stores (small warehouses that only pack orders), one in Kothrud and one in Baner. Basket has a problem you can
measure today: every price comes from a **catalogue service** that is always right but takes 1.5 seconds to
answer, and the partner who runs it bills Basket Rs 0.10 for every question.

A home page that asks for ten prices, one after another, waits fifteen seconds. Nobody waits fifteen seconds for
groceries.

This chapter is about **why** a tool called **Redis** exists at all: where the time goes inside a computer, what
people did before Redis, and what a millisecond is worth in money. By the end you will have measured your own
Redis server with the same tools the people who run Redis at big companies use.

:::mission
Measure one round trip to Redis, and how many requests a second it can serve.
:::
:::

:::step{type=try title="Ask the same question two ways" file="01-why-redis/compare.py" line="12-23"}
Let's start with something you can see. Look at `compare.py`, on the right. It asks for the price of rice in two
ways:

1. Three times from the slow catalogue service (the part under the comment `The slow way`).
2. A thousand times from **Redis** (the part under `The fast way`), after storing the price there once.

You do not need to read every line yet. Open a terminal, go into the chapter's folder, and run it:

```bash run
cd /workspace/01-why-redis && python3 compare.py
```

(`cd /workspace/01-why-redis` moves the terminal into this chapter's folder; `&&` means "then, if that worked"; `python3
compare.py` runs the program.) It takes about five seconds, almost all of it spent waiting for the catalogue. Here
is what it printed in this lab:

```text
catalogue service:   1501.6 ms per answer
redis:                0.069 ms per answer
Redis answered about 21,750 times faster.
```

Your numbers will be different, and that is fine. The catalogue's 1.5 seconds never change, but the Redis time moves
from run to run with whatever else the computer is doing: another run gave `0.049 ms` and `30,748 times`. The shape is the
point. One way takes a second and a half, the other **about 69 millionths of a second**. Same question, same
answer, and a difference of tens of thousands of times.

How did the program time them? `time.perf_counter()` reads a precise clock. The program reads it before and after
each batch, takes the difference, and divides by the number of questions (3 for the catalogue, 1,000 for Redis) to
get the time of **one** answer. Asking Redis a thousand times makes the measurement steadier, because one answer
alone is too quick to time well.

How can two answers to the same question be so far apart? The catalogue in this lab is slow on purpose: `lookup_price()` in
`catalogue.py` simply sleeps for 1.5 seconds before it answers. It stands in for a real slow system. But real systems are slow
for real reasons, and the next step shows where the time goes.
:::

:::step{type=concept title="Where the time goes: the latency ladder"}
**Latency** is the time between asking and getting an answer. A computer can fetch data from many places, and
each place is much slower than the one before it, like rungs on a ladder.

Here are the classic numbers. Most of them come from a list that Google engineer **Jeff Dean** showed in a talk in
2009, and programmers have passed it around ever since; the SSD line was added a few years later. They are rounded,
and today's hardware is faster on some rungs, but the gaps between the rungs are what matters. The last column makes
them human: pretend that reading memory took one second, and scale everything else by the same amount.

| Where the data is | Real time | If a memory read took 1 second |
|---|---|---|
| The CPU's own cache | 0.5 ns | 5 milliseconds, too short to notice |
| Main memory (RAM) | 100 ns | 1 second |
| A random read from an SSD | 150 µs | 25 minutes |
| A round trip to another server in the same data centre | 500 µs | 1 hour and 23 minutes |
| A seek on a spinning hard disk | 10 ms | 28 hours |
| A packet from California to the Netherlands and back | 150 ms | 17 days |

(1 ms, a millisecond, is a thousandth of a second. 1 µs, a microsecond, is a millionth. 1 ns, a nanosecond, is a
billionth.)

How long is a nanosecond? Grace Hopper, one of the pioneers of programming, used to hand out pieces of wire about 30 cm long: the distance light travels in one nanosecond, so people could hold one in their hands. These two wires were hers.

:::photo{src="/lesson-images/redis/hopper-nanoseconds.webp" alt="Two thin wires lying on a white cloth, one with a small label, used by Grace Hopper to show the length of a nanosecond" credit="Naval History and Heritage Command" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:90-115-AG,_AH,_Wire_Nanosecond_(15864510468).jpg"}
Grace Hopper's nanosecond wires, now in the US Navy's collection.
:::

Read the middle of the table again. Data in **memory** comes back in 1 "second". The same data on a **disk** takes
anything from 25 minutes to more than a day. That is why a database that has to go to its disk is so much slower than
a program that keeps everything in memory. (A good database keeps the data it uses most in memory too. It still has
more work to do for every question, as you will see later in this chapter.)

:::diagram{name="latency-ladder"}
The biggest jump on the ladder is the one from memory to a disk: about 1,500 times for an SSD, 100,000 times for a
spinning disk.
:::

A real request also climbs this ladder more than once. Basket's home page asks a database, which reads from disk,
then asks the catalogue service, which asks its own database. The waits add up.

**Check yourself:** a program reads one value from RAM, and another reads it from an SSD. Roughly how many times
longer does the second one wait? (About 1,500 times: 100 ns against 150 µs.)
:::

:::step{type=history title="The story of Redis"}
Redis was built by one programmer to rescue his own slow website, and became the fast memory behind a large part
of the internet.

:::before{title="Before Redis"}
In the 2000s a web app kept almost everything in a **relational database** such as MySQL, on disk. Every page view
meant queries, and busy sites drowned their databases. The common fix was **memcached**, written by Brad
Fitzpatrick in 2003 for his website LiveJournal: a big shared dictionary in memory, placed in front of the
database. It was fast, but it stored only plain values and forgot everything when it restarted. It could add to a
number, but it could not keep a queue, rank or sort anything for you. Anything smarter meant another trip to the
database.
:::

This is Brad Fitzpatrick, who wrote memcached for LiveJournal. It went on to run in front of the databases of Facebook, Wikipedia and many other big sites, and it is still widely used today.

:::photo{src="/lesson-images/redis/brad-fitzpatrick.webp" alt="Brad Fitzpatrick smiling, in a dark leather jacket, against a black background" credit="Anton Nosik" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Brad_Fitzpatrick_by_Anton_Nossik_cropped.jpg"}
Brad Fitzpatrick, the creator of memcached.
:::

A few years later **Salvatore Sanfilippo**, an Italian programmer known online as **antirez**, was building **LLOOGG**,
a real-time web log analyser for his startup in Sicily. It had to record every page view of every website it
watched, and show the latest ones instantly. MySQL could not keep up with that many small writes. So he wrote his
own server that kept the data in memory, first as a small prototype in the Tcl language, then in C. He called it
**Redis**, short for **RE**mote **DI**ctionary **S**erver, and released it as open source in February 2009.

:::photo{src="/lesson-images/redis/salvatore-sanfilippo.webp" alt="Salvatore Sanfilippo, with curly hair, glasses and a checked shirt, speaking on a stage" credit="dotconferences" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Salvatore_Sanfilippo.png"}
Salvatore Sanfilippo, known as antirez, the creator of Redis.
:::

:::solved
**A data structure server.** Redis keeps not just text but **lists, hashes, sets, sorted sets, counters and
streams** in memory, with commands that change them in a single step: add to a list, count up, rank by score.
It answers in well under a millisecond, and it can also save everything to disk. A counter, a queue, a
leaderboard or a login session became one command each, with no database trip at all.
:::

:::timeline
- **2009** Salvatore Sanfilippo releases Redis as open source. In 2010 VMware hires him to work on it full time.
- **2015** Redis 3.0 adds Redis Cluster: one dataset spread across many servers. Redis Labs (now Redis Ltd) becomes its sponsor.
- **2018** Redis 5 adds streams, the log-shaped type you will use in chapter 12.
- **2020** Sanfilippo steps down as maintainer. **2024**: a licence change, the Linux Foundation forks the last open version as **Valkey**, and in December Sanfilippo returns.
- **2025** Redis 8 adds an open-source licence option again (the AGPL).
- **2026** Redis 8.12, the version in this lab, comes out in November.
:::

Today Redis is developed by **Redis Ltd** together with a large open-source community. Valkey, the Linux
Foundation's fork, began from Redis 7.2 and speaks the same commands for almost everything in this course, so what you
learn here works on both. Where a lesson mentions a command that only newer versions of Redis have, it says so. (This
lab runs Redis 8.12.)

:::usedby{title="Used for"}
- Caching
- Logins and sessions
- Rate limiting
- Leaderboards
- Queues and background jobs
- Real-time analytics
:::

:::usedby{title="Used at"}
- Twitter
- GitHub
- Stack Overflow
- Instagram
- Pinterest
- Craigslist
:::

:::funfact
The very first version of Redis was a few hundred lines of **Tcl**, a scripting language, written to prove the
idea before Sanfilippo rewrote it in C. Its single-threaded design, one command at a time, comes from those first
days and is still why Redis behaves so predictably. You will see exactly what that means in chapter 2.
:::
:::

:::step{type=concept title="What a millisecond is worth"}
Is it worth all this effort to save a second here and a millisecond there? The companies that measured it say
yes, loudly.

**Google, 2006.** Google tried showing 30 search results instead of 10. The bigger page took 0.9 seconds to build
instead of 0.4. In the group that saw it, traffic and revenue dropped by **20%**. Marissa Mayer, then a Google vice
president, blamed the extra half second.

You may object: the slow page was also a different page, so was it really the waiting? Google asked the same question
and tested the delay **alone**, with nothing else changed. It published the result in 2009: with 0.4 seconds of extra
delay people searched about **0.6% less**, and even 0.1 seconds cost 0.2%. That sounds small, but Google answers billions
of searches a day.

**Amazon.** Greg Linden, who built Amazon's early recommendation system, wrote that Amazon tested slowing pages
down in steps of 100 milliseconds and found that "even very small delays would result in substantial and costly
drops in revenue."

**Stack Overflow, 2016.** Stack Overflow publishes its architecture. On one day in February 2016 it reported:

| | How many that day | Total time spent |
|---|---|---|
| Redis hits | 5,831,683,114 | 2.8 hours |
| SQL database queries | 504,816,843 | 168 hours |

Read that slowly. Redis answered **eleven times more questions** than the database, in **sixty times less time**.
All of its sites shared **two** Redis servers (one main, one copy), and each used **under 2% of its CPU**. Every
cached answer among those 5.8 billion was a question the database did not have to answer.

That is the main job of Redis in this course. A **cache** is a fast place for copies of answers that are slow to get.
The app asks the cache first, and goes to the slow place only when the answer is not there.

Now Basket. Suppose the app shows **a million prices a day**. Without Redis, every one is a catalogue call:
1.5 seconds of waiting and Rs 0.10 each. With Redis in front, only the **misses** (the first time a price is asked,
or after it expires) reach the catalogue. The share of reads that Redis answers is called the **hit rate**:

| Hit rate | Catalogue calls a day | Cost a day | Waiting a day |
|---|---|---|---|
| 0% (no cache) | 1,000,000 | Rs 100,000 | 417 hours |
| 90% | 100,000 | Rs 10,000 | 42 hours |
| 99% | 10,000 | Rs 1,000 | 4 hours |

Over a month of 30 days, no cache costs **Rs 30 lakh** (3 million) and a 99% cache **Rs 30,000**. Basket's catalogue
price is made up for this course, but the shape is real everywhere: a database or a paid API costs money for every
question, servers cost money for every extra question per second they must handle, and a cache turns most
questions into almost free ones. In chapter 8 your own app will count its hits and report what it saved.

:::diagram{name="hit-rate-savings"}
Every hit is a slow, paid call that never happens.
:::
:::

:::step{type=predict title="Guess first"}
:::question
Basket's cache answers 90% of price reads. A teammate tunes it until it answers 99%. How many calls still
reach the catalogue, compared with before?
:::
- [x] A tenth of the calls
- [ ] About 9% fewer calls, because 99 is only 9 more than 90
- [ ] About as many, because almost everything came from the cache already
:::explain
What reaches the catalogue are the **misses**. At 90%, 10 reads in 100 miss; at 99%, only 1 does. The hit rate
moved by 9 points, but the load on the slow system fell by **ten times**. That is why teams fight for the last
few percent of hit rate.
:::
:::

:::step{type=try title="Measure one round trip yourself"}
Enough of other people's numbers. Let's measure yours.

`redis-cli` is the terminal program for talking to Redis; in this lab it is already pointed at the Redis server
next to you. With `--latency` it sends a tiny `PING` over and over, measures how long each answer takes, and
keeps a running summary:

```bash run
redis-cli --latency
```

The line updates as it counts. After a few seconds, press **Ctrl+C** to stop it. Here is the last line it showed
in this lab:

```text
min: 0.087, max: 1.720, avg: 0.190 (578 samples)
```

- **samples**: how many pings it sent, 578 here.
- **min** and **max**: the fastest and the slowest answer, in milliseconds.
- **avg**: the average, in milliseconds: **0.19 ms**, or 190 microseconds.

That avg is a full **round trip**: the question travels from your terminal to the Redis server over the lab's
network, Redis answers, and the answer travels back. Almost all of it is the trip, not the work: Redis spends only a
microsecond or two on a `PING`.

Why is this number bigger than the one `compare.py` printed? `redis-cli --latency` rests 10 milliseconds after every
ping. In that pause both programs go to sleep, and waking them up again takes time too. `compare.py` asked its
thousand questions without a pause, so nobody fell asleep. Both numbers are honest; they measure a quiet moment and a
busy one.

Compare the avg with the catalogue's 1.5 seconds. Your round trip to Redis is roughly **8,000** times shorter.
:::

:::step{type=task task=measure_latency title="Your turn: record your round trip"}
Record your own measurement in Redis, so you can compare it later in the course:

1. Run `redis-cli --latency` for a few seconds and stop it with **Ctrl+C**.
2. Store the **avg** it printed under the key `bench:latency_ms`, as just the number. If your line ended in
   `avg: 0.21`, the command is `redis-cli SET bench:latency_ms 0.21`.

`SET` stores a value under a name; chapter 2 explains it properly. Press **Check**. It measures the trip itself, in the
same way, and compares.

The usual slip: typing the unit too, `SET bench:latency_ms "0.21 ms"`. Redis stores it happily (to Redis it is just
text), but it is no longer a number, and Check asks for the number alone.
:::

:::step{type=example title="Worked example: reading redis-benchmark"}
A round trip tells you how **quick** one answer is. The other big question is how **many** answers a second one
Redis can give. For that, Redis comes with a load generator called `redis-benchmark`. It opens 50 connections at
once and fires a flood of commands, then reports the rate.

Here is a run that sends 100,000 `SET` commands and 100,000 `GET` commands (`-t` picks the tests, `-n` the number
of requests, `-q` asks for one quiet line per test):

```bash run
redis-benchmark -t get,set -n 100000 -q
```

```text
SET: 35473.57 requests per second, p50=0.751 msec
GET: 62774.64 requests per second, p50=0.391 msec
```

Read it piece by piece:

1. **SET: 35473.57 requests per second**: about **35,000 writes a second**, from one Redis using one CPU core.
2. **GET: 62774.64**: about **63,000 reads a second**.
3. **p50=0.391 msec**: the **median** latency. Half of the requests were answered within 0.391 ms, half took
   longer. (p50 means "50th percentile". Teams also watch p99, the time that 99% of requests beat, because the
   slow few are what customers complain about.)

With `--csv` instead of `-q`, `redis-benchmark` prints more columns, and there you can see p99 and the slowest
request of all:

```bash run
redis-benchmark -t get,set -n 100000 --csv
```

```text
"test","rps","avg_latency_ms","min_latency_ms","p50_latency_ms","p95_latency_ms","p99_latency_ms","max_latency_ms"
"SET","37979.49","0.992","0.128","0.839","1.743","3.575","29.007"
"GET","39793.07","0.771","0.048","0.679","1.327","2.335","4.455"
```

For `SET`, the median here was 0.839 ms, 99% of the requests were done within 3.575 ms, and the single slowest one
took 29.007 ms, about 35 times the median. A few slow requests hide behind every fast average.

So one Redis serves tens of thousands of requests a second or more on a single CPU core. A database answering the same
small lookups has far more work to do for each one: parse the SQL, plan the query, take locks, and read pages that may
be on disk. It sits behind a network just like Redis, so it pays for the trip **and** for this work. That is why it
serves far fewer of them per core, and why teams put Redis in front of it for the questions that are asked again and
again.

One warning that every benchmark deserves: these numbers are for tiny values on a lab machine. They show
what Redis **can** do, not what your app will see with big values, slow networks and busy neighbours. Measure
your own system before you promise anything.
:::

:::step{type=task task=measure_redis title="Your turn: measure your Redis"}
Run the benchmark yourself and keep the result:

1. Run `redis-benchmark -t get,set -n 100000 -q` (it takes a few seconds).
2. Store the two numbers it printed under `bench:get_per_sec` and `bench:set_per_sec`. For the run in the step before,
   the first one would be `redis-cli SET bench:get_per_sec 62774`. (The output names `SET` first, so take care that the two do
   not change places.) Use your own numbers: Check knows ours.

Press **Check**. It tells you how many requests a day your number adds up to. (A day has 86,400 seconds, so 100,000 a
second is already 8.6 billion a day.)

The usual slip: copying the number with a thousands separator, `62,774`. To Redis that is text with a comma in it,
and Check asks for a plain number. Leave out the comma; the decimals may stay or go.

The benchmark leaves one small test key behind. Tidy up after it:

```bash run
redis-cli DEL key:__rand_int__
```
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A database keeps its data on disk; Redis keeps its data in memory. Using the latency ladder, why does that make
such a big difference?
:::
- [ ] Memory is cheaper than disk, so a server can hold far more of it
- [ ] A disk can only be read by one program at a time, and the others must wait
- [x] A memory read takes about 100 ns, a disk read from 150 µs up to 10 ms: more than a thousand times longer
:::explain
A disk read costs between 1,500 and 100,000 memory reads. Data in memory skips those slow rungs of the ladder
entirely. (Memory is actually **more** expensive than disk per gigabyte, which is why chapter 14 is about
fitting Redis into a memory budget.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`redis-cli --latency` shows `avg: 0.08`. What does that number measure?
:::
- [ ] How long Redis itself works on one command
- [x] The whole round trip: question, work and answer, with the network in between
- [ ] How many commands Redis can run in a millisecond
:::explain
The average, 0.08 milliseconds, is for the whole trip: the question there and the answer back. Redis itself needs only
a microsecond or two for a `PING`. The rest of those 80 microseconds goes into the trip, and into waking up the programs
that wait at both ends. That is why chapter 6 is about sending many commands in **one** trip.
:::
:::

:::step{type=deep-dive title="Go deeper: why Redis is so fast, and when it is the wrong tool"}
Four design choices explain most of Redis's speed, and you will meet each of them again in this course.

**Memory, not disk.** Every read and write works on RAM. The disk is used only in the background, for saving
copies (chapter 15).

Inside a spinning hard disk, a head on an arm swings across the platters to find the data: that movement is where a seek's 10 milliseconds go. Memory has no moving parts at all.

:::photo{src="/lesson-images/redis/open-hard-drive.webp" alt="An opened hard disk drive showing the shiny round platter and the read and write arm resting over it" credit="Zzubnik" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Open_hard-drive.jpg"}
An open hard disk: the platter, and the arm that must move to every read.
:::

**One command at a time.** Redis runs commands on a single main thread, one after another. There are no locks to
take and no threads to coordinate, so there is very little work besides the command itself. The flip side: one slow command
delays everyone behind it, which is the whole story of chapter 17.

**Efficient waiting.** One thread can serve thousands of connections because Redis asks the operating system
"which connections have something to read?" (`epoll` on Linux) instead of keeping a thread per client. The lab's
Redis says so itself: `redis-cli INFO server` shows `multiplexing_api:epoll`. Since Redis 6, extra threads can help
with reading and writing network data, while the commands still run one at a time. They are off unless you turn them
on: the lab's Redis shows `io-threads` set to `1`.

**Simple data structures with known costs.** Most commands touch one key and take the same time however big the
database is. Programmers write this **O(1)** ("order one": constant time, whatever the size). A command whose time
grows with the number of items, like reading a whole list, is written O(N). Small values are stored in compact
encodings, so memory goes further.

**When Redis is the wrong tool.** Redis is not a replacement for your main database. Memory is expensive, so huge
datasets cost a lot to keep in Redis. It has no SQL and no joins. (Since version 8 it can search inside your hashes and
JSON documents, once you have created an index for them, but all of it must still fit in memory.) And although it can
save to disk, its default settings only take a snapshot now and then: a crash can cost the last minutes of writes, on a
quiet server up to an hour. With the append-only file switched on, as in this lab, it is about one second (chapter 15
shows the trade-off). The usual design: the database is the **source of truth**, and Redis sits in front of it for
everything that must be fast, temporary or counted.
:::

:::step{type=recap}
You can now:

- explain the latency ladder, and why memory answers more than a thousand times faster than an SSD;
- tell the story of Redis: memcached before it, antirez and LLOOGG, a data structure server;
- work out what a cache saves from its hit rate, in calls, time and money;
- measure a round trip with `redis-cli --latency`, and throughput with `redis-benchmark`.

Next, chapter 2: your first keys, and what "one command at a time" really means.

:::photo{src="/lesson-images/redis/redis-01-notes.webp" alt="Handwritten notes about why redis?: memory: 100 ns, disk seek: 10 ms; memcached (2003) came first; Redis = a data structure server; hit rate 90% to 99% = 10x less load; measure: --latency, redis-benchmark" ai="true"}
One page of notes for this chapter.
:::
:::
