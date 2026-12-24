:::step{type=story title="Read access, and a warning"}
The export tells you about claims. To decide a claim, Claimdesk also needs the **policy**: who is insured, which vehicle,
from when to when, for how much, and the **deductible** (the part of every claim the customer pays themselves, Rs 1,000
for a two-wheeler at Deccan Shield).

Policies live in Deccan Shield's database. After a week of forms, their IT team gives you a read-only copy to build
against, in your project as `data/policies.db`, with a warning from the database administrator, Rahul: "Read-only.
Parameterised queries only. The last vendor's code let a customer's name break a report."

In this chapter you ask the database two questions Claimdesk needs every day: "which policy is behind this claim?" and
"which claims arrived after their policy had ended?". You will also see, for real, what Rahul was warning about.

:::mission
Join claims to policies in SQL, safely, with the claim id passed as a parameter, and find the claims on lapsed policies
in one query.
:::
:::

:::step{type=concept title="Two tables, joined by a key" file="05-customer-database/db.py" line="6-10"}
The database has two **tables** (a table is a grid of rows and named columns):

| Table | One row is | Columns |
|---|---|---|
| `policies` | an insurance policy | `policy_no`, `holder`, `vehicle_reg`, `vehicle`, `start_date`, `end_date`, `sum_insured`, `deductible` |
| `claims` | a claim | `claim_id`, `policy_no`, `received_at`, `amount_rs`, `status` |

The claim does not repeat the policy's details. It stores only `policy_no`, a **key** that points to one row in
`policies`. To see a claim with its policy, you **join** the two tables on that key.

Here is a join in a library's database. A `loans` row says who took which book, and points to one row in `books`:

```sql
SELECT b.*
FROM loans l
JOIN books b ON b.book_id = l.book_id
WHERE l.loan_id = 'L-204';
```

- `SELECT` names the columns that you want back, and `FROM` the table to start with.
- `loans l` and `books b` give each table a short name (an **alias**).
- `JOIN ... ON` matches each loan to the book whose `book_id` equals the loan's.
- `b.*` means every column of the book, and none of the loan's.
- `WHERE` keeps only the loan you asked for.

Before you go on, look at the two tables above and ask: which column do `claims` and `policies` share? (`policy_no`.)

The `connect` function (lines 6 to 10) opens the file with `mode=ro`, **read-only**. Claimdesk reads the customer's
records; it never changes them. We tried a write to be sure:

```text
OperationalError: attempt to write a readonly database
```

That is the database itself refusing, not just a promise in your code.
:::

:::step{type=history title="SQL, and the night it learned to lie"}
:::before{title="Before: programs that walked the files"}
Before relational databases, programs read data by following the physical structure of files and pointers, written
for each question. A new question meant new code.
:::

In 1970, Edgar F. Codd, a mathematician at IBM, described the **relational model**: data as tables, and questions asked
by describing the result you want. Libraries had worked with the same idea for a century: a drawer of index cards,
each card pointing to where the real thing lives. A card is a row; the call number on it is a key; walking from the
card to the shelf is a join.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-card-catalog.webp" alt="Long rows of wooden cabinets with many small drawers of index cards in a library room, one drawer pulled out." credit="Michael Holley (Swtpc6800)" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Copyright_Card_Catalog_Files.jpg"}
The copyright card catalogue at the Library of Congress, Washington DC: millions of records, each pointing elsewhere.
:::

Codd's tables made that idea mathematical. IBM researchers Donald Chamberlin and Raymond Boyce then designed a language for
those questions, first called SEQUEL, later **SQL**. It is still how most of the world's business data is queried.

The danger arrived with the web. On 25 December 1998, a security researcher writing as "rain.forest.puppy" (Jeff
Forristal) described in the magazine *Phrack* how text typed into a web form could change the SQL a program built from
it. This became known as **SQL injection**. Injection is still on the OWASP Top 10, the best known list of security risks in web
applications: it stands at number 5 in the 2025 edition.

