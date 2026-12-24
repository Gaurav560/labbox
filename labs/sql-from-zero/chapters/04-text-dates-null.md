:::step{type=story title="Find every Patil, and every night bus"}
Two requests land on your desk on the same morning. The support team: "A Mr Patil called about a refund but did
not leave his first name. How many Patils do we have?" And the operations team: "Which trips leave at night on 15
November? We need to check the drivers' rest hours."

Neither is an exact match on a whole value. The first is about **part** of a text ("ends in Patil"). The second
is about a **stretch** of time ("on this day, from 9 pm on"). And while you look at the passengers, you will
meet the strangest value in SQL: **NULL**, which means "unknown", and which breaks the rules you have learned so far
in a very particular way.

:::mission
Find the trips that leave at 9 pm or later on 15 November, and count the passengers who never gave an email address.
:::
:::

:::step{type=concept title="Text: patterns with LIKE"}
`=` compares whole values. To match **part** of a text, use `LIKE` with a pattern. In a pattern, `%` means "any
characters, any number of them, even none", and `_` means "exactly one character". Open psql, and look for the passengers
whose name begins with `Asha`:

```bash run
psql
```

```sql
SELECT id, name FROM passengers WHERE name LIKE 'Asha%' ORDER BY id LIMIT 4;
```

```text
 id |    name
----+-------------
 20 | Asha Gupta
 40 | Asha Desai
 60 | Asha Sharma
 80 | Asha Gupta
(4 rows)
```

`'Asha%'` means "starts with Asha". `'%Patil'` means "ends with Patil", and `'%an%'` means "has the letters an somewhere
in it".

Like `=`, `LIKE` cares about capital letters. Here the P is a small one, and nobody is found:

```sql
SELECT COUNT(*) FROM passengers WHERE name LIKE '%patil';
```

```text
 count
-------
     0
(1 row)
```

`ILIKE` (a Postgres extra; the I is for "insensitive") does not care about capitals:

```sql
SELECT COUNT(*) FROM passengers WHERE name ILIKE '%patil';
```

```text
 count
-------
   133
(1 row)
```

133 passengers: that is the answer for the support team, and too many to find Mr Patil without his first name.

`LIKE` is for text only. Numbers have `<` and `>`, and dates have better tools of their own, two steps from here.

**Check yourself:** which names does `LIKE '_avi%'` match? (Names whose second, third and fourth letters are
"avi", like Ravi Khan: one character, then "avi", then anything.)
:::

:::step{type=concept title="Text: take it apart, clean it, join it"}
A **function** takes the values between its brackets and gives a new one back. The table itself does not change: only what you
see does. `upper` turns a text into capitals, `length` counts its characters, and `||` joins texts together:

```sql
SELECT upper(name) AS upper, length(name) AS length, name || ', ' || state AS label FROM cities WHERE id = 1;
```

```text
 upper | length |       label
-------+--------+-------------------
 PUNE  |      4 | Pune, Maharashtra
(1 row)
```

These are the ones you will need most:

| Function | What it gives back | Example | Result |
|---|---|---|---|
| `upper`, `lower` | all capitals, all small letters | `lower('PUNE')` | `pune` |
| `initcap` | every word with a capital first letter | `initcap('ravi KHAN')` | `Ravi Khan` |
| `trim` | the text without spaces at its two ends | `trim('  Pune ')` | `Pune` |
| `replace` | every first text changed into the second | `replace('98000-23757', '-', '')` | `9800023757` |
| `split_part` | one piece, after cutting at a separator | `split_part('Ravi Khan', ' ', 2)` | `Khan` |
| `left`, `right` | so many characters from the start, the end | `right('9800023757', 3)` | `757` |
| `substring` | characters from the middle | `substring('9800023757' FROM 5 FOR 3)` | `023` |

Two of them at work. The help desk's screen may show a passenger's first name, and only the end of the phone number:

```sql
SELECT id, split_part(name, ' ', 1) AS first_name, '*******' || right(phone, 3) AS phone
FROM passengers WHERE id BETWEEN 1 AND 3 ORDER BY id;
```

```text
 id | first_name |   phone
----+------------+------------
  1 | Arjun      | *******919
  2 | Anjali     | *******838
  3 | Ravi       | *******757
(3 rows)
```

