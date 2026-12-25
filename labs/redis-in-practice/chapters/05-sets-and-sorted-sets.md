:::step{type=story title="How many people visited today?"}
Basket's dashboard wants a simple number: how many **different** people opened the app today. Not how many visits:
Asha opening the app five times is still one person.

With a counter from chapter 2 you would count visits, not people. With a list you would store Asha five times,
and then have to remove the repeats yourself. What you want is a collection that **refuses duplicates** on its own.

And the dashboard has a second wish: today's best-selling items, always in order, updated with every sale. Sorting
thousands of items again for every page view would be slow. What you want is a collection that **stays sorted**
by itself.

Redis has both, and they are this chapter.

:::mission
Count each visitor once, find the customers who order from both stores, and keep a best-seller list that sorts
itself.
:::
:::

:::step{type=concept title="Sets: each member once"}
A **set** is an unordered collection of unique strings, called **members**, like a Python `set`. Add the same
member twice and it is still there once. Set commands start with **S**. Open `redis-cli` in the terminal and type along (`>`
is its prompt, shortened):

```text
> SADD tasted:mangoes asha ravi
(integer) 2
> SADD tasted:mangoes ravi meera
(integer) 1
```

The second `SADD` sent two members but answered `1`: Ravi was already in the set, so only Meera was new. `SADD`
always tells you how many members it actually added.

```text
> SMEMBERS tasted:mangoes
1) "asha"
2) "ravi"
3) "meera"
> SCARD tasted:mangoes
(integer) 3
> SISMEMBER tasted:mangoes ravi
(integer) 1
```

- `SMEMBERS` lists every member. The order is not meaningful: a set has no order, and you should never rely on
  the one you see.
