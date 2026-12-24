:::step{type=story title="Things that belong together"}
An order is not just a row on its own. Asha's order contains two lines: two mango kulfis and three samosas.
In the database, those lines live in their own table, `order_item`, and each one points back to its order. In
Java, you would like to write `order.getItems()` and get the list. Making those two worlds meet is what JPA
**relationships** are for.

Relationships are also where JPA has its most famous trap. A completely innocent-looking line of Java can make
your app run **hundreds of queries** for one page, and it works perfectly in development, then crawls in
production. It is called the **N+1 problem**, every Spring developer meets it, and in this chapter you will
see it happen in the SQL log, then fix it.

:::mission
Map orders and their items as a JPA relationship, then load the order list in one query instead of six.
:::
:::

:::step{type=concept title="How databases link rows: foreign keys"}
In a relational database, an order and its items are two tables. Each item row stores **the id of its order**
in a column, here `order_id`:

```text
orders                         order_item
+----+----------+              +----+---------------+----------+-------------+----------+
| id | customer |              | id | product       | quantity | price_paise | order_id |
+----+----------+              +----+---------------+----------+-------------+----------+
|  1 | Asha     |  <----+----  |  1 | Mango kulfi   |        2 |        2000 |        1 |
|  2 | Ravi     |  <-+  +----  |  2 | Samosa        |        3 |        1800 |        1 |
+----+----------+    +-------  |  3 | Fruit custard |        1 |        3000 |        2 |
                               +----+---------------+----------+-------------+----------+
```

Read the last column: the kulfi and the samosas belong to order 1, Asha's. The custard belongs to order 2, Ravi's.

A column that holds another table's primary key is a **foreign key**. The link always lives on the "many"
side: many items point to one order. An order row knows nothing about its items; you find them by asking
"which items have `order_id = 1`?".

This is called a **one-to-many** relationship (one order, many items), or seen from the other side,
**many-to-one** (many items, one order).
:::

:::step{type=concept title="Mapping it: @ManyToOne and @OneToMany"}
JPA maps that foreign key to plain Java references, on both sides. Here it is for a different pair: a blog
`Post` with many `Comment`s.

**The many side** (the one with the foreign key column):

```java
@Entity
public class Comment {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String text;

    @ManyToOne                                // many comments, one post
    @JoinColumn(name = "post_id")             // the foreign key column
    private Post post;
}
```

**The one side** (optional, but handy: it gives you `post.getComments()`):

```java
@Entity
public class Post {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(mappedBy = "post", cascade = CascadeType.ALL)
    private List<Comment> comments = new ArrayList<>();
}
```

Three details to read slowly:

- **`@JoinColumn(name = "post_id")`** names the foreign key column. The `Comment` side **owns** the
  relationship: it is the side whose table has the column.
- **`mappedBy = "post"`** on the other side says: "I am not a separate link; I am the same relationship,
  already mapped by the field called `post` in `Comment`". Without it, JPA would think these are two
  different relationships and invent an extra table.
- **`cascade = CascadeType.ALL`** means: whatever you do to the post (save, delete), do it to its comments
  too. Save a new post with three comments, and all four rows are inserted. (Each comment must also know its post. Right
  after your first task you will see what happens when it does not.)
:::

:::step{type=try title="The project, unmapped" file="21-relationships/src/main/java/com/shop/order/OrderItem.java" line="21-23"}
This chapter's project has `CustomerOrder` (in a table called `orders`, because `order` is a reserved word in
SQL) and `OrderItem`. Look at `OrderItem.java` on the right: the `order` field is a plain field, with no
mapping. (The other package, `com.shop.product`, is for a later step. Leave it closed for now.) Build the app and start
it in Terminal 1:

```bash run
cd /workspace/21-relationships && mvn -q -o package -DskipTests && java -jar target/relationships.jar
```

It stops at start-up. As in chapter 19, look for the last line that begins with `Caused by:`

```text
Caused by: org.hibernate.MappingException: Basic collection has element type 'com.shop.order.OrderItem' which is not a known basic type (attribute is not annotated '@ElementCollection', '@OneToMany', or '@ManyToMany')
```