And a function can stand inside another one. The inner one works first, and hands its result to the outer one. Here is a name
that somebody typed in a hurry, before and after:

```sql
SELECT '  ravi KHAN ' AS typed, initcap(trim('  ravi KHAN ')) AS cleaned,
       length('  ravi KHAN ') AS before, length(trim('  ravi KHAN ')) AS after;
```

```text
    typed     |  cleaned  | before | after
--------------+-----------+--------+-------
   ravi KHAN  | Ravi Khan |     12 |     9
(1 row)
```

The spaces are what makes such data dangerous: you do not see them, and `=` does. In chapter 10 you load a list that people
typed by hand, and clean it with exactly these functions.
:::

:::step{type=example title="Worked example: dates and times"}
`departs_at` is a **timestamp**: a date and a time together, like `2026-11-01 21:30:00`. Postgres can take one
apart, shift it, and compare it:

```sql
SELECT id, departs_at, departs_at::date AS day, extract(hour FROM departs_at) AS hour
FROM trips ORDER BY id LIMIT 3;
```

```text
 id |     departs_at      |    day     | hour
----+---------------------+------------+------
  1 | 2026-11-01 09:00:00 | 2026-11-01 |    9
  2 | 2026-11-01 13:15:00 | 2026-11-01 |   13
  3 | 2026-11-01 21:30:00 | 2026-11-01 |   21
(3 rows)
```

1. `departs_at::date` **casts** (converts) the timestamp to just its date. `::` is Postgres's way of saying
   "turn this into that type". Other databases want the longer form, `CAST(departs_at AS date)`. Postgres knows both.
2. `extract(hour FROM departs_at)` takes out one part: the hour. `day`, `month`, `dow` (day of the week) and
   others work the same way.

An **interval** is a length of time, and you can add it to a timestamp. Trip 15, from Pune to Bengaluru, leaves at 21:30
and takes about 14 hours:

```sql
SELECT id, departs_at, departs_at + interval '14 hours' AS arrives_about FROM trips WHERE id = 15;
```

```text
 id |     departs_at      |    arrives_about
----+---------------------+---------------------
 15 | 2026-11-01 21:30:00 | 2026-11-02 11:30:00
(1 row)
```

It crosses midnight into 2 November, and Postgres handles that for you.

To compare, write a timestamp as text in the form `'YYYY-MM-DD HH:MM'` (year, month, day, then hours and minutes on a
24-hour clock). Postgres turns the text into a timestamp. A date alone means the first moment of that day, midnight.

The cleanest way to ask for a stretch of time is a **half-open range**: **from** its start, **up to but not including**
its end. How many trips left on 10 November?

```sql
SELECT COUNT(*) FROM trips
WHERE departs_at >= '2026-11-10' AND departs_at < '2026-11-11';
```

```text
 count
-------
    16
(1 row)
```

That catches every moment of 10 November, from midnight to the last fraction of a second, and nothing of the 11th. The
limits can have a time in them too. Here are that day's morning trips, from 06:00 and before 10:00:

```sql
SELECT id, departs_at FROM trips
WHERE departs_at >= '2026-11-10 06:00' AND departs_at < '2026-11-10 10:00'
ORDER BY departs_at, id;
```

```text
 id  |     departs_at
-----+---------------------
 150 | 2026-11-10 06:30:00
 156 | 2026-11-10 06:30:00
 145 | 2026-11-10 09:00:00
 151 | 2026-11-10 09:00:00
 157 | 2026-11-10 09:00:00
(5 rows)
```
:::

:::step{type=concept title="Dates: cut, write out, subtract"}
Three more tools turn a timestamp into what a report or a ticket needs. Trip 42, seen three ways:

```sql
SELECT departs_at, date_trunc('week', departs_at)::date AS week_from, date_trunc('month', departs_at)::date AS month_from,
       to_char(departs_at, 'Dy DD Mon, HH24:MI') AS on_the_ticket
FROM trips WHERE id = 42;
```

```text
     departs_at      | week_from  | month_from |   on_the_ticket
---------------------+------------+------------+-------------------
 2026-11-03 22:45:00 | 2026-11-02 | 2026-11-01 | Tue 03 Nov, 22:45
(1 row)
```

