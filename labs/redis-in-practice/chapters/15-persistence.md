:::step{type=story title="What survives a restart?"}
Redis keeps everything in memory, and memory forgets. When a server reboots for a security update, when the
process crashes, when the power goes, everything in RAM is gone in an instant.

For a pure cache that is fine: it fills up again from the database. But Basket's Redis also holds carts, login
sessions and coin balances, and some of those exist nowhere else. A restart that loses them means customers
signed out, carts emptied, coins vanished.

So Redis can also write its data to **disk**, in the background, so that a restarted Redis comes back with its
data. This is called **persistence**, and there are two very different ways to do it. Choosing between them is a
trade-off between speed, safety and disk space. In this chapter you crash a Redis of your own twice: once to see
everything disappear, and once to see it come back.

Aircraft solved the same problem with the flight data recorder: it writes down everything that happens during a flight, as it happens, inside a box built to survive a crash. Redis's append-only file is the same idea for data.

:::photo{src="/lesson-images/redis/flight-recorder.webp" alt="A bright orange flight data recorder box with French writing on it that says flight recorder, do not open" credit="NTSB" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Fdr_sidefront.jpg"}
A flight data recorder: everything written down as it happens.
:::

:::mission
Lose a cart in a crash, then crash again and keep it. After that, repair Basket's own Redis, where somebody has switched
persistence off: log every write to disk, take a fresh snapshot, and plan the next ones. At the end, bring one lost cart back from
last night's backup, and nothing else.
:::
:::

:::step{type=concept title="Two ways to remember: snapshots and a log"}
**RDB snapshots** (RDB stands for Redis database file). Every so often Redis writes a complete copy of its data to one
compact file, `dump.rdb`. It is like taking a photo of memory. A restarted Redis loads the photo, which is fast. The
catch: everything written **after** the last photo is lost in a crash. With a snapshot every five minutes, a crash can
lose up to five minutes of writes.

**AOF, the append-only file.** Redis appends **every write command** to a log file as it happens. A restarted Redis
replays the log from the start and ends up exactly where it was. Much less is lost in a crash, but the log is
bigger than a snapshot and slower to replay, so Redis compacts it now and then (rewriting it as a snapshot plus
the latest commands).

How much is lost with AOF depends on how often the log is pushed all the way to the disk, which is a separate
step called **fsync** (the operating system otherwise holds writes in memory for a while). The setting is
`appendfsync`:

| appendfsync | Pushed to disk | A power cut can lose | Cost |
|---|---|---|---|
| `always` | after every write | almost nothing | every write waits for the disk: much slower |
| `everysec` | once a second | about one second of writes | small; the usual choice |
| `no` | when the operating system decides | about the last 30 seconds | smallest |

:::diagram{name="persistence"}
RDB takes a snapshot now and then and loses what came after the last one; AOF logs every write and loses at most about a second.
:::

**What does a Redis do that nobody configured?** Only snapshots, and not very often:

| Setting | Default | In words |
|---|---|---|
| `appendonly` | `no` | no log of the writes |
| `save` | `3600 1 300 100 60 10000` | a snapshot after 3600 seconds if there was at least 1 change, after 300 seconds if there were at least 100, after 60 seconds if there were at least 10,000 |
| `appendfsync` | `everysec` | counts only when the log is on |

Read `save` in pairs: seconds, then changes. So a quiet Redis with its default settings can lose up to an hour of writes,
and a busy one still a minute. An empty `save` means that no snapshot is ever taken by itself. (Basket's Redis, the one you
have used so far, was started with the append-only file switched on.)

**Many teams run both**: AOF for minimal loss, and RDB files copied to another computer as backups. When both are on, a
restarting Redis reads the log, because it is the more complete of the two.

**Check yourself:** with `appendfsync everysec`, the server loses power. Roughly how much can be lost? (About the
last second of writes.)
:::

:::step{type=predict title="Guess first"}
:::question
Somebody switched persistence off while Redis was running, with `CONFIG SET appendonly no` and `CONFIG SET save ""`. A
customer fills a cart. Then the power fails, and Redis starts again. Is the cart still there?
:::
- [ ] Yes: Redis writes everything to disk just before it stops
- [ ] Yes: the setting only counts from the next restart on
- [x] No: nothing ever wrote it to disk
:::explain
With both off, the cart lived only in memory, and a power cut gives a program no time to write anything. `CONFIG SET` works
from the next command on, so the cart was never logged. The next step shows exactly that happening.
:::
:::

:::step{type=try title="Crash a Redis, and lose a cart" file="15-persistence/redis.conf" line="18-20"}
You cannot pull the plug on Basket's Redis, but you can have one of your own. The program is on your lab machine, and the
folder `15-persistence` holds a small file with its settings, `redis.conf`. The two lines that matter are at the end:
`save ""` (no snapshots) and `appendonly no` (no log). Start it:

```bash run
cd /workspace/15-persistence && redis-server redis.conf
```

It prints nothing and gives your terminal back at once: the server runs in the background now, on port 7000, and writes its
reports into the file `redis.log`. Talk to it with `redis-cli`, but say where it is: on this machine (`-h localhost`), at
port 7000 (`-p 7000`). Without these two, `redis-cli` goes to Basket's Redis, as always. Put a cart in:

```bash run
redis-cli -h localhost -p 7000 HSET cart:42 rice 2 dal 1
redis-cli -h localhost -p 7000 DBSIZE
```

```text
(integer) 2
(integer) 1
```

One key. Now pull the plug:

```bash run
pkill -9 redis-server
```

`pkill` ends the programs with that name on this machine, and `-9` means "at once, without asking". Your Redis gets no time
to tidy up, just as in a crash. (Basket's Redis runs on another machine, so nothing happens to it.) Start yours again, and
look for the cart:

```bash run
cd /workspace/15-persistence && redis-server redis.conf
sleep 1
redis-cli -h localhost -p 7000 DBSIZE
redis-cli -h localhost -p 7000 HGETALL cart:42
```

```text
(integer) 0
(empty array)
```

Everything is gone, and Redis does not even complain. As far as it knows, there never was a cart.
:::

:::step{type=try title="Crash it again, and keep the cart"}
Now the same crash with the log switched on. A setting that you type after the file's name wins over the file:

```bash run
pkill redis-server
sleep 1
cd /workspace/15-persistence && redis-server redis.conf --appendonly yes
```

The cart again, and the crash again, right after it:

```bash run
redis-cli -h localhost -p 7000 HSET cart:42 rice 2 dal 1
pkill -9 redis-server
```

```text
(integer) 2
```

Start it, and look:

```bash run
cd /workspace/15-persistence && redis-server redis.conf --appendonly yes
sleep 1
redis-cli -h localhost -p 7000 HGETALL cart:42
```

```text
1) "rice"
2) "2"
3) "dal"
4) "1"
```

The cart survived. Where was it? Look at the files:

```bash run
cd /workspace/15-persistence
ls appendonlydir
tail -n 10 appendonlydir/appendonly.aof.1.incr.aof
```

```text
appendonly.aof.1.base.rdb  appendonly.aof.1.incr.aof  appendonly.aof.manifest
$7
cart:42
$4
rice
$1
2
$3
dal
$1
1
```

The log is a folder with three files: a **base** file (a snapshot of everything up to the last compaction), an **incr**
file (short for "increment": the commands logged since then), and a small **manifest** that says which files belong together.
The end of the incr file shows what Redis logs: the command itself. Each `$7` says "the next word has 7 bytes". Replaying
the file means running these commands again, in order.

One honest remark. `pkill -9` ends the program, not the computer: what Redis had already handed to the operating system was
safe. In a real power cut the operating system dies too, and then up to a second of writes may be missing, because Redis
pushes the log to the disk once a second. That is the difference `appendfsync` makes.
:::

:::step{type=example title="Worked example: is this server safe to restart?"}
Before restarting any Redis, an engineer checks what will survive. `INFO persistence` holds the answer. Here are
its key lines on a server where persistence is on and a snapshot was just taken:

```text
rdb_changes_since_last_save:0
rdb_last_save_time:1798062509
rdb_last_bgsave_status:ok
aof_enabled:1
aof_last_bgrewrite_status:ok
```

Read them like a checklist:

1. `aof_enabled:1`: the append-only file is on, so every write is logged. The last line says that its latest compaction
   went well.
2. `rdb_last_bgsave_status:ok`: the last snapshot succeeded. If this says `err`, the disk may be full, and you
   must not restart until you know why.
3. `rdb_last_save_time`: when that snapshot finished, in seconds since 1970. Compare it with the present moment:
   `date +%s` prints it in the same unit. (Without any snapshot since Redis started, this is simply the time it started.)
4. `rdb_changes_since_last_save:0`: no writes since the snapshot, so even the snapshot alone is complete.

Now ask Basket's Redis the same question:

```bash run
redis-cli INFO persistence | grep -E "^(rdb_changes_since_last_save|rdb_last_save_time|rdb_last_bgsave_status|aof_enabled):"
redis-cli CONFIG GET save
```

```text
rdb_changes_since_last_save:1
rdb_last_save_time:1798062656
rdb_last_bgsave_status:ok
aof_enabled:0
1) "save"
2) ""
```

`aof_enabled:0`, and an empty schedule. Somebody wanted to "make Redis faster" and switched off everything that writes to
disk. Every change since then would be lost in a restart, and the first line counts them. This server is **not** safe to
restart. That is your job now.

(If it answers `aof_enabled:1` although you have not repaired anything yet: the lab's servers stop when you are away for a
while, and they start again with the log switched on. `basket-data 15` in the terminal puts this chapter's problem back.)
:::

:::step{type=task task=aof_on title="Your turn: log every write"}
Somebody has "made Basket's Redis faster": it writes nothing to disk any more. If it crashes now, every cart and every coin since the
last snapshot is gone. The team has decided what it can live with:

| What | What the team wants |
|---|---|
| after a crash | about **one second** of writes may be lost, and not more |
| a customer who writes | never has to wait for the disk |
| the shop | stays open: a restart now would lose everything that is only in memory |

Change Basket's Redis so that all three are true, **while it is running**. Redis will then also write down everything it already holds,
by itself, in the background.

(This is about Basket's Redis, so plain `redis-cli` is right, without `-h` and `-p`.) Look at your settings afterwards, and press
**Check**.
:::

:::step{type=concept title="Snapshots without stopping: BGSAVE"}
A snapshot of a big Redis can take seconds to write. If Redis stopped serving while it wrote, every snapshot
would be an outage. So it does something clever. `BGSAVE` (background save) **forks** the Redis process: the
operating system makes a child process that shares the parent's memory as it was at that instant. The child
writes that frozen picture to `dump.rdb`, while the parent carries on serving clients as usual.

Try it on your small Redis. `LASTSAVE` tells when the newest snapshot finished, in seconds since 1970:

```bash run
redis-cli -h localhost -p 7000 LASTSAVE
redis-cli -h localhost -p 7000 BGSAVE
sleep 1
redis-cli -h localhost -p 7000 LASTSAVE
```

```text
(integer) 1798062663
Background saving started
(integer) 1798062665
```

(Does it say "Could not connect"? Then it is not running any more. Start it as in the step "Crash it again, and keep the
cart".) `BGSAVE` answered at once, and a moment later `LASTSAVE` had moved on: a new snapshot is on disk, in the file
`dump.rdb` next to `redis.conf`.

There is also `SAVE`, without the BG. It writes the snapshot in the main process, and every client waits until it is done.
We measured both on this lab's Redis with 41 MB of data: `SAVE` stopped everybody for 0.73 seconds, while `BGSAVE` answered
after 1.5 milliseconds. Do not use `SAVE` on a live server.

The fork has a price, and `INFO persistence` names it:

```bash run
redis-cli -h localhost -p 7000 INFO persistence | grep rdb_last_cow_size
```

```text
rdb_last_cow_size:454656
```

**COW** is copy-on-write: when the parent changes a page of memory while the child is still writing, the operating
system must copy that page first, so both can see their own version. Here about half a megabyte had to be copied. On a big,
busy Redis this can be gigabytes, which is why chapter 14 said to leave memory headroom.
:::

:::step{type=task task=fresh_snapshot title="Your turn: a snapshot now, and a plan for the next ones"}
Every write is logged now. But a snapshot is what you copy into a backup, and the newest one of Basket's Redis is old. By itself, no other
would ever follow. The team wants both, and the shop must not stand still for a moment:

| A snapshot | When |
|---|---|
| the first one | now |
| the next ones, by themselves | after an hour, if there was at least 1 change |
| | after five minutes, if there were at least 100 changes |
| | after a minute, if there were at least 10,000 changes |

`LASTSAVE` and `INFO persistence` tell you when your snapshot was finished, and whether it went well. Then press **Check**.

It may happen that Redis refuses the snapshot with this answer:

```text
(error) ERR Another child process is active (AOF?): can't BGSAVE right now. Use BGSAVE SCHEDULE in order to schedule a BGSAVE whenever possible.
```

Then it is still busy writing the log that you have just switched on. Wait a few seconds and try again, or do what the
message says.
:::

:::step{type=try title="Make the settings last"}
What you have changed on Basket's Redis is in its memory only. `CONFIG SET` changes a **running** server, and the next
restart forgets it. That cuts both ways: whoever "made it faster" did not do it for good, but your repair is not for good
either.

A server that was started with a configuration file can write its running settings back into that file, with
`CONFIG REWRITE`. Your small Redis has such a file. So far it keeps a log only because you typed `--appendonly yes` each
time:

```bash run
cd /workspace/15-persistence
grep -E "^(save|appendonly) " redis.conf
redis-cli -h localhost -p 7000 CONFIG REWRITE
grep -E "^(save|appendonly) " redis.conf
```

```text
save ""
appendonly no
OK
save ""
appendonly yes
```

Before: `appendonly no`. After: `appendonly yes`. From now on a plain `redis-server redis.conf` keeps its log. (Open
`redis.conf` in the editor: the comments are still there, and Redis has added a few lines of its own at the end.)

Basket's Redis has no such file. The lab starts it with options, as you did with `--appendonly yes`, so there the same
command must fail:

```bash run
redis-cli CONFIG REWRITE
```

```text
(error) ERR The server is running without a config file
```

For a server like that, the settings belong into the command that starts it. In a company this is usually a Docker or
Kubernetes file.

**One trap**, and the official documentation warns about it too. A Redis that has only taken snapshots so far has its data
in `dump.rdb`, and no log yet. Now somebody writes `appendonly yes` into the file and restarts. With the log switched on, Redis
starts from the log, and there is none. We tried it with one cart in `dump.rdb`: after the restart, `DBSIZE` answered
`(integer) 0`. So do it in this order: first `CONFIG SET appendonly yes` on the running server, which writes everything into
a new log, and only then the file.

You do not need your small Redis any more. This stops it properly:

```bash run
redis-cli -h localhost -p 7000 SHUTDOWN
```
:::

:::step{type=try title="A backup that you have really restored"}
The log and the snapshots help when Redis **stops**. They do not help against a mistake. When somebody deletes a cart, the
deletion is a write like any other: a moment later it stands in the log, and the next snapshot has no cart either. And if the
disk dies, both die with it. For these two cases you need a **backup**: a copy from an earlier moment, kept on another
computer.

`redis-cli --rdb` asks a running server for a fresh snapshot, and writes it to a file on **your** machine. Give Basket's
Redis a cart, then take a backup:

```bash run
redis-cli HSET cart:77 eggs 12 bread 1
redis-cli --rdb /tmp/basket.rdb
```

```text
(integer) 2
sending REPLCONF capa eof
sending REPLCONF rdb-only 1
SYNC sent to master, writing bytes of bulk transfer until EOF marker to '/tmp/basket.rdb'
Transfer finished with success after 229 bytes
```

The last line is the one that counts. (`master` is the older word for the main server. Your file may be bigger: it holds all
the keys that are there.) Now the accident. Somebody deletes the wrong cart:

```bash run
redis-cli DEL cart:77
redis-cli HGETALL cart:77
```

```text
(integer) 1
(empty array)
```

Is the backup any good? You only know when you have read it. But never load an old backup into the running server to find
out. It would replace everything that has changed since. Give the file to a small server of your own, on port 7001:

```bash run
cd /tmp && redis-server --port 7001 --bind 127.0.0.1 --dir /tmp --dbfilename basket.rdb --save "" --daemonize yes --logfile restore.log
sleep 1
redis-cli -h localhost -p 7001 HGETALL cart:77
```

```text
1) "eggs"
2) "12"
3) "bread"
4) "1"
```

At its start, Redis loads the file that `--dir` and `--dbfilename` name, and there is the cart. (`--save ""` keeps this server
from ever writing over your backup.) One command copies the lost key back to Basket's Redis:

```bash run
redis-cli -h localhost -p 7001 MIGRATE redis 6379 cart:77 0 5000 COPY
redis-cli HGETALL cart:77
redis-cli -h localhost -p 7001 SHUTDOWN NOSAVE
```

```text
OK
1) "eggs"
2) "12"
3) "bread"
4) "1"
```

`MIGRATE` sends a key to another server: its host and port, the key, `0` for the first database there, and 5000 milliseconds
as the longest wait. `COPY` leaves the key here as well. So the cart is back, and nothing else in Basket's Redis was touched.

(Does the small server not answer? Look at the end of `/tmp/restore.log`. If it speaks of `AUX module data`, the documents of
chapter 5 are still in Basket's Redis, and this small server has neither JSON nor search. Type
`redis-cli FT.DROPINDEX idx:orders DD`, and take the backup once more.)
:::

:::step{type=task task=restore_cart title="Your turn: the cart of customer 58" file="15-persistence/redis.conf"}
Nine o'clock in the morning. A customer writes: "My cart was full last night, and now it is empty!" It is customer 58. Somebody has tidied up
in Basket's Redis by hand, and deleted one key too many.

Last night's backup lies in your folder: `/workspace/15-persistence/backup.rdb`. But since last night, the shop has gone on. So when you
are done, this must be true in Basket's Redis:

| Key | What must be true |
|---|---|
| `cart:58` | it is there again, exactly as it was last night |
| `cart:59` and `cart:60` | they are as they are now. These two customers have gone on shopping this morning |
| `coins:58` | as it is now. The customer has earned some coins since |
| `coupon:monsoon` | it is still not there. It ended at midnight, and the backup does not know that |
| everything else | nothing has changed, and nobody in the shop has noticed anything |

This time you choose the way. Nobody can tell you by heart what was in that cart, so the backup has to say it.

```bash run
ls -lh /workspace/15-persistence/backup.rdb
redis-cli HGETALL cart:58
redis-cli HGETALL cart:59
```

```text
-rw-r--r-- 1 learner learner 357 Dec 25 09:05 /workspace/15-persistence/backup.rdb
(empty array)
1) "bread"
2) "2"
3) "eggs"
4) "6"
5) "milk"
6) "1"
```

(No cart 59 either? Then you opened this chapter before the task was here. Type `basket-data 15`: it puts this morning into Redis.
It also sets the chapter's first two tasks back, and what you have passed stays passed.)

Did more come back than you wanted? `basket-data 15` sets the morning up again. Then press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `BGSAVE` not stop Redis from serving clients while it writes the snapshot?
:::
- [x] A child process writes the file, from a frozen picture of the memory
- [ ] It writes only in the short pauses between two commands
- [ ] It leaves out the keys that clients are using at that moment
:::explain
The child gets a frozen copy of memory to write out, so the main process carries on, and the snapshot holds every key as it
was at the moment of the fork. `SAVE` does the writing in the main process, and then everyone waits.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You fixed the persistence settings of a running server with `CONFIG SET`. What else is needed, so that they survive the
next restart?
:::
- [ ] Nothing: `CONFIG SET` stores a setting for good
- [x] Write them to the config file, for example with `CONFIG REWRITE`
- [ ] A `BGSAVE`, which puts data and settings into `dump.rdb`
:::explain
`CONFIG SET` changes only the running server, and `BGSAVE` saves data, not settings. `CONFIG REWRITE` writes the running
settings into the file the server was started with. A server without such a file gets them from the command that starts it.
:::
:::

:::step{type=design title="Design review"}
Durability is a trade-off you choose on purpose. Answer each in a few sentences.

:::ask{id=rdb_vs_aof}
Why would a team run both RDB snapshots and AOF, instead of only one of them?
:::

:::ask{id=fsync_always}
A payments team asks for `appendfsync always`. What do they gain, what does it cost, and is Redis the right place for that data?
:::
:::

:::step{type=deep-dive title="Go deeper: when the whole server is lost"}
**When the whole server is lost**, a new one must start with the backup. Remember the trap from the step before: with
`appendonly yes`, Redis starts from the log and does not look at `dump.rdb`. Since version 8.10 one line in the configuration
file goes around it: `preload-file rdb:/tmp/basket.rdb` loads exactly this file, whatever else is switched on. Take the line out
again after the first start. We left it in and restarted once more: Redis loaded the backup again, and everything written
since the restore was gone. (On an older server, start without the log and with the backup as `dump.rdb`, then switch the log on
with `CONFIG SET appendonly yes`.)

**How often, and where to?** Redis's own advice is a snapshot every hour, kept for two days, and one every day, kept for a month
or two. At least one copy a day goes to a place outside the building, such as the storage of a cloud provider. And restore one
now and then, as you have just done. A backup that nobody has ever read is only a hope.
:::

:::step{type=recap}
You can now:

- explain RDB snapshots and the append-only file, what each loses in a crash, and what Redis does by default;
- choose an `appendfsync` setting from how much loss is acceptable, and know why `everysec` is the usual one;
- check whether a server is safe to restart from `INFO persistence`;
- take a snapshot without blocking with `BGSAVE`, read and write a `save` schedule, and make settings survive a restart with
  `CONFIG REWRITE`;
- take a backup with `redis-cli --rdb`, look into it with a small server, and bring one lost key or a whole server back.

Next, chapter 16: a second Redis that copies the first, and spreading data over many servers.

:::photo{src="/lesson-images/redis/redis-15-notes.webp" alt="Handwritten notes about persistence: RDB: a snapshot now and then; AOF: every write logged; everysec: lose about 1 second; BGSAVE forks, no waiting; CONFIG REWRITE keeps settings" ai="true"}
One page of notes for this chapter.
:::
:::