(A "basic type" is a simple value that fits in one column, like a number or a text. Hibernate even lists the
annotations that would make the list valid.)

Hibernate looked at `CustomerOrder.items`, a list of `OrderItem`s, and tried to store it like a plain value in
a column, which is impossible. The same goes for `OrderItem.order`: a whole `CustomerOrder` cannot fit in one
column of `order_item`. Until you tell JPA "these are two sides of a relationship, linked through the
`order_id` column", the entities are not valid.
:::

:::step{type=task task=order_items title="Your turn: map orders and their items"}
1. In **`OrderItem.java`**, map the `order` field as the **many** side of the relationship, with the foreign
   key column **`order_id`**.
2. In **`CustomerOrder.java`**, map the `items` list as the **one** side: mapped by the `order` field of
   `OrderItem`, with all operations cascading to the items.

New imports, first for `OrderItem.java`, then for `CustomerOrder.java`:

```java
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
```

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.OneToMany;
```

Build and start again in Terminal 1:

```bash run
cd /workspace/21-relationships && mvn -q -o package -DskipTests && java -jar target/relationships.jar
```

Then ask for Asha's order in the second terminal:

```bash run
curl localhost:8080/orders/1
```

```text
{"id":1,"customer":"Asha","items":2,"totalPaise":9400}
```

Two items: 2 x Rs 20 + 3 x Rs 18 = Rs 94 (9400 paise). Press **Check**.

Usual slips:

- `mappedBy` is missing. The app starts, but Asha's order says `"items":0`. Hibernate made an extra table for the list,
  `orders_items`, and that table is empty.
- `mappedBy = "orders"` or `"customerOrder"`. It must be the *field's* name in `OrderItem`: `order`. With another name the
  app stops with `... is 'mappedBy' a property named 'orders' which does not exist in the target entity`.
- `@JoinColumn` on `CustomerOrder.items` instead of on `OrderItem.order`. The column lives in `order_item`.
- `cascade` is missing. Nothing looks wrong yet, but a new order would be saved without its items.
:::

:::step{type=try title="Saving an order: set both ends" file="21-relationships/src/main/java/com/shop/order/PlaceOrderService.java" line="18-24"}
Reading an order works. Now save one. Farah has a kachori in her cart. In the database it is already a row of
`order_item`, number 8, but it belongs to no order yet: its `order_id` is empty. When Farah orders, `PlaceOrderService`
(on the right) makes a new order, puts the item into the order's list, and saves the order.

Stop the app in Terminal 1 with Ctrl+C. Start it again so that it shows every SQL statement:

```bash run
cd /workspace/21-relationships && java -jar target/relationships.jar --spring.jpa.show-sql=true
```

Place Farah's order, then ask for it. It is the sixth order, so its id is 6:

```bash run
curl -X POST "localhost:8080/orders?customer=Farah&item=8"; echo; curl localhost:8080/orders/6; echo
```

```text
{"id":6,"customer":"Farah","items":1,"totalPaise":2200}
{"id":6,"customer":"Farah","items":0,"totalPaise":0}
```

The same order, a moment later, and the kachori is gone. There was no error, neither in the answer nor in the log. In a
real shop, Farah would get an empty box.

Terminal 1 shows what the first request told the database. A `select` loads the item, and then there is only this:

```text
Hibernate: insert into orders (customer,id) values (?,default)
```

The order was saved. But no statement changed `order_item`, so the kachori still has an empty `order_id`.

:::diagram{name="one-to-many"}
One link, two Java fields. Only the field in the item fills the column order_id.
:::

Why? In Java, this link has **two ends**: the list in the order, and the `order` field in the item. The database has only
one place for it, the column `order_id`, and JPA fills that column from the side that owns it: the item's `order` field.
A list with `mappedBy` is only for reading. We put the item into the list, but nobody told the item its order. (The first
answer still said `"items":1`, because it was made from the Java objects in memory, and there the list was right.)

So whoever adds an item has to set both ends. To make sure that nobody forgets one of them, put both lines into one method.
That takes three small changes. **First**, the item needs a way to learn its order. In `OrderItem.java`, below
`getPricePaise()`:

```java
    public void setOrder(CustomerOrder order) {
        this.order = order;
    }