- `SCARD` counts them (the name comes from "cardinality", a mathematician's word for "how many").
- `SISMEMBER` asks "is this one in?" and answers `1` or `0`, instantly, however big the set is.
- `SREM` removes a member.

**Check yourself:** what does `SADD tasted:mangoes asha` answer now? (`0`: Asha is already a member.)
:::

:::step{type=example title="Worked example: comparing two stores"}
The real power of sets is comparing them. The lab already holds this month's customers of each store. Kothrud:

```text
> SMEMBERS customers:kothrud
1) "asha"
2) "ravi"
3) "meera"
4) "kabir"
5) "priya"
6) "dev"
```

Baner holds ravi, sana, priya, arjun, dev and zoya. Three questions, three commands:

**Who orders from both stores?** The **intersection**:

```text
> SINTER customers:kothrud customers:baner
1) "ravi"
2) "priya"
3) "dev"
```

**Who orders from either store?** The **union**, everyone once:

```text
> SUNION customers:kothrud customers:baner
1) "dev"
2) "priya"
3) "asha"
4) "meera"
5) "ravi"
6) "kabir"
7) "sana"
8) "zoya"
9) "arjun"
```

Nine names. Ravi, Priya and Dev are in both sets but appear once. (The names come in no particular order, and yours may
be another one.)

**Who orders only from Kothrud?** The **difference**, Kothrud's members that are not in Baner:

```text
> SDIFF customers:kothrud customers:baner
1) "meera"
2) "asha"
3) "kabir"
```

Each of these has a twin with **STORE** on the end (`SINTERSTORE`, `SUNIONSTORE`, `SDIFFSTORE`) that writes the
result into a new key instead of printing it. Its first argument is the destination key, then come the sets to
compare. This puts everyone who orders from either store into a new set, `customers:all`:

```text
> SUNIONSTORE customers:all customers:kothrud customers:baner
(integer) 9
```

The answer is the size of the new set: 9, the nine names from above. Doing this inside Redis means the member lists never
travel to your app at all.
:::

:::step{type=predict title="Guess first"}
:::question
Five visits arrive this morning: asha, ravi, asha, meera, ravi. You add all five to the set `visitors:today` in
one `SADD`. What does `SCARD visitors:today` answer?
:::
- [ ] 5
- [x] 3
- [ ] 2
:::explain
A set keeps each member once: asha, ravi and meera. The repeats are simply ignored, which is exactly what
"unique visitors" means.
:::
:::

:::step{type=task task=unique_visitors title="Your turn: count each visitor once"}
This morning's app opens, in order, were: **asha, ravi, asha, meera, ravi**.

Add all five to a set called `visitors:today`, in **one** `SADD`. Then ask `SCARD visitors:today`: it should say
3. Press **Check**.

The usual slip is to type the commas too. In a command, only spaces stand between the names. With a comma, the member would be
called `asha,`, and for Redis that is another name than `asha`. To begin again: `DEL visitors:today`.

`SADD` itself answers `(integer) 3` here: it was sent five members and added three. (Names are case sensitive, like
keys: `Asha` and `asha` would be two different members. `SREM` takes a wrong one out again.)
:::

:::step{type=task task=common_customers title="Your turn: customers of both stores"}
Basket wants to thank the customers who order from **both** stores, Kothrud and Baner, with a small gift.

Store exactly those customers in a new set called `customers:both`, and let Redis do the work: one command can compare
the two sets and store the result. The names never have to pass through your hands. Leave `customers:kothrud` and
`customers:baner` as they are.

The command answers how many members it stored: `(integer) 3`. Look at them with `SMEMBERS customers:both`, then press
**Check**.

The usual slip: writing one of the store sets first. The first key after the command is always the **destination**, so
Kothrud's customers would be overwritten with the result. Check notices when a store set has changed. If it happens, type
`basket-data 5` in the terminal: it loads both store sets again and never touches your files.
:::

:::step{type=concept title="Sorted sets: a leaderboard that sorts itself"}
A **sorted set** is a set where every member also has a **score**, a number, and Redis keeps the members sorted
by score at all times. Sorted set commands start with **Z**, and Redis calls the type itself `zset`. (Its creator took the
letter from "Z-buffering", a method in computer graphics that keeps track of which things lie in front of which. He called it
"a crazy mental association" himself.)

Golf tournaments have kept leaderboards like this one at Augusta National for decades: after every hole the scores
change, and the order on the board must be right again at once. A sorted set is that board, kept in order by Redis
itself.

:::photo{src="/lesson-images/redis/augusta-leaderboard.webp" alt="A large white golf leaderboard on a green stand under a blue sky, with the word LEADERS at the top and rows of names and scores" credit="Ryan Schreiber" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:Augusta_National_Leaderboard_(17071936729).jpg"}
The leaderboard at Augusta National Golf Club.
:::

Here are three customers and their loyalty points this month:

```text
> ZADD points 50 asha 80 ravi 65 meera
(integer) 3
> ZRANGE points 0 -1 WITHSCORES
1) "asha"
2) "50"
3) "meera"
4) "65"
5) "ravi"
6) "80"
```

`ZADD` takes **score member** pairs (score first). `ZRANGE` lists them from the lowest score up, and `WITHSCORES`
shows each score after its member. For a leaderboard you want the top first, so turn the order around with `REV`:

```text
> ZRANGE points 0 1 REV WITHSCORES
1) "ravi"
2) "80"
3) "meera"
4) "65"
```

`0 1` means positions 0 to 1: the top two. (In older code you will also meet `ZREVRANGE points 0 1 WITHSCORES`. It is an
older way to write the same command, and it still works.) Now Asha earns 20 more points:

```text
> ZINCRBY points 20 asha
"70"
> ZRANGE points 0 -1 REV WITHSCORES
1) "ravi"
2) "80"
3) "asha"
4) "70"
5) "meera"
6) "65"
```

Asha moved up past Meera, and nobody sorted anything. Redis placed her when the score changed. The time for that grows
only very slowly with the size of the set: a thousand times more members cost about ten steps more. (Programmers write
this **O(log N)**, "order log N".) So a leaderboard of ten million players is almost as easy as one of ten.

A few more questions a sorted set answers in one command:

| Question | Command | Answer here |
|---|---|---|
| What is Meera's score? | `ZSCORE points meera` | `"65"` |
| What place is Asha in, from the top? | `ZREVRANK points asha` | `(integer) 1` (counting from 0, so second) |
| Who has between 60 and 100 points? | `ZRANGE points 60 100 BYSCORE WITHSCORES` | meera 65, asha 70, ravi 80 |
| How many members? | `ZCARD points` | `(integer) 3` |

Careful: `ZADD` on an existing member **replaces** its score:

```text
> ZADD points 10 asha
(integer) 0
> ZSCORE points asha
"10"
```

`0` means "no new member", and Asha now has 10 points, not 70 and not 80. To add to a score, use `ZINCRBY`.
:::

:::step{type=task task=top_sellers title="Your turn: today's best sellers"}
Keep today's sales, in units, in a sorted set called `sales:today`:

1. So far today: **mangoes 120**, **rice 80**, **dal 45**. Add all three with one `ZADD`.
2. Five more packets of dal were just sold. Add 5 to dal's score, without typing its new total.

`ZRANGE sales:today 0 -1 REV WITHSCORES` should show mangoes 120, rice 80, dal 50. Press **Check**.

The usual slip: `ZADD sales:today 5 dal`. It **sets** dal to 5 instead of adding 5, so dal drops to the bottom. Check
recognises it and tells you how to put it right.
:::

:::step{type=try title="Who is nearest? Places in a sorted set"}
An order is packed, and now the app must decide which rider brings it. Four riders are free, each in another part of
Pune. Working out the distance to every rider for every order would be slow in a big city. Redis can store **places**, and
find the ones near a point.

A place is two numbers: the **longitude** (how far east) and the **latitude** (how far north). `GEOADD` takes them in this
order, and then the name of the member. Put the four riders on the map:

```bash run
redis-cli GEOADD riders:free 73.8077 18.5074 r7 73.7868 18.5590 r9 73.8417 18.5176 r12 73.8940 18.5362 r15
```

```text
(integer) 4
```

r7 waits at the Kothrud store, r9 at the Baner store, r12 is at Deccan Gymkhana and r15 in Koregaon Park. The customer
lives in Kothrud, at 73.8120, 18.5010. Which riders are within 5 kilometres, the nearest one first?

```bash run
redis-cli GEOSEARCH riders:free FROMLONLAT 73.8120 18.5010 BYRADIUS 5 km ASC WITHDIST
```

```text
1) 1) "r7"
   2) "0.8440"
2) 1) "r12"
   2) "3.6361"
```

Read the command from left to right: search in `riders:free`, from this longitude and latitude, in a circle of 5 km,
nearest first (`ASC`, for "ascending"), and show the distance too (`WITHDIST`). r7 is 844 metres away, r12 a bit more than
3.6 kilometres. The other two are too far away and do not appear.

What is this doing in a chapter about sorted sets? Ask Redis what kind of key it is:

```bash run
redis-cli TYPE riders:free
```

```text
zset
```

It **is** a sorted set. Redis turns longitude and latitude into **one** number, in such a way that places near each other mostly get
numbers near each other, and stores that number as the score. So a search reads only the members in the area around the customer, not
every rider in the country. And what you know about sorted sets works here too: `ZCARD riders:free` counts the free riders, and `ZREM`
takes one out. (Go deeper follows a rider who moves.)

**Careful: longitude first.** Maps and most apps show the latitude first: `18.5074, 73.8077`. Type it like that, and Redis puts your
rider into the sea north of Norway, about 7,000 kilometres away. There is no error, and that rider never gets an order.
:::

:::step{type=try title="Find an order by what is in it"}
In a database such as Postgres, orders are rows in one table, and you can ask that table anything later. Redis finds a value
only by the **name** of its key. "Give me order o101" is easy. "Which orders have rice in them?" is not: no key has that name,
and Redis would have to open every order and look inside.

So with Redis you begin at the other end. First write down the questions that the app will ask. Then give each question a key
of its own:

| The app asks | The key | Its type |
|---|---|---|
| What is in order o101? | `order:o101` | a hash, or a JSON document (below) |
| Which orders has Asha placed, the newest first? | `customer:asha:orders` | a sorted set, with the time as the score |
| Which orders have rice in them? | `with:rice` | a set, one for each item |

Three orders came in today: Asha's o101 at 18:10 with rice and dal, Ravi's o102 with rice and mangoes, and Asha's o103 at
18:55 with dal, eggs and bread. These are the keys for the second and the third question:

```bash run
redis-cli ZADD customer:asha:orders 1810 o101 1855 o103
redis-cli SADD with:rice o101 o102
redis-cli SADD with:dal o101 o103
```

```text
(integer) 2
(integer) 2
(integer) 2
```

(The time 18:10 is written as 1810 here. A real app takes the seconds since 1970, which go on from day to day.) Now both
questions have a quick answer. Asha's orders, the newest first, and then the orders with rice **and** dal:

```bash run
redis-cli ZRANGE customer:asha:orders 0 -1 REV
redis-cli SINTER with:rice with:dal
```

```text
1) "o103"
2) "o101"
1) "o101"
```

A helper like this, which leads from the content to the names, is called an **index**, and many programs build theirs in
this way. The price is care. Every new order must be written into all its keys, and an order that changes must be taken out
of the old ones. Forget it in one place, and the answers are wrong from then on.

**Check yourself:** the packing team asks, "Which orders are still waiting, the oldest first?" Which key would you give this
question, and of which type? (For example `orders:waiting`, a sorted set with the time as the score: `ZADD` when an order
comes in, `ZREM` when it is packed. The list of chapter 4 works too, as long as orders leave it only at the end.)

**Redis can take over that care.** Since version 8 it keeps such an index itself. You store each order as a **JSON document** (JSON is the
text form of data that web APIs send, very close to a Python dict), and say once by which parts of it you want to search. From then on,
one command finds the orders with rice in them:

```text
> FT.SEARCH idx:orders '@item:{rice}' NOCONTENT
1) (integer) 2
2) "order:o101"
3) "order:o102"
```

This is only to read. No task asks for it, and the index `idx:orders` does not exist yet: Go deeper builds it, with today's three orders.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You want to know whether customer `zoya` is in `customers:kothrud`, which has a million members. What is the
right command?
:::
- [x] `SISMEMBER customers:kothrud zoya`
- [ ] `SMEMBERS customers:kothrud`, and then a search in your app
- [ ] `SINTER customers:kothrud zoya`
:::explain
`SISMEMBER` answers in constant time, however big the set. `SMEMBERS` would send a million names across the
network to find one, and freeze Redis while it builds that answer. `SINTER` compares **sets**, and `zoya` is a member,
not a set.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Meera has 65 points. You run `ZADD points 10 meera`. What is her score now?
:::
- [ ] 75
- [ ] 65, because `ZADD` only adds new members
- [x] 10
:::explain
`ZADD` sets the score, replacing the old one. `ZINCRBY points 10 meera` would have added 10, giving 75.
:::
:::

:::step{type=deep-dive title="Go deeper: a rider who moves, and a billion visitors in 12 KB"}
**A rider who moves.** Each rider's phone sends its place every few seconds, and the app writes it with the same `GEOADD`. A member
that is already there simply gets its new place. Here r9 comes over from Baner, gets the order, and is no longer free:

```bash run
redis-cli GEOADD riders:free 73.8131 18.5030 r9
redis-cli GEOSEARCH riders:free FROMLONLAT 73.8120 18.5010 BYRADIUS 5 km ASC COUNT 1 WITHDIST
redis-cli ZREM riders:free r9
```

```text
(integer) 0
1) 1) "r9"
   2) "0.2509"
(integer) 1
```

`0` means "no new member". With `COUNT 1`, "only the first one", r9 is the whole answer, 251 metres away.

The distance is a straight line, worked out as if the earth were a perfect ball. That can be wrong by up to half a percent, and streets
are longer. Use it to find the two or three riders worth asking. The route comes from a map service.

**Try it:** the next customer lives beside the Baner store, at `73.7868 18.5590`. With 5 km the answer is `(empty array)`.
How big must the circle be before the first rider appears? (7 km is enough: r7, at 6.1 kilometres.)

**A billion visitors.** A set of unique visitors stores every member. For a big site that is millions of IDs, and many megabytes, just to
answer "how many?".

Redis has a structure made for exactly that question, the **HyperLogLog**. It never stores the members, only a
clever summary of them, and it estimates how many different ones it has seen with an error of about 0.81%,
using at most **12 KB**, whether it saw a hundred visitors or a billion. A small one is stored even more compactly, as the
last answer here shows, in bytes:

```text
> PFADD hll:today asha ravi asha meera
(integer) 1
> PFCOUNT hll:today
(integer) 3
> MEMORY USAGE hll:today
(integer) 76
```

(PF honours Philippe Flajolet, the computer scientist who invented the algorithm.) You cannot ask a HyperLogLog
**who** visited, only **how many**, so use a set when you need the names and a HyperLogLog when you only need the
count of something huge.

**How sorted sets work inside.** A big sorted set is two structures at once. An index finds a member directly, for
`ZSCORE` in one step. And a **B+ tree** keeps the members in score order: it is made of small blocks, each block at the
top says which block below to look in next, and so any position is a handful of steps away. Databases use the same kind of
tree for their indexes. (The tree came with Redis 8.12. Older versions use a **skip list** for the same job, a sorted
list with "express lanes", and need several times more memory.) Small sorted sets use the compact listpack encoding
instead.

**Leaderboards in the real world.** Game studios use sorted sets for leaderboards with millions of players, and
many apps use them for "trending" lists, with a score that combines likes and time. A sorted set with timestamps
as scores is also a neat way to find "everything in the last hour", with `ZRANGE ... BYSCORE`.
:::

:::step{type=deep-dive title="Go deeper: a search index that Redis keeps itself"}
In "Find an order by what is in it" you wrote every order into its keys by hand. Here Redis does that work, for the same three orders. It
takes several new commands at once, and you do not have to remember them. What counts is to know that they exist.

**The orders, as JSON documents:**

```bash run
redis-cli JSON.SET order:o101 '$' '{"customer": "asha", "items": ["rice", "dal"], "total": 180}'
redis-cli JSON.SET order:o102 '$' '{"customer": "ravi", "items": ["rice", "mangoes"], "total": 360}'
redis-cli JSON.SET order:o103 '$' '{"customer": "asha", "items": ["dal", "eggs", "bread"], "total": 249}'
```

```text
OK
OK
OK
```

After the key comes a **path**, the place in the document that you mean. `$` is the whole document, and `$.total` is its
field `total`. (The single quotes stop the terminal from changing the `$` and the double quotes.) Unlike a hash, a document
can hold a list, such as `items`. Unlike a plain string with JSON in it, Redis can read and change one part of it.

**The index.** Say once what you want to search by:

```bash run
redis-cli FT.CREATE idx:orders ON JSON PREFIX 1 order: SCHEMA \
  '$.customer' AS customer TAG \
  '$.items[*]' AS item TAG \
  '$.total' AS total NUMERIC SORTABLE
```

```text
OK
```

- `idx:orders` is the name of the index. (`FT` stands for "full text", the search this part of Redis began with.)
- `ON JSON PREFIX 1 order:` says what belongs in it: every JSON document whose key begins with `order:`. The `1` is the
  number of prefixes that follow.
- `SCHEMA` lists what you want to search by. `'$.items[*]' AS item` takes every entry of the list `items`, under the name
  `item`.
- `TAG` is for words that must match exactly. `NUMERIC` is for numbers, which you search by their size, and `SORTABLE`
  lets you sort by them.

**Two questions.** Which orders have rice in them? And which of Asha's orders cost 200 rupees or more? Two conditions beside each other
must both be true, and `inf` means "no upper end":

```bash run
redis-cli FT.SEARCH idx:orders '@item:{rice}' NOCONTENT
redis-cli FT.SEARCH idx:orders '@customer:{asha} @total:[200 inf]' RETURN 1 total
```

```text
1) (integer) 2
2) "order:o101"
3) "order:o102"
1) (integer) 1
2) "order:o103"
3) 1) "total"
   2) "249"
```

First the number of matches, then their keys. `NOCONTENT` leaves out the documents themselves, and `RETURN 1 total` shows one field of
them. (The keys come in no particular order. If it matters, ask for one, for example with `SORTBY total` at the end. An order is missing?
Redis fills a new index in the background. Search once more, and it is there.)

**An order changes.** That was the part that needed care when you did it by hand. Asha adds a loaf of bread, 45 rupees, to o101.
Then ask who has bread:

```bash run
redis-cli JSON.ARRAPPEND order:o101 '$.items' '"bread"'
redis-cli JSON.NUMINCRBY order:o101 '$.total' 45
redis-cli FT.SEARCH idx:orders '@item:{bread}' NOCONTENT
```

```text
1) (integer) 3
"[225]"
1) (integer) 2
2) "order:o103"
3) "order:o101"
```

The list has 3 entries now, and the total is 225. Nobody told the index, and o101 is found under bread at once: Redis brings the index up
to date as a part of every write.

**What it costs.** Every write does a little more, and the index lives in memory beside your data. So use it for what is in Redis anyway
and is asked for all the time: today's open orders, carts, a product list. Last year's orders belong in Postgres, where the same question
is one `WHERE`.

Put the example away again, the index and (because of `DD`) its documents:

```bash run
redis-cli FT.DROPINDEX idx:orders DD
```

```text
OK
```

In Python the same commands are `r.json().get("order:o101")`, which gives a dict, and
`r.ft("idx:orders").search("@item:{rice}")`. One warning: before version 8, JSON and search were separate modules that
somebody had to add. An older server without them answers `(error) ERR unknown command 'JSON.SET'`.
:::

:::step{type=recap}
You can now:

- keep unique members in a set with `SADD`, and count or test them with `SCARD` and `SISMEMBER`;
- compare sets inside Redis with `SINTER`, `SUNION` and `SDIFF`, and store the result with the STORE versions;
- build a leaderboard that sorts itself with `ZADD`, `ZINCRBY` and `ZRANGE ... REV WITHSCORES`;
- store places with `GEOADD` (longitude first) and find the nearest with `GEOSEARCH`;
- plan your keys from the questions the app will ask, and build a look-up by hand with sets and sorted sets;
- say what a search index of Redis 8 takes off your hands;
- choose a HyperLogLog when you only need to count something enormous.

That completes Part 1. Next, chapter 6: Redis from a real Python app, and why round trips matter.

:::photo{src="/lesson-images/redis/redis-05-notes.webp" alt="Handwritten notes about sets and sorted sets: SADD: each member once; SINTER = in both; ZADD score member; ZINCRBY adds to a score; ZREVRANGE 0 9 = the top 10" ai="true"}
One page of notes for this chapter. (`ZREVRANGE` on it is the older way to write `ZRANGE ... REV`.)
:::
:::
