:::step{type=story title="What happens when memory runs out?"}
Redis keeps everything in memory. That is the whole reason it is fast. But memory is finite, and it costs real
money: a gigabyte of RAM in the cloud costs many times more than a gigabyte of disk.

Everything Redis holds lives in modules like this one: very fast, but small and expensive. A server may have a few hundred gigabytes of memory, against many terabytes of disk.

:::photo{src="/lesson-images/redis/ram-module.webp" alt="A red memory module, a long thin circuit board with a red heat spreader, on a white background" credit="ElooKoN" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:RAM_Module_(SDRAM-DDR4).jpg"}
A DDR4 memory module.
:::

So every production Redis has a **budget**, and the interesting question is what happens at the edge of it. When
the budget is full and a customer adds rice to their cart, does Redis refuse? Does it throw something away to make
room? And if it throws something away, what?

For Basket this is not a theoretical question any more. The on-call phone has just gone off: Redis is refusing writes,
and customers cannot sign in or add anything to their carts.

:::mission
Find what filled Redis and remove it without freezing anything, then make sure a full Redis drops cache entries
instead of refusing real data.
:::
:::

:::step{type=concept title="A memory budget: maxmemory"}
Redis's budget is a setting called **maxmemory**: the most memory it may use for data. This lab's Redis was given
64 MB. Open `redis-cli` in the terminal and ask (`>` is its prompt, shortened):

```text
> CONFIG GET maxmemory
1) "maxmemory"
2) "67108864"
```

67,108,864 bytes is exactly 64 MB (64 x 1024 x 1024). A Redis that nobody gave a budget answers `0`: no limit, it grows
until the machine itself has no memory left.

When Redis reaches its budget, what it does next is decided by a second setting, the **eviction policy**,
`maxmemory-policy`. **Eviction** means removing keys to make room. The policies fall into three groups:

| Policy | When memory is full |
|---|---|
| `noeviction` (the default) | refuse every command that could need more memory (`SET`, `HSET`, `LPUSH` and so on), with an `OOM` error: "out of memory". Reads still work. |
| `allkeys-lru`, `allkeys-lfu`, `allkeys-lrm`, `allkeys-random` | remove **any** key to make room |
| `volatile-lru`, `volatile-lfu`, `volatile-lrm`, `volatile-random`, `volatile-ttl` | remove only keys that **have a TTL** (time to live: the timer from chapter 3) |

The last part of each name says **which** key goes first:

- **LRU**, least recently used: the key nobody has touched for the longest time.
- **LFU**, least frequently used: the key used the fewest times lately.
- **LRM**, least recently modified: the key nobody has **changed** for the longest time; reading it does not count. (New in
  Redis 8.6.)
- **random**: any key of the group.
- **ttl** (volatile only): the key that would expire soonest anyway.

Now think about Basket's data. Cached prices and pages have a TTL, and losing one costs only a slower next read.
Carts, sessions and coin balances have no TTL, and losing one loses a customer's data. That difference is exactly
what the `volatile-` policies understand.

**Check yourself:** with `allkeys-lru`, could Redis evict a cart that nobody has touched for an hour? (Yes: under
`allkeys`, every key is a candidate.)
:::

:::step{type=example title="Worked example: how big is that key?"}
When memory is tight, the first job is to find out what is using it. Three tools, from the overview to one key:

**The overview**, `INFO memory`. It prints about 60 lines; these three matter first. On a healthy server they look like
this:

```text
used_memory_human:39.99M
maxmemory_human:64.00M
maxmemory_policy:noeviction
```

`used_memory_human` is what the data uses now; compare it with `maxmemory_human`.

**The biggest keys**, `redis-cli --bigkeys`. It walks all keys with `SCAN` (in small steps, so nobody has to wait) and
reports the biggest key of each type. On the same healthy server, with 36,000 cached pages, a part of its summary was:

```text
Biggest   list found "orders:pending" has 2 items
Biggest   hash found "catalogue" has 3 fields
Biggest string found "cache:page:20347" has 1000 bytes
Biggest    set found "customers:kothrud" has 6 members
Biggest   zset found "sales:today" has 3 members
```

(`zset` is a sorted set.) Nothing here is out of proportion: an order queue with two orders, a catalogue with three items.
"Big" means the number of items here. `redis-cli --memkeys` does the same by bytes.

**One key's size**, `MEMORY USAGE key`, in bytes, including Redis's own bookkeeping for it. One of the cached pages in
your Redis:

```text
> MEMORY USAGE cache:page:1
(integer) 1063
```

A page of 1,000 characters costs a little more than 1,000 bytes. Multiply by how many there are, and you know what the
cache costs.

**And how to remove a big key.** `DEL` takes the key away and frees its memory in the same step, piece by piece, while
everybody else waits. `UNLINK` takes the key away just as quickly, and leaves the freeing to a helper thread in the
background:

```text
> UNLINK cache:page:2
(integer) 1
```

For a small key you would never notice a difference. For a hash with 150,000 fields we measured both on this lab's Redis:
`DEL` held everyone up for 8 to 20 ms, `UNLINK` for less than 0.02 ms. The bigger the key, the longer the wait, so for
anything that might be big, make `UNLINK` your habit.
:::

:::step{type=predict title="Guess first"}
:::question
A Redis with `maxmemory-policy noeviction` is full. A client runs `GET price:rice`, then `SET price:rice 60`.
What happens?
:::
- [ ] Both fail: a full Redis answers every command with an error
- [ ] Both work: Redis removes its oldest key to make room
- [x] The `GET` works as always, and the `SET` is refused with an `OOM` error
:::explain
`noeviction` refuses only the commands that could need more memory, and it never removes anything to make room. Reads keep
working, which is why a full Redis often looks half alive: pages load, but nothing can be saved.
:::
:::

:::step{type=try title="Look at the incident"}
The incident is running in your lab right now. Try writing anything:

```bash run
redis-cli SET lab:test ok
```

```text
(error) OOM command not allowed when used memory > 'maxmemory'.
```

That is what Basket's app sees on every login and every cart update. Now gather the facts, the way you would on a
real call. Memory:

```bash run
redis-cli INFO memory | grep -E "^(used_memory_human|maxmemory_human|maxmemory_policy):"
```

```text
used_memory_human:64.84M
maxmemory_human:64.00M
maxmemory_policy:noeviction
```

Full, slightly over, and with a policy that refuses. How many keys are there, and has anything been evicted?

```bash run
redis-cli DBSIZE
redis-cli INFO stats | grep evicted_keys
```

```text
(integer) 36505
evicted_keys:0
```

More than thirty thousand keys, and nothing was evicted: under `noeviction`, nothing can be. (Your numbers will be close to
these, not equal.) Now find out **what** is filling it. You have the tools from the worked example.

Did `SET` answer `OK` instead of the error? Then there is room again. Most keys here are cached pages that live two hours, so
after a longer break many of them are gone. Start the incident once more, in the terminal (not at the `>` prompt). The first
line clears the statistics that Redis keeps for each kind of command, because they take some of its memory too:

```bash
redis-cli CONFIG RESETSTAT
basket-data 14
```
:::

:::step{type=incident task=find_big_key minutes=15 title="Pager: Redis is out of memory"}
Customers cannot sign in or add to their carts. Find the key that is eating the memory, and remove it.

1. Find the biggest key of each type. Most of what you see is small: only one key stands out.
2. Confirm your suspect: how many bytes does it take? And look inside (`LRANGE key 0 2` for a list, `HGETALL key` for a
   small hash). Is it real data, or something that should never have grown like that?
3. Remove it **without freezing Redis**.

Do not delete anything else, and never run `FLUSHALL`, which deletes every key on the server: the carts must survive.
When `SET lab:test ok` works again, press **Check**.

Can removing a key work when Redis refuses writes? Yes: only commands that **need** memory are refused, and removing a key
gives memory back.

Deleted too much? The same two lines as in the step before, `redis-cli CONFIG RESETSTAT` and then `basket-data 14`, start the
incident again, carts included.
:::

:::step{type=concept title="Never refuse writes again"}
You found it: a forgotten **debug log**, a list of 260,000 request lines that some code kept pushing to and nobody
ever trimmed. `MEMORY USAGE debug:log` says about 25,500,000 bytes: 25 MB, two fifths of the whole budget, in one key. Look
at the memory now that it is gone:

```bash run
redis-cli INFO memory | grep used_memory_human
```

```text
used_memory_human:40.25M
```

But the incident is not really over. The debug log was the trigger; the real weakness is the policy. Most of the memory
is cached pages, and tomorrow there may be more of them. Compare one of them with a cart:

```text
> TTL cache:page:1
(integer) 7197
> TTL cart:42
(integer) -1
```

The page has a timer: seconds until it goes by itself. The cart answers `-1`: no timer, it stays. Cached pages can be
thrown away at any time, because the next read just rebuilds them. Carts cannot. So Basket does not need more memory. It
needs a policy that knows the difference.

Changing a setting on a running Redis takes one command, `CONFIG SET`. Here it is on another setting. Redis does not search
all keys for the best one to evict: it looks at a few random ones and takes the best of those. How many is up to you:

```text
> CONFIG GET maxmemory-samples
1) "maxmemory-samples"
2) "5"
> CONFIG SET maxmemory-samples 10
OK
```

Ten samples make the choice a little better and a little slower. The change works from the next command on, without a
restart. It also lasts only **until** the next restart: Redis keeps `CONFIG SET` in memory. On a real server you write the
setting into the configuration file too (chapter 15 shows how). In this lab, the servers stop when you have been away for
a while, and afterwards such settings are back at their defaults.
:::

:::step{type=task task=eviction_policy title="Your turn: evict cache entries, never real data"}
Change this Redis's eviction policy (`maxmemory-policy`), so that when memory is full it removes **only keys with a
TTL**, starting with the least recently used.

The policy's name is in the table of this chapter's second step. Ask for the setting afterwards to see that it is in
place, then press **Check**.

(Check refuses `noeviction`, and it also refuses the `allkeys-` policies, because they could evict carts and sessions. It
accepts the other `volatile-` policies too, since they also spare keys without a TTL, but this task asks for LRU.)
:::

:::step{type=try title="Watch a full Redis make room"}
Now give your Redis far more than it can hold: 40,000 more cached pages, about 43 MB, on top of the 40 MB that are already
there. Each has a lifetime of two hours, like the others:

```bash run
python3 - <<'PY'
import os, redis

r = redis.Redis(host=os.environ["REDIS_HOST"])
pipe = r.pipeline(transaction=False)
for i in range(40_000):
    pipe.set(f"cache:page:new:{i}", "c" * 1000, ex=7200)
pipe.execute()
print("all 40,000 pages written, no error")
PY
```

```text
all 40,000 pages written, no error
```

(If it stops with an `OutOfMemoryError`, the policy is still `noeviction`: do the task above first.) Not one write was
refused. What did it cost?

```bash run
redis-cli INFO memory | grep used_memory_human
redis-cli INFO stats | grep evicted_keys
redis-cli EXISTS cart:41 cart:42 cart:43 cart:44 cart:45
```

```text
used_memory_human:64.00M
evicted_keys:17360
(integer) 5
```

Redis stayed exactly at its budget, threw away thousands of old pages as it went, and all five carts are still there.

:::diagram{name="eviction-lru"}
With noeviction a full Redis refuses the write; with volatile-lru it removes an old cache entry and the write succeeds.
:::

One honest warning about `volatile-` policies: if memory fills up with keys that have **no** TTL (like that debug log),
there is nothing they are allowed to evict, and Redis refuses writes again, just like `noeviction`. That is why the cache
keys must always have a TTL, and why you watch memory.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Redis is used **only** as a cache: every key could be rebuilt from the database, and some cache keys have no TTL.
Which policy fits best?
:::
- [x] `allkeys-lru`
- [ ] `volatile-lru`
- [ ] `noeviction`
:::explain
When everything is a cache, any key may go, so `allkeys-lru` uses the whole budget well, including keys without a
TTL. `volatile-lru` would not touch those, and `noeviction` would refuse writes. The right policy depends on what
the Redis holds.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A forgotten key holds a huge amount of data. Why remove it with `UNLINK` rather than with `DEL`?
:::
- [ ] `DEL` needs memory to do its work, so a full Redis would refuse it
- [x] `UNLINK` frees the memory in the background
- [ ] `UNLINK` keeps a copy until the next snapshot, in case it was a mistake
:::explain
Both make the key disappear at once, and a full Redis accepts both. The difference is who does the freeing. With `DEL` the
one thread that serves everybody frees every piece first, so everybody waits. `UNLINK` leaves that to a helper thread.
Neither keeps a copy. How long `DEL` takes depends on the type as well: a list is stored in large blocks, so the 260,000
lines of this chapter's log go in less than 1 ms, while a hash with 150,000 fields takes 8 to 20 ms. Chapter 17 comes back
to that, with the slow log as the witness.
:::
:::

:::step{type=deep-dive title="Go deeper: where the memory really goes"}
**Overhead per key.** Every key costs more than its value: the key name, a small object header, its entry in the
main hash table, and a second entry if it has a TTL. That is why chapter 8 measured about 78 bytes for a price
whose value is two or three digits. Millions of tiny keys add up; grouping them into hashes can cut memory a lot (chapter
4's deep dive).

**Redis's own bookkeeping.** Statistics take memory too. For every kind of command that was ever used, Redis keeps a table of
how long it took, about 25 kB each. After 53 kinds of commands, a Redis of this version held 1.3 MB of them, and
`CONFIG RESETSTAT` gave that back. Of this lab's 64 MB, that is 2 percent.

**Fragmentation.** `mem_fragmentation_ratio` in `INFO memory` compares what the operating system gave Redis with
what Redis uses. Around 1.0 to 1.5 is normal. Look at yours after this chapter's deleting and evicting:

```bash run
redis-cli INFO memory | grep mem_fragmentation_ratio
```

```text
mem_fragmentation_ratio:1.62
```

A high number means that freed memory is scattered in small holes. It is common right after a lot was deleted, and new data
fills the holes again. If it stays high, Redis can tidy up while it works, with `CONFIG SET activedefrag yes`.

**Leave headroom.** Saving a snapshot (chapter 15) forks the Redis process, and pages that change during the save
are copied, so a busy Redis can briefly need noticeably more memory than `used_memory`. Teams set `maxmemory`
well below the machine's RAM, often around three quarters of it, so the server itself never runs out.

**LRU is approximate.** Redis does not keep all keys in a perfect "last used" order; that would cost too much
memory. It samples a few keys, as you saw, and evicts the oldest of the sample. That is close to true LRU, and far cheaper.
LFU keeps a small, slowly decaying usage counter per key instead, which suits caches where a few keys are always popular.

**Watch it.** Alert on `used_memory` approaching `maxmemory`, on `evicted_keys` climbing fast (the cache is too
small, so the hit rate falls), and on any `OOM` errors in the app's logs.
:::

:::step{type=recap}
You can now:

- explain `maxmemory` and the eviction policies, and what LRU, LFU and volatile mean;
- investigate a full Redis with `INFO memory`, `--bigkeys` and `MEMORY USAGE`;
- remove a huge key without freezing Redis, with `UNLINK`;
- choose a policy from what the data is: `volatile-lru` when real data and cache share a Redis, `allkeys-lru` for
  a pure cache.

Next, chapter 15: keeping data safe when Redis restarts.

:::photo{src="/lesson-images/redis/redis-14-notes.webp" alt="Handwritten notes about memory and eviction: maxmemory = the budget; noeviction refuses writes; volatile-lru evicts cache keys; --bigkeys, MEMORY USAGE; UNLINK, not DEL" ai="true"}
One page of notes for this chapter.
:::
:::
