:::step{type=story title="What if the Redis server itself dies?"}
Chapter 15 made Basket's data survive a restart. But a restart assumes the server comes back. What if the machine
itself fails: a dead disk, a broken network card, a whole cloud zone going dark? Then the data on its disk is out
of reach, and Basket's Redis is down until someone builds a new one. A system that stops when one machine stops
has a **single point of failure**.

Big websites run on rows of servers like these, in one of Wikimedia's data centres. With thousands of machines, some fail every week, so the systems are built so that one machine failing is an ordinary day, not an outage.

:::photo{src="/lesson-images/redis/wikimedia-servers.webp" alt="Tall racks of servers with rows of small blue and green lights, in a dark data centre aisle" credit="Victorgrigas" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Wikimedia_Foundation_Servers-8055_13.jpg"}
Servers in a Wikimedia data centre.
:::

And there is a second limit. One Redis server has one main thread and one machine's worth of memory. Basket is
growing: one day its data will not fit in one server's RAM, or its traffic will not fit in one thread.

Both problems are solved by using **more than one** Redis server, in two different ways: **replication** (more
copies of the same data) and **clustering** (the data split across servers). This chapter does the first for real,
and prepares your keys for the second.

:::mission
Turn the lab's second Redis server into a live copy of the first, and name customer 42's keys so a cluster keeps
them together.
:::
:::

:::step{type=concept title="Replicas: a live copy"}
A **replica** is a Redis server that keeps a copy of another one, the **primary** (older documents and Redis's own
output call them slave and master). The primary takes every write and sends a copy of it to each replica, a moment
later. Replicas are **read-only**: apps may read from them, but every write goes to the primary.

:::diagram{name="replication"}
Apps write to the primary; it sends every write on to its replicas, which apps can read from.
:::

What a replica gives you:

- **A spare that is ready.** If the primary dies, a replica already has (almost) all the data and can be promoted
  to be the new primary, in seconds instead of hours.
- **More reads.** Read-heavy work (dashboards, product pages) can be spread over several replicas, so the primary
  does less.
- **Backups without load.** Snapshots can be taken on a replica, so the primary does not have to fork for them.

What it does not give you: more room for writes, or more memory. Every replica holds **all** the data, and every
write still goes through the one primary.

One important detail: replication is **asynchronous**. The primary answers the client first and sends the write to
replicas afterwards. Usually that is a millisecond or less, but if the primary dies at exactly the wrong moment,
its last few writes may never have reached the replica. Remember the lock of chapter 11 that got lost when the replica
took over: this is why.
:::

:::step{type=example title="Worked example: two servers that do not know each other yet"}
The lab has two Redis servers: `redis`, the one you have used so far, and a second one named `replica`. The name is a
promise for later: so far it is an ordinary, empty Redis. `-h replica` points `redis-cli` at it. Store the shop's name on
the first server, and ask both for it:

```bash run
redis-cli SET shop:name Basket
redis-cli GET shop:name
redis-cli -h replica GET shop:name
```

```text
OK
"Basket"
(nil)
```

The second server has never heard of Basket. `INFO replication` tells which role a server plays:

```bash run
redis-cli -h replica INFO replication | grep -E "^(role|connected_slaves):"
```

```text
role:master
connected_slaves:0
```

`role:master` here only means "on its own": it is not copying anybody, and nobody is copying it.

**One command changes that**, `REPLICAOF`, followed by a host and a port. You send it to the server that shall become the
copy, and name the server it shall copy. Suppose a company has a server called `paris` with the data, and an empty one
called `berlin`. Then this makes `berlin` a copy of `paris`:

```text
redis-cli -h berlin REPLICAOF paris 6379
```

(6379 is Redis's usual port.) On that command, `berlin` connects to `paris`, throws away whatever it holds itself, receives
a full copy of the data, and from then on gets every new write as it happens. So the direction matters: sent the wrong way
round, it would empty the server with the data.
:::

:::step{type=predict title="Guess first"}
:::question
A replica is connected and up to date. An app sends `SET shop:name x` to the **replica** by mistake. What happens?
:::
- [x] It is refused: a replica is read-only
- [ ] It works, and the replica sends the new value back to the primary
- [ ] It works on the replica only, until the primary's next write replaces it
:::explain
Replicas refuse writes by default (the setting `replica-read-only`, which is `yes`), so the copy can never drift away from
the primary. Data flows in one direction only: from the primary to its replicas.
:::
:::

:::step{type=task task=replica_sync title="Your turn: a live replica"}
Make the lab's second server, `replica`, a live copy of `redis` (port 6379).

Then ask the second server for its `INFO replication` again. It should say `role:slave` now, and
`master_link_status:up`: the link to the primary works. (Right after your command it may say `down` for a moment, while the
first full copy is on its way.)

Press **Check**: it writes a key of its own on the primary and waits for it to appear on the replica.

There is one slip here, and it is a dangerous one: sending the command to the main Redis, with plain `redis-cli` and no
`-h`. Redis does **not** refuse it. It answers `OK`, becomes a replica of itself, can never finish copying itself, and
refuses every write with `READONLY You can't write against a read only replica.` In a real shop that is an outage. If it
happens to you, make it a primary again:

```bash
redis-cli REPLICAOF NO ONE
```

`redis-cli REPLICAOF replica 6379` is worse still. With it, the main Redis copies the **empty** server, and a few seconds
later all its keys are gone. The command above makes it a primary again too, but the keys do not come back. (Here only the
lab's data is lost: store `shop:name` once more, and `basket-data` with a chapter's number brings back that chapter's data.)

(The lab's servers stop when you have been away for a while, and the second one starts on its own and empty again. Then
simply repeat your command.)
:::

:::step{type=try title="Watch the copy follow"}
You never sent `shop:name` to the second server. Ask it now:

```bash run
redis-cli -h replica GET shop:name
redis-cli -h replica SET shop:name x
```

```text
"Basket"
(error) READONLY You can't write against a read only replica.
```

Reading from the copy works, writing to it is refused. Now write on the primary, and read on the replica right after it:

```bash run
redis-cli SET shop:motto "groceries in ten minutes"
redis-cli -h replica GET shop:motto
```

```text
OK
"groceries in ten minutes"
```

Two commands, one after the other, and the write was already there. Here is how healthy the link is, seen from the replica:

```bash run
redis-cli -h replica INFO replication | grep -E "^(role|master_host|master_port|master_link_status|master_last_io_seconds_ago):"
```

```text
role:slave
master_host:redis
master_port:6379
master_link_status:up
master_last_io_seconds_ago:0
```

1. `role:slave`: it is a replica.
2. `master_host` and `master_port`: whom it copies.
3. `master_link_status:up`: the link is working. `down` means it has lost contact and its data is getting older.
4. `master_last_io_seconds_ago`: seconds since it last heard from the primary. The primary pings regularly, so this stays
   small on a healthy link.

And seen from the **primary**, which lists its replicas and how far each one has come. A replica reports that once a second,
so give it two seconds after your last write:

```bash run
sleep 2
redis-cli INFO replication | grep -E "^(role|connected_slaves|slave0|master_repl_offset):"
```

```text
role:master
connected_slaves:1
slave0:ip=10.88.123.3,port=6379,state=online,offset=113,lag=0,io-thread=0
master_repl_offset:113
```

(The address is the replica's place on your lab's private network.) `master_repl_offset` counts the bytes of changes that
the primary has produced so far, and the replica's own `offset` says how many of them have arrived there. The same number:
nothing is missing. `lag` is the seconds since the replica last reported. Watching the gap between the two offsets is how
teams measure **replication lag**.

And if the primary dies? Then this replica takes its place. You will do that yourself at the end of this chapter.
:::

:::step{type=concept title="Clusters: splitting the data"}
Replicas copy everything. When the data itself is too big for one server, or the writes too many for one primary,
you **split** the data across several primaries. That is **Redis Cluster**.

A cluster divides all possible keys into **16,384 slots**. Each primary owns a range of slots (say three
primaries with about 5,461 slots each), and each primary has its own replicas. The slot of a key is computed
from its **name**: a checksum of the name (CRC16, a formula that turns any text into a number), divided by 16384, and the
remainder is the slot. redis-py has the formula built in:

```bash run
python3 -c "
from redis.crc import key_slot
for name in ['price:rice', 'price:dal', 'customer:42:cart', 'customer:42:wishlist']:
    print(f'{name:22} slot {key_slot(name.encode())}')
"
```

```text
price:rice             slot 5072
price:dal              slot 12556
customer:42:cart       slot 10688
customer:42:wishlist   slot 6132
```

Different names land in different slots, often on different servers. For most keys that is exactly the point:
the data spreads evenly. But it has a cost: **a command that touches several keys only works if they are all in
the same slot**. `MGET`, `SINTER`, a transaction or a Lua script over customer 42's cart **and** wishlist would
be refused by a cluster, because slots 10688 and 6132 may live on different servers.

The fix is a **hash tag**. If a key name contains `{...}`, only the part **inside the braces** is used to compute
the slot. Here are the stock and the open orders of the store in Baner, first without a tag, then with one:

```bash run
python3 -c "
from redis.crc import key_slot
for name in ['store:baner:stock', 'store:baner:orders', '{store:baner}:stock', '{store:baner}:orders']:
    print(f'{name:22} slot {key_slot(name.encode())}')
"
```

```text
store:baner:stock      slot 14755
store:baner:orders     slot 824
{store:baner}:stock    slot 5485
{store:baner}:orders   slot 5485
```

Same tag, same slot, same server, so commands across both keys work. Use tags for things that must be used
together (one store's keys, one customer's keys), and never one tag for everything: that would put all the data in one
slot, on one server, and the cluster would be for nothing.
:::

:::step{type=try title="See a cluster refuse"}
A cluster may start with a single server, and you can run one on your own machine: on port 7002, with cluster mode
switched on, and all 16,384 slots given to it.

```bash run
cd /tmp && rm -f nodes.conf && redis-server --port 7002 --bind 127.0.0.1 --cluster-enabled yes --cluster-bus-port-protected-mode no --daemonize yes --logfile cluster.log
sleep 1
redis-cli -h localhost -p 7002 CLUSTER ADDSLOTSRANGE 0 16383
sleep 3
redis-cli -h localhost -p 7002 CLUSTER INFO | head -1
```

```text
OK
cluster_state:ok
```

`cluster_state:ok` means that it is ready (a new cluster needs about two seconds for that; until then it answers
`CLUSTERDOWN`). `--daemonize yes` runs it in the background. A cluster server writes what it knows about the cluster into the
file `nodes.conf`; `rm -f nodes.conf` removes one from an earlier try.

The option with the long name needs a word. The servers of a cluster talk to each other on a second port, and there they ask
nobody for a password. Since version 8.12, a cluster server does not start unless this port is protected with certificates,
or you say with this option that only trusted machines can reach it. Here that is true: with `--bind 127.0.0.1`, nobody
outside your machine can.

Now ask for two keys at once, first with plain names, then with a hash tag. In the terminal, names with braces go in
quotes:

```bash run
redis-cli -h localhost -p 7002 MGET store:baner:stock store:baner:orders
redis-cli -h localhost -p 7002 MGET '{store:baner}:stock' '{store:baner}:orders'
```

```text
(error) CROSSSLOT Keys in request don't hash to the same slot
1) (nil)
2) (nil)
```

`CROSSSLOT` is the error that teams meet on the day they move to a cluster: these keys are not in the same slot. The second
command is accepted. (It answers `(nil)` twice because nobody has stored anything there.) All slots are on the same server
here, and still Redis refuses: it looks at the slots, not at the servers, because a slot may move to another server at any
time.

Stop this server again:

```bash run
redis-cli -h localhost -p 7002 SHUTDOWN NOSAVE
```
:::

:::step{type=task task=hash_tags title="Your turn: keep customer 42 together"}
Customer 42 needs two keys that a cluster will always place together. Store them on Basket's Redis (plain `redis-cli`):

1. A **cart**, as a hash, with `rice` set to `2`. Its name must end in `:cart`.
2. A **wishlist**, as a set, containing `mangoes`. Its name must end in `:wishlist`.

Both names must contain `customer:42` (a brace in between is fine), and they must land in the **same slot**. The part inside the
braces must say which customer it is: one tag for all customers would put them all on one server. Test your names with the small
Python program from two steps ago before you use them. Press **Check**.

If you first made `customer:42:cart` and `customer:42:wishlist` with plain names, you do not need to delete them: Check
looks for a pair that shares a slot.
:::

:::step{type=try title="The primary is gone: promote the replica"}
Now the answer to this chapter's first question. Imagine that Basket's main Redis has just died. With a replica, nobody has to
build a server or load a backup. One command turns the copy into the new primary:

```bash run
redis-cli -h replica REPLICAOF NO ONE
redis-cli -h replica INFO replication | grep ^role
redis-cli -h replica GET shop:motto
```

```text
OK
role:master
"groceries in ten minutes"
```

`REPLICAOF NO ONE` says "you copy nobody any more". The server keeps everything it has, and that is the whole **promotion**.
From now on it takes writes as well:

```bash run
redis-cli -h replica SET shop:status 'open again'
redis-cli -h replica GET shop:status
```

```text
OK
"open again"
```

For the customers one step is still missing: the apps must talk to the new primary. Basket's apps read the address from
`REDIS_HOST`, so they would be started again with `REDIS_HOST=replica`. What is lost? Only the writes that the old primary had
taken but not yet passed on. On a healthy link that is a few milliseconds of work.

The main Redis is not really dead here, so you can see what happens when the old primary comes back. Ask it for the status:

```bash run
redis-cli GET shop:status
redis-cli INFO replication | grep ^role
```

```text
(nil)
role:master
```

It knows nothing of the new write, and it still believes that it is the primary. Now there are two, and both take writes that
the other one never sees. This is called a **split brain**, and it is the most dangerous moment of a failover. So the old
server may only come back as a **replica of the new primary**. It then throws away what it alone knows, and copies.

In this lab, go the other way, so that everything is as before and Check finds its replica again. The second server gives up
its own data and copies the main Redis:

```bash run
redis-cli -h replica REPLICAOF redis 6379
sleep 3
redis-cli -h replica INFO replication | grep -E "^(role|master_link_status):"
redis-cli -h replica GET shop:status
```

```text
OK
role:slave
master_link_status:up
(nil)
```

`open again` is gone, without any warning. Whoever becomes a replica loses what only it had. So write down before a failover
which server is the primary from now on, and check the direction twice. The programs in "Go deeper" do all this by
themselves, also at three in the morning.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Basket's Redis must survive the loss of one machine with almost no downtime. Which helps most?
:::
- [ ] A snapshot every minute, copied to another computer
- [ ] A bigger server, with a second power supply
- [x] A replica, which already holds the data and can be promoted
:::explain
A replica already holds the data and is already running, so promoting it takes seconds. A copied snapshot saves the data
too, but first somebody must build a new server and load it, and everything after the last snapshot is missing. Better
hardware only makes the failure rarer. When it comes, there is still just one machine.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In a cluster, which two keys are guaranteed to be in the same slot?
:::
- [ ] `customer:42:cart` and `customer:42:wishlist`
- [x] `{order:1}:items` and `{order:1}:status`
- [ ] `{order:1}:items` and `{order:2}:items`
:::explain
Only the part inside the braces counts, and here both names have `order:1` there. Without a tag the whole name is used, so
similar names usually land in different slots. And two different tags are two different texts: braces alone do not bring
keys together, the same text inside them does.
:::
:::

:::step{type=deep-dive title="Go deeper: automatic failover, cluster clients and managed Redis"}
**Who promotes the replica at night?** Something must notice that the primary is gone and promote a replica. Without a
cluster, that is **Redis Sentinel**: a few small Sentinel processes watch the primary, agree among themselves that
it is down (so one Sentinel's broken network cannot cause a false alarm), promote a replica, and tell clients the
new address. Inside Redis Cluster, the primaries themselves vote to promote a replica of a failed one.

**What can be lost.** Because replication is asynchronous, a failover can lose the last writes the old primary
acknowledged but had not yet sent. `WAIT 1 100` makes a client wait until at least one replica has a write (or 100
ms pass), which narrows the gap for writes that matter, at the cost of latency.

**How an app finds the right server of a cluster.** A cluster has no front door. An app may ask any of its servers. When the
slot of a key belongs to another one, the answer says where to go. We made a cluster of two small servers that share the
slots, and asked the first one for `store:baner:stock`:

```text
(error) MOVED 14755 127.0.0.1:7005
```

"Slot 14755 lives on 127.0.0.1, port 7005." Your program does not have to deal with that. In redis-py,
`redis.cluster.RedisCluster(host=..., port=...)` takes the place of `redis.Redis(...)`. It asks one server for the whole map of
slots, sends each command straight to the right one, and corrects its map when it gets a `MOVED`. `redis-cli` does the same
with the option `-c`.

**Reading from replicas means reading slightly old data.** A customer who changes their address and reloads the
page from a replica might, for a millisecond or so, see the old one. Pages that must show your own latest write
usually read from the primary.

**Managed Redis.** Most teams do not run any of this by hand. Cloud services such as Amazon ElastiCache, Google
Memorystore and Redis Cloud run primaries, replicas, failover and backups for you. (The first two also offer Valkey,
the open branch of Redis from chapter 1.) The ideas in this chapter are still what you configure: how many replicas, cluster
or not, and where.
:::

:::step{type=recap}
You can now:

- explain replicas, primaries and asynchronous replication, and what replicas do and do not give you;
- make a server a replica with `REPLICAOF`, and read its health in `INFO replication`;
- promote a replica with `REPLICAOF NO ONE`, and say why two primaries at once are dangerous;
- explain how a cluster splits keys into 16,384 slots by name, and what a `CROSSSLOT` error means;
- keep related keys together with hash tags, and know why one tag for everything is wrong.

Next, chapter 17, the capstone: production is slow, and you have the tools.

:::photo{src="/lesson-images/redis/redis-16-notes.webp" alt="Handwritten notes about replication and clusters: REPLICAOF redis 6379; replicas are read-only; replication is asynchronous; 16384 slots, by key name; customer:42 in curly braces = the same slot" ai="true"}
One page of notes for this chapter.
:::
:::
