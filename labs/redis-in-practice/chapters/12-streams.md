:::step{type=story title="Where did order o2 go?"}
When a customer places an order, several things must happen: the store packs it, a rider is assigned, the
customer gets a text. Basket's first design used chapter 4's list as a queue: the app pushes the order, a packing
worker (a small program that waits for orders and prints them for the packing team) pops it.

It worked for months. Then one day a packing worker crashed, right after popping order o2 and before packing it.
The order had already left the list. Nobody else could see it. The customer waited, and waited.

That is the weakness of a list queue: once a worker takes a job, the job exists **only** in that worker. If the
worker dies, the job dies with it. For orders and payments, that is not acceptable.

Redis has a type built for exactly this: the **stream**. It keeps every entry, remembers which worker is busy with
which one, and lets another worker take over when one disappears.

:::mission
Put orders on a stream, share them out to a packing team that acknowledges its work, and rescue payments a
crashed worker left behind.
:::
:::

:::step{type=concept title="A stream is a log that remembers"}
A **stream** is an **append-only log**: entries are only ever added at the end, and each one gets an **ID** from
Redis. An entry holds a few field and value pairs, like a small hash. Stream commands start with **X**.

Stock exchanges had streams long before computers. A stock ticker like this one, built by Thomas Edison around 1870, printed every trade onto a paper tape as it happened: an append-only record, in order, that any broker could read without taking anything away.