:::solved
Send values to the database separately from the SQL text (parameters), so a value can never become a command.
:::

:::timeline
- **1970** Codd publishes the relational model.
- **1974** Chamberlin and Boyce describe SEQUEL, which becomes SQL.
- **1998** SQL injection is described publicly in Phrack.
- **2007** The comic xkcd 327 makes "Bobby Tables" the most famous example.
:::

:::funfact
In xkcd 327, "Exploits of a Mom", a school's database is wiped because a student is named
`Robert'); DROP TABLE Students;--`. His mother calls him "little Bobby Tables".
:::
:::

:::step{type=example title="Worked example: a parameter is always data"}
This is only to read; it is not in your project. The wrong way and the right way, with the standard library's `sqlite3`:

```python
# WRONG: the value becomes part of the SQL text
sql = f"SELECT * FROM books WHERE title = '{title}'"
con.execute(sql)

# RIGHT: a placeholder, and the value passed separately
con.execute("SELECT * FROM books WHERE title = ?", (title,))
```

- In the wrong version, Python builds one string. Whatever `title` contains, quotes included, becomes SQL.
- In the right version, `?` is a **placeholder**. The database receives the SQL and the value separately, and treats
  the value as data, never as SQL, whatever characters it has.
- The values go in a tuple: `(title,)`. The comma makes it a one-item tuple; `(title)` is just `title` in brackets.

Reading results:

```python
row = con.execute("SELECT * FROM books WHERE id = ?", (7,)).fetchone()
print(dict(row) if row else None)
```

`fetchone()` gives the first row or `None`. With `row_factory = sqlite3.Row` (set in `connect`), `dict(row)` turns it
into a dictionary of column names to values.
:::

:::step{type=predict title="Guess first"}
:::question
A query is built with an f-string: `... WHERE claim_id = '{claim_id}'`. Someone sends the claim id
`DS-26-99999' OR '1'='1`. Claim DS-26-99999 does not exist. What comes back?
:::
- [ ] Nothing, because that claim does not exist
- [ ] An error, because the quotes do not fit together
- [x] Another customer's claim
:::explain
The quote in the id closes the text early, and `OR '1'='1'` is true for every row. See it for real in the next step.
:::
:::

:::step{type=try title="What the last vendor's bug looked like"}
The file `vendor_bug.py` in your folder does what the last vendor did: it pastes the claim id into the SQL text. It asks for
one claim, with the claim id from the question above. Run it:

```bash run
cd /workspace/05-customer-database && python vendor_bug.py
```

```text
SELECT claim_id, policy_no, amount_rs, status FROM claims WHERE claim_id = 'DS-26-99999' OR '1'='1'
{'claim_id': 'DS-26-10038', 'policy_no': 'DS-POL-40000', 'amount_rs': 34500, 'status': 'approved'}
240 rows
```

Read the SQL that was really sent: the `WHERE` now says "this claim, **or** one equals one". One always equals one, so
every row matches: **240 rows**, and the first is somebody's real claim, shown to a person who asked about a claim that does
not exist. In Claimdesk, claim ids arrive inside customers' emails, so this can really happen.

Now run your own starter:

```bash run
cd /workspace/05-customer-database && python db.py
```

```text
None
None
claims on a lapsed policy: 0
```

Nothing yet. Write it the right way.
:::

:::step{type=task task=policy_for_claim title="Your turn: the policy behind a claim"}
Write `policy_for_claim(con, claim_id)` in `db.py`. It answers the first question, "which policy is behind this claim?", with
one query over both tables. `con` is the open connection that `connect` returns.

| `claim_id` | What it gives |
|---|---|
| `DS-26-10038` | a dict with all eight columns of its policy, and none of the claim's: `DS-POL-40000`, `M. Joshi` and so on |
| `DS-26-99999` (there is no such claim) | `None` |
| `DS-26-99999' OR '1'='1` | `None`, because for the database this is only a strange text |