- **`date_trunc` cuts a timestamp down** to the start of its week, month, day or hour. Every trip of November gets the same
  `month_from`, 1 November, and every trip of one week the same Monday. That is how "per week" and "per month" are done:
  chapter 6 counts rows that share such a value.
- **`to_char` writes a timestamp out** as text, in the form you describe: `Dy` is the short name of the day, `DD` the day,
  `Mon` the month, `HH24:MI` the time. Use it at the very end, for people. A text like `Tue 03 Nov` no longer sorts or
  compares as a date.

And two timestamps can be **subtracted**. The result is an interval, a length of time. Booking 936 is a seat on trip 42. How
long before the departure was it made?

```sql
SELECT id, booked_at, timestamp '2026-11-03 22:45' - booked_at AS before_departure FROM bookings WHERE id = 936;
```

```text
 id  |      booked_at      | before_departure
-----+---------------------+------------------
 936 | 2026-10-21 10:06:00 | 13 days 12:39:00
(1 row)
```

With two dates instead of two timestamps, the result is simply a number of days:

```sql
SELECT date '2026-12-25' - date '2026-11-15' AS days;
```

```text
 days
------
   40
(1 row)
```

(The word `timestamp` or `date` in front of a text says what it is. In a comparison with a column you may leave it out, because
Postgres sees the column's type.)
:::

:::step{type=predict title="Guess first"}
:::question
Some passengers never gave an email address, so their `email` is empty. What does
`SELECT COUNT(*) FROM passengers WHERE email = NULL` return?
:::
- [x] 0
- [ ] The number of passengers without an email
- [ ] An error
:::explain
Anything compared with NULL using `=` is not true, not even NULL itself. So no row passes the condition and the
count is 0, silently. The next step shows why, and the right way: `IS NULL`.
:::
:::

:::step{type=try title="Meet NULL"}
Look at four passengers. One of them has nothing in `email`:

```sql
SELECT id, name, email FROM passengers WHERE id BETWEEN 5 AND 8 ORDER BY id;
```

```text
 id |     name     |     email
----+--------------+----------------
  5 | Farhan Gupta | p5@example.com
  6 | Meera Nair   | p6@example.com
  7 | Ishaan Iyer  |
  8 | Kavya Pillai | p8@example.com
(4 rows)
```

Ishaan's email is **NULL**: not an empty text, not zero, but "no value; unknown". SQL treats unknown honestly: is
an unknown email equal to an unknown email? Nobody knows. So comparisons with NULL give neither true nor false, but
**unknown**, and `WHERE` keeps only rows where the condition is **true**:

```sql
SELECT NULL = NULL AS equal, NULL IS NULL AS is_null, 1 + NULL AS sum;
```

```text
 equal | is_null | sum
-------+---------+-----
       | t       |
(1 row)
```

`NULL = NULL` is unknown (shown as empty), and even `1 + NULL` is NULL: one plus an unknown number is unknown.
Only `IS NULL` (and `IS NOT NULL`) give a real answer: `t`, true.

This is how the mistake looks in a real question. There is no error and no warning, only a wrong number:

```sql
SELECT COUNT(*) FROM passengers WHERE email = NULL;
```

```text
 count
-------
     0
(1 row)
```

And this is the test that works. The first four passengers without an email:

```sql
SELECT id, name FROM passengers WHERE email IS NULL ORDER BY id LIMIT 4;
```

```text
 id |      name
----+----------------
  7 | Ishaan Iyer
 14 | Pooja Reddy
 21 | Arjun Nair
 28 | Kavya Kulkarni
(4 rows)
```
:::

:::step{type=task task=night_trips title="Your turn: the night buses of 15 November"}
Operations needs to check the drivers' rest hours. In `04-text-dates-null/q1.sql`, list every trip that leaves
**at 21:00 or later on 15 November 2026**: its `id` and `departs_at`, earliest first. Several buses leave at the same
minute, so give equal times a tie-breaker: the lowest `id` first (chapter 3).

The morning trips of 10 November are your model. Work out the two limits before you type:

1. **From when?** The first moment that counts is 21:00 on the 15th, and a bus that leaves at exactly 21:00 belongs in the
   list.
2. **Until when?** The list stops where 15 November stops. What is the first moment that no longer belongs to that day?

You are done when you see eight trips: three at 21:30 (227, 233 and 239), three at 22:45 and two at 23:30.

```bash run
cd /workspace/04-text-dates-null && psql -f q1.sql
```

The usual slips:

- **Only the first limit.** Then every later day comes too, and Check says that the 15th needs an end.
- **`departs_at = '2026-11-15'`** means exactly midnight, and gives 0 rows.
- **A date without quotes.** `departs_at >= 2026-11-15` fails with
  `operator does not exist: timestamp without time zone >= integer`: Postgres worked out 2026 minus 11 minus 15 and got a number.
- **The day first.** `'15-11-2026'` fails with `date/time field value out of range`. The year comes first: `'2026-11-15'`.
- **`departs_at LIKE '2026-11-15%'`** fails too. `LIKE` is for text, and a timestamp is not a text.
- **No tie-breaker.** When we sorted by the time alone, the three 21:30 trips came back as 233, 227, 239, and Check said
  `the right rows, in the wrong order`. Equal times need the `id` to decide.
- **`<= '2026-11-16'`** gives the same eight trips today, because no bus leaves at exactly midnight. Check adds such a bus
  for a moment, and then it would be in your list. Use `<` for the end.

Press **Check**.
:::

:::step{type=concept title="Living with NULL: COUNT and COALESCE"}
NULL changes how some functions behave, and you need to know two of them.

**`COUNT(*)` counts rows; `COUNT(column)` counts values that are not NULL:**

```sql
SELECT COUNT(*), COUNT(email) FROM passengers;
```

```text
 count | count
-------+-------
  2000 |  1715
(1 row)
```

2,000 passengers, 1,715 emails. The difference is exactly the passengers without one. (The functions that add up and
average, `SUM` and `AVG`, skip NULLs too, which is usually what you want. You meet them in chapter 6.)

**`COALESCE` replaces NULL with something you choose**: it returns the first of its arguments that is not NULL.
For a report that should never show a blank:

```sql
SELECT id, name, COALESCE(email, '(no email)') AS email FROM passengers WHERE id BETWEEN 6 AND 8 ORDER BY id;
```

```text
 id |     name     |     email
----+--------------+----------------
  6 | Meera Nair   | p6@example.com
  7 | Ishaan Iyer  | (no email)
  8 | Kavya Pillai | p8@example.com
(3 rows)
```

Unknown spreads, and that sets two traps. The first: **a text joined with a NULL is NULL**, the whole of it. Ishaan's line is
empty, though his name is known:

```sql
SELECT id, name || ', ' || email AS label, name || ', ' || COALESCE(email, 'no email') AS better
FROM passengers WHERE id BETWEEN 6 AND 8 ORDER BY id;
```

```text
 id |            label             |            better
----+------------------------------+------------------------------
  6 | Meera Nair, p6@example.com   | Meera Nair, p6@example.com
  7 |                              | Ishaan Iyer, no email
  8 | Kavya Pillai, p8@example.com | Kavya Pillai, p8@example.com
(3 rows)
```

The second trap is `NOT IN`. Seven of the eight cities are not in Goa. Now put a NULL into the list:

```sql
SELECT COUNT(*) FROM cities WHERE state NOT IN ('Goa', NULL);
```

```text
 count
-------
     0
(1 row)
```

Zero. The condition asks "is this state different from Goa, **and** different from something unknown?". Nobody can say yes to
the second half, so no row passes. You would never type a NULL into a list, but a list can also come from another table
(chapter 7), and then one missing value in there is enough.

The rule to remember: **NULL means unknown, so test it with `IS NULL`, count around it with `COUNT(column)`, and
fill it in with `COALESCE`.** Where NULL is not allowed at all, the table says so: `NOT NULL` in `\d passengers` is
on every column except `email`. Chapter 9 shows how to set that rule yourself.
:::

:::step{type=task task=missing_emails title="Your turn: passengers without an email"}
The marketing team wants to know how many passengers they cannot email. In `04-text-dates-null/q2.sql`, return
**how many passengers have no email address**: one number.

You need two things you have already used, together in one query: the function that counts rows, and the only test that
finds a missing value. You can check the number yourself before you press Check: it must be 2,000 minus 1,715.

```bash run
cd /workspace/04-text-dates-null && psql -f q2.sql
```

The usual slips:

- **`email = NULL`** gives 0 with no error, and Check says that it compares with NULL using `=`.
- **`COUNT(email)`** counts the emails that **are** there: 1,715.
- **`COUNT(email)` with `WHERE email IS NULL`** gives 0. The `WHERE` is right and keeps the passengers without an email. Then
  `COUNT(email)` looks for emails among them, and there are none. Count the rows, with `COUNT(*)`.
- **`email = ''`** looks for an empty text. That is a real value, not NULL, and nobody has it: 0.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which condition finds every trip on 1 November, whatever the time?
:::
- [ ] `departs_at = '2026-11-01'`
- [x] `departs_at >= '2026-11-01' AND departs_at < '2026-11-02'`
- [ ] `departs_at >= '2026-11-01' AND departs_at <= '2026-11-02'`
:::explain
`= '2026-11-01'` means exactly midnight, so it misses every real trip. With `<=`, the end is part of the range, so a trip
at exactly midnight on the 2nd would be found too (`BETWEEN` has the same problem). The half-open range is exactly one
day.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A table has 100 rows; 30 of them have NULL in `phone`. What do `COUNT(*)` and `COUNT(phone)` return?
:::
- [ ] 100 and 100
- [ ] 70 and 70
- [x] 100 and 70
:::explain
`COUNT(*)` counts rows; `COUNT(phone)` counts the values that are there.
:::
:::

:::step{type=deep-dive title="Go deeper: time zones, and NULL's three-valued logic"}
**Time zones.** Safar's `departs_at` is a `timestamp` without a time zone: what a clock on the wall in India shows. Apps that
serve several countries use `timestamptz` (timestamp with time zone). It stores the moment itself, and `AT TIME ZONE` shows
it on the clocks of any place. A bus leaves Pune at 21:00. What does a clock in Dubai say at that moment?

```sql
SELECT timestamptz '2026-11-15 21:00 Asia/Kolkata' AT TIME ZONE 'Asia/Dubai' AS in_dubai;
```

```text
      in_dubai
---------------------
 2026-11-15 19:30:00
(1 row)
```

A rule many teams follow: store moments as `timestamptz`, and convert them to local time only when showing them.

**Three-valued logic.** With NULL, conditions have three possible results: true, false and unknown. `NOT unknown`
is still unknown, which is why `WHERE NOT (email = 'x')` also skips the NULL emails. `true OR unknown` is true
(one side is enough), but `true AND unknown` is unknown. When a query with NULLs surprises you, work through it
with these three values.

**Faster text search.** An index (chapter 12) can help `LIKE 'Asha%'` ("starts with"), but not every index does. Safar's
database sorts text by the rules of a language, and for that kind of database the index has to be made for patterns, with
the words `text_pattern_ops` after the column's name. No such index helps `LIKE '%Patil'` ("ends with"), so Postgres reads
every row. For searching inside text quickly, it has full-text search and trigram indexes (the `pg_trgm` extension).
:::

:::step{type=recap}
You can now:

- match part of a text with `LIKE` and `ILIKE`;
- clean a text, take it apart and join it with `trim`, `initcap`, `replace`, `split_part`, `right` and `||`;
- take dates and times apart with `::date` and `extract`, add an `interval`, and ask for one day with a half-open range;
- cut a timestamp to its week or month with `date_trunc`, write it out with `to_char`, and subtract two of them;
- explain NULL as "unknown", and test it with `IS NULL`, never `= NULL`;
- count around NULLs with `COUNT(column)`, fill them in with `COALESCE`, and watch out for them in `||` and `NOT IN`.

That completes Part 1. Next, Part 2 starts with chapter 5: joining tables together.

:::photo{src="/lesson-images/sql/sql-04-notes.webp" alt="Handwritten notes about text, dates and null: LIKE 'Asha%', ILIKE ignores case; one day: >= day AND < next day; NULL = unknown; IS NULL, never = NULL; COALESCE fills in a NULL" ai="true"}
One page of notes for this chapter.
:::
:::