:::photo{src="/lesson-images/redis/edison-ticker.webp" alt="A brass and black stock ticker machine under glass, with a roll of paper tape beside its printing wheel" credit="H. Zimmer" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Edison_Stock_Telegraph_Ticker.jpg"}
Edison's stock telegraph ticker.
:::

Open `redis-cli` in the terminal and make a small stream of Basket's deliveries (`>` is the prompt, shortened):

```text
> XADD deliveries:stream '*' rider r7 parcel p1
"1798061891711-0"
> XADD deliveries:stream '*' rider r9 parcel p2
"1798061893313-0"
```

`XADD` takes the stream's key, the ID, and then the fields with their values. `'*'` means "Redis, choose the ID". The ID
it chose is two numbers: the time in **milliseconds since 1970** when the entry was added (1798061891711 is
23 December 2026, 21:38 UTC), and a sequence number for entries added in the same millisecond. IDs only ever grow, so they
also give you the order. Yours show your own time.

(Why the quotes? In the normal shell a bare `*` means "the names of all files here", and the shell would put those into
the command. At the `>` prompt you may leave the quotes out, but with them the same line works in both places.)

Unlike `RPOP` on a list, **reading a stream does not remove anything**:

```text
> XRANGE deliveries:stream - +
1) 1) "1798061891711-0"
   2) 1) "rider"
      2) "r7"
      3) "parcel"
      4) "p1"
2) 1) "1798061893313-0"
   2) 1) "rider"
      2) "r9"
      3) "parcel"
      4) "p2"
> XLEN deliveries:stream
(integer) 2
```

`XRANGE key - +` reads from the very first ID (`-`) to the last (`+`). Each entry shows its ID, then its fields.
`XLEN` counts the entries, and it will still say `2` after any number of reads.

So the log is a permanent record: what happened, in what order.

Redis has an older way to send messages, and it does the opposite: **pub/sub**, short for "publish and subscribe". One
program sends a message to a **channel**, which is only a name, and every program that listens there gets it at once. Send one
while nobody listens:

```bash run
redis-cli PUBLISH news 'Mangoes are back'
```

```text
(integer) 0
```

The answer is the number of listeners who received it. Now open a **second terminal** (the + button) and listen there:

```bash run
redis-cli SUBSCRIBE news
```

```text
1) "subscribe"
2) "news"
3) (integer) 1
```

It waits for messages. Go back to the first terminal and send another one:

```bash run
redis-cli PUBLISH news 'Eggs are back'
```

```text
(integer) 1
```

One listener, and in the second terminal the message is there in the same moment:

```text
1) "message"
2) "news"
3) "Eggs are back"
```

But the mangoes never arrive. They were sent when nobody was listening, and Redis keeps nothing. (End the listening with
**Ctrl+C**.) So pub/sub is for things that only matter now, to whoever is there now: "the price list has changed, load it
again". A stream entry waits until someone reads it.

**Check yourself:** you read a stream with `XRANGE` ten times. How many entries are left? (All of them.)
:::

:::step{type=example title="Worked example: deliveries on a stream"}
A screen that shows Basket's deliveries needs only the simplest way to read. `XREAD` reads entries **after** a given ID.
`0` means "from the beginning", and `COUNT 10` means "at most ten":

```text
> XREAD COUNT 10 STREAMS deliveries:stream 0
1) 1) "deliveries:stream"
   2) 1) 1) "1798061891711-0"
         2) 1) "rider"
            2) "r7"
            3) "parcel"
            4) "p1"
      2) 1) "1798061893313-0"
         2) 1) "rider"
            2) "r9"
            3) "parcel"
            4) "p2"
```

The answer names the stream first (one `XREAD` may ask several streams at once), then lists its entries. The screen
remembers the last ID it saw, and next time it asks only for what came after that one. Ask with your second entry's ID,
and there is nothing new:

```text
> XREAD COUNT 10 STREAMS deliveries:stream 1798061893313-0
(nil)
```

`(nil)` means "nothing". With `BLOCK 5000` added (`XREAD BLOCK 5000 STREAMS ...`), `XREAD` waits up to five seconds for
a new entry instead of answering empty at once, just like `BRPOP` in chapter 4.

1. `XADD` appends; Redis picks an ID that tells time and order.
2. `XRANGE` and `XREAD` read without removing; any number of readers can read the same entries.
3. A reader keeps track of its own position by remembering the last ID it has seen.

That is enough for a screen that shows deliveries. For a **team of workers sharing the work**, where each order
must be packed by exactly one of them and nothing may be lost, you need one more idea.
:::

:::step{type=predict title="Guess first"}
:::question
A list queue and a stream both hold order o2. A worker takes o2 from the list with `RPOP`, another one reads it from the
stream, and both crash before the order is packed. Where is o2 now?
:::
- [x] Gone from the list, still in the stream
- [ ] Back in the list, because the worker never confirmed it
- [ ] Gone from both, because each worker had already taken it
:::explain
`RPOP` hands over the entry and removes it in the same step, so only the dead worker ever had it, and Redis waits for no
confirmation. Reading a stream removes nothing: o2 is still in the log. What is missing now is somebody who notices that
nobody finished it, and that is the next step's topic.
:::
:::

:::step{type=task task=orders_stream title="Your turn: orders on a stream"}
Put Basket's first three orders of the day on a stream called `orders:stream`, in this order, each with two
fields, `order` and `item`:

| order | item |
|---|---|
| `o1` | `rice` |
| `o2` | `dal` |
| `o3` | `mangoes` |

Let Redis choose the IDs, and use one command per order. `XRANGE orders:stream - +` should then show all three, oldest
first. Press **Check**.

A stream keeps the order you add things in, and an entry can never be changed. So if one went in wrong, delete the whole
stream with `DEL orders:stream` and add the three again.
:::

:::step{type=concept title="Consumer groups: share the work, track it"}
A **consumer group** is a team of readers that **share** a stream: each entry is handed to exactly one member of
the team, and the group remembers who has which. Members are called **consumers**, and each has a name.

Create a group called `tracking` on the deliveries stream, starting from the beginning (`0`):

```text
> XGROUP CREATE deliveries:stream tracking 0
OK
```

Now two consumers, `app1` and `app2`, each ask the group for one entry. `'>'` means "entries never handed to anyone in
this group yet" (in quotes again: for the shell, a bare `>` means "write into a file"):

```text
> XREADGROUP GROUP tracking app1 COUNT 1 STREAMS deliveries:stream '>'
1) 1) "deliveries:stream"
   2) 1) 1) "1798061891711-0"
         2) 1) "rider"
            2) "r7"
            3) "parcel"
            4) "p1"
> XREADGROUP GROUP tracking app2 COUNT 1 STREAMS deliveries:stream '>'
1) 1) "deliveries:stream"
   2) 1) 1) "1798061893313-0"
         2) 1) "rider"
            2) "r9"
            3) "parcel"
            4) "p2"
> XREADGROUP GROUP tracking app2 COUNT 1 STREAMS deliveries:stream '>'
(nil)
```

`app1` received the first delivery (r7, p1). Then `app2` asked and received the **second** (r9, p2), not the first
again. When `app2` asked once more, it got `(nil)`: nothing left to hand out.

Here is the important part. Handing an entry out does not mean it is done. The group keeps a **pending entries
list**: everything handed out but not yet **acknowledged** (confirmed as finished):

```text
> XPENDING deliveries:stream tracking
1) (integer) 2
2) "1798061891711-0"
3) "1798061893313-0"
4) 1) 1) "app1"
      2) "1"
   2) 1) "app2"
      2) "1"
```

Two pending entries, from the first ID to the last, one held by `app1` and one by `app2`. When a consumer
finishes an entry, it says so with `XACK`: the stream, the group, and the entry's ID. Use your own first ID here:

```text
> XACK deliveries:stream tracking 1798061891711-0
(integer) 1
> XPENDING deliveries:stream tracking
1) (integer) 1
2) "1798061893313-0"
3) "1798061893313-0"
4) 1) 1) "app2"
      2) "1"
```

Only one pending entry is left, held by `app2`. If `app2` crashes, its entry does not vanish: it stays pending, with
`app2`'s name on it, until someone deals with it.

:::diagram{name="consumer-group"}
The group hands each entry to one consumer; it stays pending until that consumer acknowledges it.
:::
:::

:::step{type=task task=kitchen_group title="Your turn: a packing team that shares the work"}
Set up Basket's packing team on `orders:stream`:

1. Create a consumer group called `packing`, starting from the beginning of the stream.
2. As consumer `packer1`, read **all three** orders from the group.
3. `packer1` has packed the first order. Acknowledge **only** that one, using its ID.

`XPENDING orders:stream packing` should now show two pending orders, both held by `packer1`. Press **Check**.

To find the first order's ID for step 3, look at what step 2 printed, or ask `XRANGE orders:stream - + COUNT 1`.

The usual slip is to create the group with `$` instead of `0`. `$` means "only entries added from now on", so the group
never sees the three orders that are already there, and `packer1`'s `XREADGROUP` answers `(nil)`. To start again:
`XGROUP DESTROY orders:stream packing`, then create it with `0`. The orders themselves stay in the stream.

The other slip is `COUNT 1`, copied from the example. Then the group hands out only the first order, and the other two still
wait for a reader. Nothing is lost: let `packer1` read again, and it gets the rest.
:::

:::step{type=try title="Take over from a crashed worker"}
The lab has another stream, `payments:stream`, with a group called `billing`. A worker named `worker-crashed` took two
payments from it, then died before acknowledging either. Look:

```text
> XPENDING payments:stream billing
1) (integer) 2
2) "1798061889977-0"
3) "1798061889977-1"
4) 1) 1) "worker-crashed"
      2) "2"
```

For details, ask for the pending entries themselves, from `-` to `+`, up to 10:

```text
> XPENDING payments:stream billing - + 10
1) 1) "1798061889977-0"
   2) "worker-crashed"
   3) (integer) 634091
   4) (integer) 1
2) 1) "1798061889977-1"
   2) "worker-crashed"
   3) (integer) 634091
   4) (integer) 1
```

Each entry has four lines: its ID, who holds it, how long it has been **idle** in milliseconds (600,000 ms is ten
minutes), and how many times it has been handed out: once. More than ten minutes without an acknowledgement means that the
holder is not coming back. (Your times will be longer: the clock runs on. And in this run both payments had arrived within
the same millisecond, so only the sequence number at the end tells their IDs apart.)

You will rescue the payments in a moment. First see how it is done, on the delivery that `app2` still holds. One command
takes over from everybody who has been silent for too long, `XAUTOCLAIM`: "hand to this consumer every pending entry of
this group that has been idle at least this long". Here `app1` takes whatever has been idle for a second (1,000 ms),
searching from the first ID (`0`):

```text
> XAUTOCLAIM deliveries:stream tracking app1 1000 0
1) "0-0"
2) 1) 1) "1798061893313-0"
      2) 1) "rider"
         2) "r9"
         3) "parcel"
         4) "p2"
3) (empty array)
```

The first line, `"0-0"`, means "I looked at all of them, nothing more to scan". Then comes the entry, now handed to `app1`,
with its fields, so `app1` can do the work. The last line lists entries that had been deleted from the stream meanwhile:
none.

```text
> XPENDING deliveries:stream tracking
1) (integer) 1
2) "1798061893313-0"
3) "1798061893313-0"
4) 1) 1) "app1"
      2) "1"
```

Still one pending entry, but the name on it has changed: `app1` has it now, and it stays pending until `app1` acknowledges
it.

How long should the idle time be? Longer than the work ever takes. With one second, a slow but healthy worker loses its
entry while it is still busy, and the work is done twice. Real teams use a minute or more.
:::

:::step{type=task task=reclaim_stuck title="Your turn: rescue the stuck payments"}
Finish the crashed worker's payments:

1. Hand every pending entry of `payments:stream` in the group `billing` that has been idle for **at least one minute** to
   the consumer `worker-2`.
2. `worker-2` has now processed them: acknowledge **both**, by their IDs. Do not delete them from the stream.

`XPENDING payments:stream billing` should show 0 pending. Press **Check**.

`XACK` accepts several IDs at once, one after the other. The usual slip is reaching for `XDEL` instead. That removes the
entries from the stream itself, the record of the payments, and Check asks for both to stay. Acknowledging says "done";
deleting says "it never happened".

Did something go wrong? Type this in the terminal (not at the `>` prompt), and the two payments are stuck again, as on
your first visit:

```bash
basket-data 12
```
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A consumer reads an entry with `XREADGROUP` and finishes the work, but forgets `XACK`. What happens to the entry?
:::
- [ ] Redis acknowledges it by itself when the next one is read
- [ ] It goes straight to the next consumer that asks with `'>'`
- [x] It stays pending, and later another consumer may do the work a second time
:::explain
Without `XACK` the group cannot know that the work was done, so the entry looks stuck. After enough idle time another
consumer may claim it and do the work again. (`'>'` gives only entries that nobody has had yet, so it never hands this one
out.) Real workers acknowledge right after finishing, and design their work so that doing it twice is harmless.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Basket needs a live "new order" sound on the store's screen, and a reliable record of every order for the packing team.
What fits?
:::
- [ ] Pub/sub for both: every listener gets every message at once
- [x] A stream for the orders, pub/sub for the sound
- [ ] A list for both: each order is taken by exactly one reader
:::explain
Pub/sub is fine for "tell whoever is listening right now", where a missed sound does no harm. Work that must never be
lost belongs in a stream with a consumer group: pub/sub forgets the message when the team's program is restarting, and a
list hands the order to one reader only, so the screen or the packing team would miss it. (The screen could also read the
stream with `XREAD`: it takes nothing away from the packers.)
:::
:::

:::step{type=deep-dive title="Go deeper: running streams in production"}
**Streams grow forever unless you trim them.** Every entry stays until you remove it. `XADD orders:stream MAXLEN
~ 100000 '*' ...` keeps roughly the last 100,000 entries (the `~` lets Redis trim in efficient chunks), and
`XTRIM ... MINID` removes entries older than an ID, so older than a time.

**At least once, not exactly once.** A worker might finish the work and crash just before `XACK`. Then the entry is
claimed and done again. So stream workers are written to be **idempotent**: doing an entry twice has the same
effect as doing it once (check "was payment o101 already charged?" before charging). The app that adds the orders has the
same question: when `XADD` gets no answer, was the order stored or not? Since Redis 8.6 the app can send a name of its own
with the entry (the option `IDMP`), and a repeat with the same name is not added again.

**Poison messages.** An entry that always crashes its worker would be claimed again and again. The delivery count
(the last number in `XPENDING`'s detail) shows how often it was handed out; after, say, five tries, move it to a
"dead letter" stream for a person to look at.

**Newer, shorter ways.** You will meet `XAUTOCLAIM` in most code, and it works in every Redis since 6.2. Newer servers have
three helpers:

| Command | Since | What it does |
|---|---|---|
| `XREADGROUP ... CLAIM 60000 ...` | 8.4 | one call gives a worker the entries that have been stuck for a minute **and** the new ones |
| `XNACK` | 8.8 | a worker gives an entry back at once ("I cannot do this one"), so nobody has to wait for the idle time |
| `XACKDEL` | 8.2 | acknowledges and deletes in one step, for a stream that is only a queue, not a record |

**Many groups, one stream.** Several groups can read the same stream independently: `packing` hands each order to
one packer, while a separate `notifications` group sends each order's text message. Each group has its own
position and its own pending list.

**When to use something else.** Redis streams live in memory, on one server or one cluster slot per stream. For
years of event history, huge volumes or replaying data into many systems, teams reach for Kafka or a cloud queue,
and keep Redis streams for fast, short-lived work queues.
:::

:::step{type=recap}
You can now:

- append to a stream with `XADD`, and read it without removing anything with `XRANGE` and `XREAD`;
- send a message to every listener with `PUBLISH` and `SUBSCRIBE`, and explain why pub/sub forgets and streams remember;
- share a stream's work in a consumer group with `XREADGROUP`, and confirm finished work with `XACK`;
- find a crashed worker's work with `XPENDING`, and hand it to another consumer with `XAUTOCLAIM`.

That completes Part 2. Next, Part 3 starts with chapter 13: measuring Redis like the people who run it.

:::photo{src="/lesson-images/redis/redis-12-notes.webp" alt="Handwritten notes about streams: XADD: append, Redis picks the ID; reading never removes; a group shares the work; XACK when done; XAUTOCLAIM rescues stuck work" ai="true"}
One page of notes for this chapter.
:::
:::