Pass the claim id as a parameter, never inside the SQL text. The last row is how the check sees the difference. Run the
program to see your function answer the first two:

```bash run
cd /workspace/05-customer-database && python db.py
```

```text
{'policy_no': 'DS-POL-40000', 'holder': 'M. Joshi', 'vehicle_reg': 'MH12EB4010', 'vehicle': 'two-wheeler', 'start_date': '2026-04-27', 'end_date': '2027-04-26', 'sum_insured': 90000, 'deductible': 1000}
None
...
```

Then attack your own function with the claim id that gave the last vendor's customers away:

```bash run
cd /workspace/05-customer-database && python -c "from db import *; print(policy_for_claim(connect(), \"DS-26-99999' OR '1'='1\"))"
```

```text
None
```

No policy, so nothing leaked. Press **Check**.
:::

:::step{type=concept title="Asking the database to compare" file="05-customer-database/db.py" line="21-25"}
A claim is only covered if it happened while the policy was in force: on or before its `end_date`. A claim that
arrives after the end date is on a **lapsed** policy, and an adjuster must look at it before anything is paid.

You could load every row into Python and compare there. For 240 rows that works; for Deccan Shield's real database of
several hundred thousand policies, it means moving all of them across the network to throw most away. Let the database
do the comparison, and send you only the answer.

One detail. `received_at` holds a date **and** a time (`2026-09-20 11:15`), while `end_date` is only a date (`2026-09-08`).
Compared as text, `"2026-09-08 10:00"` is later than `"2026-09-08"`, because it is the same text with something after it. So a
claim that arrives on the very last day of a policy would look too late.

The library has the same problem with books that come back on the due date. It compares only the date part:

```sql
SELECT l.loan_id, b.title
FROM loans l
JOIN books b ON b.book_id = l.book_id
WHERE substr(l.returned_at, 1, 10) > l.due_date
ORDER BY l.loan_id;
```

- `substr(text, start, length)` takes a piece of a text: here 10 characters from the first one, `2026-09-20`.
- Dates written this way (chapter 4) compare correctly as text, so `>` means "a later day".
- `AS` can give a computed column a name: `substr(...) AS returned_day`.
- `ORDER BY` fixes the order, so the result is the same every time. Without it, the database may return the rows in any
  order.

This query finds more than one row. In Python, `fetchall()` gives all of them as a list, where `fetchone()` gave only the
first. Each row is still a `sqlite3.Row`; `tuple(row)` takes its values out, in the order of the `SELECT`:

```python
rows = con.execute(sql).fetchall()   # sql is the query above
print(rows[0])                       # <sqlite3.Row object at 0x77fa407a3310>
print([tuple(row) for row in rows])  # [('L-204', 'Wings of Fire'), ('L-211', 'Malgudi Days')]
```
:::

:::step{type=task task=lapsed_claims title="Your turn: claims on lapsed policies"}
Write `lapsed_claims(con)`. It answers the second question: which claims arrived **on a day after** their policy's last day?
Let the database compare, and return a list of tuples `(claim_id, end_date, received_day)`, sorted by claim id. The received
day is the date alone, without the time.

- In Deccan Shield's data you should find **six**. The first is `('DS-26-10088', '2026-09-08', '2026-09-20')`.
- A policy that ends on 8 September still covers that whole day. A claim received on 8 September at 10:00 is **not** lapsed;
  one received on 9 September at five past midnight is.

See how many your query finds, and the first of them:

```bash run
cd /workspace/05-customer-database && python -c "from db import *; rows = lapsed_claims(connect()); print(len(rows)); print(rows[0])"
```

```text
6
('DS-26-10088', '2026-09-08', '2026-09-20')
```

Press **Check**. It tries the two times on 8 and 9 September too, with a small database of its own.
:::