```

**Second**, the method that sets both ends. In `CustomerOrder.java`, below `getItems()`:

```java
    public void addItem(OrderItem item) {
        items.add(item);
        item.setOrder(this);
    }
```

**Third**, use it. In `PlaceOrderService.java`, replace `order.getItems().add(item);` with:

```java
        order.addItem(item);
```

Build and start again (Ctrl+C first), then place the order once more. The database is new after each start, so it is order 6
again:

```bash run
cd /workspace/21-relationships && mvn -q -o package -DskipTests && java -jar target/relationships.jar --spring.jpa.show-sql=true
```

```bash run
curl -X POST "localhost:8080/orders?customer=Farah&item=8"; echo; curl localhost:8080/orders/6; echo
```

```text
{"id":6,"customer":"Farah","items":1,"totalPaise":2200}
{"id":6,"customer":"Farah","items":1,"totalPaise":2200}
```

And after the `insert`, the log now has a second statement: `update order_item set order_id=?,...`. The kachori has found its
order. Make this a habit: every list with `mappedBy` gets an `add...` method like this one, and the rest of your code uses
only that method.
:::

:::step{type=concept title="Lazy loading: items arrive when you touch them"}
When JPA loads an order, does it also load its items? By default, for a `@OneToMany` list: **no**. The list is
**lazy**. JPA puts a placeholder in `items`, and only when your code first *uses* it (`order.getItems().size()`,
a loop over it) does JPA run a second query to fetch them.

That is usually a good idea. If a screen only shows customer names, loading every item of every order would
be wasted work.

There is one condition: JPA's working **session** must still be open at the moment you touch the list. The session is the
time in which JPA looks after the objects it has loaded: it remembers them, and it can load more for them. (Its official
name is the **persistence context**, and the object that runs it is the `EntityManager`. Your repositories use it for you.)
That is why `OrderService`'s methods are marked `@Transactional(readOnly = true)`: the session stays open for the whole
method, so the items can still be loaded inside it. (Chapter 23 is all about `@Transactional`; for now, read it as "keep
the session open for this method".)

Touch a lazy list after the session is closed, and you get the infamous `LazyInitializationException`. We removed the
`@Transactional` line from `summary` to see it. `GET /orders/1` answered with a 500, and the log said:

```text
org.hibernate.LazyInitializationException: Cannot lazily initialize collection of role 'com.shop.order.CustomerOrder.items' with key '1' (no session)
```

**The warning from chapter 19.** Now you can read the warning about `spring.jpa.open-in-view` that stood in the log of the
last two chapters. By default this setting is `true`: Spring opens a session when a web request arrives and keeps it open
until the answer is written. Lazy lists then work everywhere, also after your `@Transactional` method has ended. That
sounds friendly, but queries now run in places where nobody expects them, and each request can hold its database
connection longer. So Spring Boot warns you. This project says `spring.jpa.open-in-view=false` in its
`application.properties`: the session lives exactly as long as the `@Transactional` method, a mistake shows itself at once,
and the warning is gone.
:::

:::step{type=example title="The N+1 problem, in the SQL log"}
Lazy loading has a trap. Look at `OrderService.summaries()`:

```java
return repository.findAll().stream().map(OrderService::toSummary).toList();
```

and `toSummary` calls `o.getItems()` for each order. Stop the app in Terminal 1 with `Ctrl+C`, and start it afresh with SQL
logging (Farah's order is gone then, and we are back at five orders):

```bash run
cd /workspace/21-relationships && java -jar target/relationships.jar --spring.jpa.show-sql=true
```

Ask for all orders in the second terminal:

```bash run
curl localhost:8080/orders
```

```text
[{"id":1,"customer":"Asha","items":2,"totalPaise":9400},{"id":2,"customer":"Ravi","items":1,"totalPaise":3000},{"id":3,"customer":"Meera","items":2,"totalPaise":5600},{"id":4,"customer":"Kabir","items":1,"totalPaise":8800},{"id":5,"customer":"Zoya","items":1,"totalPaise":6000}]
```

Now count the queries in the log of Terminal 1 (we shortened the item columns to `...`):

```text
Hibernate: select co1_0.id,co1_0.customer from orders co1_0
Hibernate: select ... from order_item i1_0 where i1_0.order_id=?
Hibernate: select ... from order_item i1_0 where i1_0.order_id=?
Hibernate: select ... from order_item i1_0 where i1_0.order_id=?
Hibernate: select ... from order_item i1_0 where i1_0.order_id=?
Hibernate: select ... from order_item i1_0 where i1_0.order_id=?
```

**One** query for the orders, then **one more per order**, as each order's lazy list is touched. Five orders,
six queries. That is **N+1**: N orders, plus 1.

Six queries sounds harmless. But on a real server each one is a round trip to the database server over the network,
which typically takes a millisecond or more. (Here, H2 runs inside the app, so a round trip is much cheaper.) With 500
orders on an admin page it is 501 round trips, one after the other, and the page becomes slow. The Java code looks the same
either way, which is why this problem hides so well. The SQL log is how you see it.
:::

:::step{type=concept title="The fix: JOIN FETCH in one query"}
The fix is to tell JPA, for this particular use: "load the orders **and** their items **together**, in one
query". That is a **join**, and in JPA you ask for it with **`JOIN FETCH`** in a query you write yourself.

You write it with **`@Query`** on a repository method, in **JPQL** (the JPA query language). JPQL looks like
SQL, but talks about **entities and fields**, not tables and columns:

```java
@Query("select distinct p from Post p join fetch p.comments")
List<Post> findAllWithComments();
```

- `select p from Post p`: "posts" (the entity `Post`, called `p`).
- `join fetch p.comments`: "and fetch each post's `comments` in the same query".
- `distinct`: in SQL, a join returns one row per comment, so a post with three comments comes back as three rows.
  Older Hibernate (version 5) then put that post three times in your list, and `distinct` removed the copies.
  Since version 6, Hibernate removes them by itself. This lab has version 7.4: we tried the query without `distinct`, and
  each order still came back once. You will see `distinct` in a great deal of existing code, and it does no harm, so this
  chapter keeps it.

Hibernate turns it into one SQL `select ... from post join comment on ...`, and the posts come back with their
comments already loaded. No lazy loading, no extra queries. Here is what `join fetch` does for our shop:

:::diagram{name="n-plus-one"}
GET /orders on our lab machine: six queries before the fix, one after, for the same five orders.
:::

**`left join fetch` keeps the lonely ones.** A join gives a row only where both sides have a partner. A post without any
comment has no partner, so `join fetch` leaves it out, and no error tells you. Write **`left join fetch`** and it stays:
"every post, and its comments if it has any". We tried both on our shop, with a sixth order, Farah's, that had no items yet.
With `join fetch`, `GET /orders` listed five orders. Farah's was missing. With `left join fetch` it listed all six, hers as
`{"id":6,"customer":"Farah","items":0,"totalPaise":0}`. When a query takes the place of `findAll()`, this is what you want.
:::

:::step{type=task task=fix_n_plus_one title="Your turn: one query for the order list"}
1. In `OrderRepository`, add a method with a `@Query` that loads **every order together with its items**, also an order that
   has no items yet.
2. In `OrderService.summaries()`, call it instead of `findAll()`.

New import for `OrderRepository.java`:

```java
import org.springframework.data.jpa.repository.Query;
```

Build and start again in Terminal 1, with the SQL log on:

```bash run
cd /workspace/21-relationships && mvn -q -o package -DskipTests && java -jar target/relationships.jar --spring.jpa.show-sql=true
```

Ask for all orders in the second terminal:

```bash run
curl localhost:8080/orders
```

The JSON is the same as before. But now Terminal 1 shows **one** query:

```text
Hibernate: select distinct co1_0.id,co1_0.customer,i1_0.order_id,i1_0.id,i1_0.price_paise,i1_0.product,i1_0.quantity from orders co1_0 left join order_item i1_0 on co1_0.id=i1_0.order_id
```

One round trip instead of six. The check counts the SQL statements, and it adds an order without items. Press **Check**.

Usual slips: `join` without `fetch` (we tried it: the query joins, but the lists stay lazy, and all the extra queries come
back), or writing table names (`orders`, `order_item`) in JPQL instead of the entity and field names (`CustomerOrder`,
`o.items`). With the table name the app stops with `Could not resolve root entity 'orders'`.
:::

:::step{type=try title="Many to many, and one to one" file="21-relationships/src/main/java/com/shop/product/Product.java" line="25-35"}
One order has many items: that is the relationship you will meet most often. There are two more kinds.

A mango kulfi is *sweet* and *cold*. *Sweet* is also the fruit custard. So one product has many tags, and one tag is on
many products. This is a **many-to-many** relationship.

Where can the foreign key go now? A column `tag_id` in `product` has room for one tag only. A column `product_id` in `tag`
has room for one product only. So neither of the two tables can hold the link. It gets a table of its own, a **join
table**, with one row for each pair:

```text
product                   product_tag                 tag
+----+---------------+    +------------+--------+    +----+-------+
| id | name          |    | product_id | tag_id |    | id | name  |
+----+---------------+    +------------+--------+    +----+-------+
|  1 | Mango kulfi   |    |          1 |      1 |    |  1 | sweet |
|  2 | Samosa        |    |          1 |      3 |    |  2 | fried |
|  3 | Kachori       |    |          2 |      2 |    |  3 | cold  |
|  4 | Fruit custard |    |          3 |      2 |    +----+-------+
+----+---------------+    |          4 |      1 |
                          +------------+--------+
