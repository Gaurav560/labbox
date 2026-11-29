:::step{type=story title="02:04, two alerts at once"}
Your first night on call alone. Nandini is on a train with no signal until 08:00. At 02:04 the pager fires twice:

```text
[gridpay] CRITICAL  recharge timeouts: meter 4242 (2 in the last 5 minutes)
[gridpay] WARNING   History tab p95 latency above 2 s
```

Two alerts, maybe one cause, maybe two. Twenty chapters ago you would have restarted the server and hoped. Tonight
you have a method: look at what the database is doing, follow the evidence, fix the smallest thing that restores
service, then make sure it cannot happen this way again, and write it down.

:::mission
Restore service (unblock the recharges, make the History tab fast without blocking writes); then add the safeguards
that would have prevented tonight, and write the incident report.
:::
:::

:::step{type=concept title="The first five minutes: a triage runbook"}
A **runbook** is the list you follow when you are tired and the pager is loud. Every line is a chapter of this course:

| Question | Where to look | Chapter |
|---|---|---|
| Who is connected, what is running, what waits? | `pg_stat_activity`: state, wait_event, `pg_blocking_pids` | 1, 12 |
| Is something holding locks? | `pg_locks`, sessions `idle in transaction` | 12, 13 |
| Which statements use the time? | `pg_stat_statements` by total and mean time | 8 |
| Why is that statement slow? | `EXPLAIN (ANALYZE, BUFFERS)`, estimates against actual rows | 5, 6, 7 |
| Is the server out of something? | connections against `max_connections`, temp files, disk | 4, 15 |
| Is cleanup held back? | the oldest `backend_xmin`, slots' `xmin`, `n_dead_tup` | 14, 18 |
| Is the data safe if I must act boldly? | the last tested backup, the WAL archive | 16, 17 |

And three rules: change one thing at a time; prefer the gentlest tool that works (chapter 1); and note the time of
everything you see and do, for the report.
:::

:::step{type=try title="What the database says at 02:05"}
The first two questions, captured on tonight's database:

```text
 pid  |   usename    | application_name |        state        | wait_event_type | blocked_by |                       query
------+--------------+------------------+---------------------+-----------------+------------+----------------------------------------------------
 2643 | postgres     | psql-support     | idle in transaction | Client          | {}         | UPDATE wallets SET balance_paise = balance_paise +
 2648 | recharge_api | recharge-api     | active              | Lock            | {2643}     | UPDATE wallets SET balance_paise = balance_paise +
 2649 | recharge_api | recharge-api     | active              | Lock            | {2648}     | UPDATE wallets SET balance_paise = balance_paise +
```

and the third:

```text
 calls | total_ms | mean_ms |                             left
-------+----------+---------+--------------------------------------------------------------
   200 |     7021 |   35.11 | SELECT id, amount_paise, channel, status, created_at FROM re
```

Two separate problems, and the evidence for each:

1. A **lock chain** (chapter 12, at the row level of chapter 11): two recharges for meter 4242 wait, the first for
   2643, the second for the first. 2643 is a support engineer's psql session, `idle in transaction` with an UPDATE of
   that wallet: a manual fix begun at 01:40 and never committed.
2. A **slow statement** (chapters 5 and 8): the History tab's query, 35 ms on average where chapter 5 measured 0.035.
   `EXPLAIN ANALYZE` for one meter shows a `Seq Scan on recharges`; `\d recharges` shows no index on `meter_id`. The
   change log has the reason: an "unused index clean-up" at 22:00.

Neither is a reason to restart the server. A restart would also have ended 2643, and every other session with it, and
the History tab would still be slow afterwards.
:::

:::step{type=task task=capstone_fix title="Your turn: restore service" file="20-capstone/fix.sql" line="3"}
Write `fix.sql` and run it. You know both fixes; the lesson gives no commands this time.

Before you run anything, decide and write down:

1. Which session do you end, and why does `pg_cancel_backend` not work on it?
2. Which index does the History tab need, so that it also avoids the sort (chapter 5)?
3. How do you build it without blocking the recharges that are about to flow again?

Then check your work as you did in the chapters: `blocked_by` empty, a test recharge for 4242 (in a transaction you roll
back), and the History plan an index scan.

Press **Check**. It tries a recharge for 4242 with a 2-second lock timeout, and the History query for three meters.
:::

:::step{type=concept title="After the fire: prevention"}
Service is back at, say, 02:15. On-call work is not finished: tonight's causes will come back unless something
changes. Good prevention removes the *class* of problem, not just tonight's instance:

- A forgotten transaction can freeze a row (tonight), a table (chapter 12) or vacuum (chapter 14). One setting ends
  them all: `idle_in_transaction_session_timeout` on the database (chapter 12).