:::step{type=try title="Six claims a human must see first"}
```bash run
cd /workspace/05-customer-database && python db.py
```

```text
{'policy_no': 'DS-POL-40000', 'holder': 'M. Joshi', 'vehicle_reg': 'MH12EB4010', 'vehicle': 'two-wheeler', 'start_date': '2026-04-27', 'end_date': '2027-04-26', 'sum_insured': 90000, 'deductible': 1000}
None
claims on a lapsed policy: 6
   ('DS-26-10088', '2026-09-08', '2026-09-20')
   ('DS-26-10100', '2026-06-14', '2026-08-07')
   ('DS-26-10120', '2026-08-19', '2026-09-07')
   ('DS-26-10210', '2026-06-16', '2026-07-06')
   ('DS-26-10220', '2026-06-18', '2026-07-20')
   ('DS-26-10222', '2026-07-12', '2026-08-24')
```

Six claims arrived after their policies ended. DS-26-10100 came almost two months late. Some of these may still be
honest (an accident on the last day, reported later); that is the adjuster's call, not Claimdesk's. What Claimdesk can
do is put them in front of a person every time. You build that rule in chapter 13.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why pass the claim id as `(claim_id,)` with a `?` in the SQL, instead of an f-string?
:::
- [x] The value stays data, so a quote in it cannot change the query
- [ ] It is faster, because the SQL is read only once
- [ ] f-strings do not work with SQLite
:::explain
f-strings work, and that is the problem: they build SQL from whatever text arrives. Placeholders keep data and SQL
apart.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why compare `substr(c.received_at, 1, 10)` with `end_date`, instead of `c.received_at`?
:::
- [ ] `end_date` is stored as a number, and a text cannot be compared with it
- [x] With its time, the same day already counts as later than the date
- [ ] `substr` lets the database use an index, which is faster
:::explain
`"2026-09-08 10:00" > "2026-09-08"` is true. Taking the first 10 characters compares day with day.
:::
:::

:::step{type=deep-dive title="Go deeper: databases at a customer"}
**Least privilege.** Ask for a database user that can only read the tables you need. FDEs who ask for less access get
it sooner, and cannot break what they cannot touch.

**While you wait for access.** At a big customer it can take weeks until the database is open for you. Ask for the names of the tables
and columns on the first day. Make up twenty rows that look like them, some ugly ones too, and write your queries against those. When
the real file comes, only the path changes. Two warnings: real data is always stranger than invented data, and a number that you
measured on invented rows is not a result.

**Replicas and copies.** Never run heavy analysis on the production database that serves the customer's staff. Use a
read replica or a copy, as Deccan Shield did here.

**ORMs.** Larger apps often use SQLAlchemy or a similar library, which builds parameterised SQL for you. Know the SQL
underneath anyway: every customer database is different, and the slow query in production is always a SQL question.

**Indexes.** An index is a sorted list that the database keeps beside a table, so that it finds a row without reading them all.
`WHERE c.claim_id = ?` is fast because `claim_id` is the table's primary key, and a primary key always has an index. A filter on
a column without one reads the whole table. Ask the customer's database administrator before you add one.
:::

:::step{type=recap}
You can now:

- read a customer's database read-only, and see the database refuse a write;
- join two tables on a key to answer a real question;
- explain SQL injection with a real example, and prevent it with parameters;
- push comparisons into the database, comparing dates as dates.

Next, chapter 6: not everything has a database you can query. Deccan Shield's policy system is fourteen years old, it
answers in XML, and at month end it is busy.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-05-notes.webp" alt="Handwritten notes about the customer's database: Open the customer's database read-only. A JOIN links each claim to its policy. Pass values as parameters, never in the SQL. Injection turned one fake id into 240 rows. Compare the date part with the end date. Six claims came after their policy ended." ai="true"}
One page of notes for this chapter.
:::
:::