```

Read the first two rows of the middle table: product 1 has tag 1, and product 1 has tag 3. The mango kulfi is sweet and cold.

This project has these tables too, in the package `com.shop.product`. On the right you see how `Product.java` maps them.
There is no Java class for the join table. `@JoinTable` gives JPA its name and its two columns, and JPA does the rest:
`joinColumns` is the column that points to this side (the product), `inverseJoinColumns` the one that points to the other
side (the tag).

The app of your last task is still running. Ask it for everything that is fried:

```bash run
curl "localhost:8080/products?tag=fried"; echo
```

```text
[{"name":"Kachori","calories":310,"tags":["fried"]},{"name":"Samosa","calories":260,"tags":["fried"]}]
```

Terminal 1 shows one query for it, which goes from `product` through `product_tag` to `tag`. (`ProductRepository` asks for
it with `join fetch`, as you did a moment ago.)

**Now change the links yourself.** The fruit custard is served cold too. Open `src/main/resources/data.sql`. Its last line
fills `product_tag`: add the pair for product 4 and tag 3, `(4, 3)`. Then build and start again:

```bash run
cd /workspace/21-relationships && mvn -q -o package -DskipTests && java -jar target/relationships.jar --spring.jpa.show-sql=true
```

```bash run
curl "localhost:8080/products?tag=cold"; echo
```

```text
[{"name":"Fruit custard","calories":220,"tags":["cold","sweet"]},{"name":"Mango kulfi","calories":180,"tags":["cold","sweet"]}]
```

**One to one** is where the calories come from. Each product has one food label, and each label belongs to one product.
In the table it is a foreign key column like `order_id`, with one more rule: no value may come twice. That is
`unique = true` in `Product.java`, on the field `label`.

Which of the three do you need? Two questions decide it:

| Can one A have many B? | Can one B have many A? | Relationship | In the database |
|---|---|---|---|
| yes | no | one-to-many | a foreign key in the table of B |
| yes | yes | many-to-many | a join table |
| no | no | one-to-one | a foreign key that is `unique` |

One more thing from practice. A join table that JPA looks after holds the two ids and nothing else. As soon as the link has
something of its own to say, make it an entity. You know one already: `order_item` links an order with a product, and it
also says how many, and at what price.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Your code calls `order.getItems().add(item)` and saves the order. Loaded again, the order has 0 items. What is missing?
:::
- [ ] `cascade`: the item was not saved at all
- [x] `item.setOrder(order)`: its `order_id` is empty
- [ ] `join fetch`: the item was saved, but not loaded
:::explain
JPA fills the column `order_id` from the item's side, because that side owns the link. A list with `mappedBy` is only for
reading. A method like `order.addItem(item)` sets both ends, so nobody can forget one.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A page lists 200 orders and shows each order's item count, using `findAll()` and lazy items. How many queries run?
:::
- [ ] 1, because `findAll()` loads everything at once
- [ ] 2, one for the orders and one for all the items
- [x] 201, one for the orders and one for each order
:::explain
One for the orders, then one per order when its items are touched: N+1. A `join fetch` query makes it one.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `mappedBy = "order"` on `CustomerOrder.items` say?
:::
- [x] The field `order` of the item owns the link
- [ ] The table `orders` gets a column called `order`
- [ ] The items in the list are sorted by their order
:::explain
Without `mappedBy`, JPA would treat the list as a second, separate relationship (and create a join table for
it). With it, both sides describe one link: the `order_id` column.
:::
:::

:::step{type=deep-dive title="Go deeper: EAGER, entity graphs, and returning entities as JSON"}
**Why not make it EAGER?** `@OneToMany(fetch = FetchType.EAGER)` loads items every time an order is loaded,
everywhere, even where nobody needs them. And it does not even cure N+1: we tried it, and `findAll()` still ran six queries.
Keep relationships lazy, and fetch what each use case needs (`left join fetch`, or
`@EntityGraph(attributePaths = "items")` on a repository method, which makes the same left join).

**Taking an item out again.** `order.getItems().remove(item)` changes the list in memory, and nothing else: we tried it, and
the row stayed in the table, still with its `order_id`. Write `@OneToMany(..., orphanRemoval = true)` when an item without its
order makes no sense. Then taking it out of the list deletes the row.

**Why a `Set` for the tags?** A list may hold the same tag twice, so JPA does not know which row to delete. We took one tag
away from the mango kulfi to see it. With the `Set`, Hibernate deleted that one row of `product_tag`. With a `List`, it
deleted all rows of the product and wrote the remaining one again.

**@ManyToOne is eager by default.** The other direction (an item loading its order) is eager unless you write
`@ManyToOne(fetch = FetchType.LAZY)`, which is a good habit on large models.

**Never return entities with relationships as JSON.** Jackson follows `order.items`, then `item.order`, then `order.items`
again, and so on. We tried it: Jackson gave up with `Document nesting depth (501) exceeds the maximum allowed (500...)`, and
the client got a 500. And with `open-in-view=false` it does not even come that far, because the lazy list has no session any
more. That is why this project returns an `OrderSummary` DTO (chapter 12): you decide exactly what is loaded and sent.
:::

:::step{type=recap title="What you can do now"}
You can now map and load related data, efficiently:

- A **foreign key** column on the "many" side links rows: one order, many items.
- **`@ManyToOne` + `@JoinColumn(name = "...")`** on the owning (many) side; **`@OneToMany(mappedBy = "...")`** on
  the other; **`cascade = CascadeType.ALL`** to save and delete them together.
- The column is filled from the owning side only. A method like **`order.addItem(item)`** sets both sides; without it the item
  is saved, but it belongs to no order.
- **Many-to-many** needs a **join table** with one row per pair (`@ManyToMany` + `@JoinTable`). **One-to-one** is a foreign key
  that is `unique`.
- `@OneToMany` collections are **lazy** by default: loaded when first touched, inside an open session
  (`@Transactional`). `spring.jpa.open-in-view=false` makes that session end with the method.
- **N+1**: a list of N entities plus one query per entity for a lazy relationship. Spot it in the SQL log.
- Fix it with a `@Query` in **JPQL** (it talks about entities and fields) that has a **`join fetch`**, or a
  **`left join fetch`** when parents without children must stay in the list.
- Return **DTOs**, not entities with relationships.

:::photo{src="/lesson-images/spring/spring-21-notes.webp" alt="Sketchnote: Relationships and N+1. A foreign key on the many side links rows; JPA maps it to Java references. Flow: @ManyToOne with @JoinColumn, @OneToMany with mappedBy, lazy list, join fetch. Remember: @OneToMany lists are lazy by default and load when touched; N+1 means one query per row; read the SQL log; join fetch loads them in one query." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 22: when there are thousands of products, nobody wants them all at once. Paging, sorting and your own queries.
:::