- A recharge that hangs is worse than a recharge that fails: the app cannot tell the consumer anything, and the hung
  connection holds a pool slot (chapter 15). `lock_timeout` on the `recharge_api` role makes it fail after a few
  seconds with `canceling statement due to lock timeout`, so the app can retry or report.
- The index clean-up needs a process (chapter 5's quick check): a month of scan counts, `stats_reset` checked, and a
  review. That is daylight work, written in the report, not a setting.

Then the **incident report**. Its job is to make the team better, not to find someone to blame: the support engineer
did what the tools allowed; the tools should not have allowed it. Four sections are enough: what happened when
(timeline), why (cause), what you changed (fix), and what stops it next time (prevention).
:::

:::step{type=task task=capstone_prevent title="Your turn: prevent, and write it down" file="20-capstone/prevent.sql" line="3-4"}
Write `prevent.sql`, run it, and write `report.md`.

Step by step:

1. In `prevent.sql`: the database timeout for idle transactions (one minute), and a lock timeout of a few seconds
   on the `recharge_api` role. Run it.
2. Check them in new sessions: `SHOW idle_in_transaction_session_timeout;`, and
   `PGUSER=recharge_api psql -c "SHOW lock_timeout"`.
3. In `report.md`, replace each TODO with a few sentences: your timeline (the times you noted), the two causes and the
   evidence for each, what you changed and how you verified it, and what should change in daylight.

Press **Check**. It reads both settings and your report's four sections.
:::

:::step{type=history title="On call, and blameless reports"}
The words come from medicine and from operations teams, and the practice was shaped by the big web companies. In 2016,
Google published "Site Reliability Engineering", a book about how it runs production systems, including on-call
rotations, runbooks and **blameless postmortems**: reports that look for the conditions that made a mistake easy,
instead of the person who made it. GitLab's public report of its 2017 night (chapter 16) is a famous example.

Postgres itself grew from the same lessons: `idle_in_transaction_session_timeout` (2016), `lock_timeout` (2013),
`pg_blocking_pids` (2016) and `pg_stat_statements`' normalisation (2012) were all added by people who had been woken up
at 2 a.m. by exactly the incidents in this course.
:::

:::step{type=concept title="What you can do now"}
Twenty nights ago you looked at `pg_stat_activity` for the first time. Since then:

| Part | You learned to |
|---|---|
| How Postgres works (1 to 4) | read sessions and processes, pages and row versions, the WAL and durability, and where every setting comes from |
| Fast queries (5 to 9) | read plans, fix estimates, choose B-tree, partial, BRIN, GIN and covering indexes, find the worst query and N+1, partition by time |
| Concurrency (10 to 15) | use transactions and constraints, isolation levels and retries, untangle lock queues and deadlocks, keep vacuum working, pool connections |
| Keeping it alive (16 to 20) | test backups, recover to the second, run a replica, give each role exactly what it needs, and handle a real incident |

That is the daily work of a database engineer on call, on the same Postgres that runs banks, governments and power
companies.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
At 02:05, before knowing anything, why not restart the database server to clear "whatever it is"?
:::
- [ ] Restarts are always safe
- [x] It ends every session and recharge in progress, loses the evidence, takes minutes, and fixes neither the missing index nor the habit that left a transaction open
- [ ] Postgres cannot be restarted
:::explain
A restart treats symptoms by force. Looking first took five minutes and found two precise fixes, each a single
statement, with no downtime.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What makes an incident report useful?
:::
- [ ] Naming who made the mistake
- [x] A clear timeline, the real causes with their evidence, and changes that make the same failure impossible or harmless
- [ ] Being as short as possible
:::explain
The best prevention items remove the conditions (an open transaction can now last one minute, not six hours) rather
than asking people to be more careful.
:::
:::

:::step{type=deep-dive title="Go deeper: beyond this course"}
**Monitoring.** Everything you queried by hand tonight belongs on a dashboard with alerts: tools such as
`postgres_exporter` with Prometheus and Grafana, or `pganalyze` and similar services, read the same views.

**Upgrades.** Postgres releases a major version every year: `pg_upgrade` (minutes, with `--link`) or logical
replication (near-zero downtime) move a server between them. Test on a restored backup first (chapter 16).

**High availability.** Patroni and similar tools combine chapter 18's replicas with automatic failover.

**The manual.** Every chapter of this course followed the PostgreSQL documentation at postgresql.org/docs: it is one
of the best manuals in software, and the place to go next.
:::

:::step{type=recap}
You can now:

- triage a live incident with a runbook: activity and locks, top statements, plans, resources, cleanup, safety;
- separate two causes that show up at once, and fix each with the smallest safe change;
- prevent a class of failure with timeouts on the database and on roles;
- write a blameless incident report: timeline, cause, fix, prevention.

That is the end of "Postgres on call". The pager is yours.
:::
