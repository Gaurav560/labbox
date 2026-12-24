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

:::diagram{name="one-to-many"}
The order_id column in order_item points back to a row in orders.
:::

```text
orders                         order_item
+----+----------+              +----+---------------+----------+-------------+----------+
| id | customer |              | id | product       | quantity | price_paise | order_id |
+----+----------+              +----+---------------+----------+-------------+----------+
|  1 | Asha     |  <---------  |  1 | Mango kulfi   |        2 |        2000 |        1 |
|  2 | Ravi     |  <----+----  |  2 | Samosa        |        3 |        1800 |        1 |
+----+----------+       +----  |  3 | Fruit custard |        1 |        3000 |        2 |
                               +----+---------------+----------+-------------+----------+
```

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
  too. Save a new post with three comments, and all four rows are inserted.
:::

:::step{type=try title="The project, unmapped" file="21-relationships/src/main/java/com/shop/order/OrderItem.java" line="21-23"}
This chapter's project has `CustomerOrder` (in a table called `orders`, because `order` is a reserved word in
SQL) and `OrderItem`. Look at `OrderItem.java` on the right: the `order` field is a plain field, with no
mapping. Build the app and start it in Terminal 1:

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

:::step{type=concept title="Lazy loading: items arrive when you touch them"}
When JPA loads an order, does it also load its items? By default, for a `@OneToMany` list: **no**. The list is
**lazy**. JPA puts a placeholder in `items`, and only when your code first *uses* it (`order.getItems().size()`,
a loop over it) does JPA run a second query to fetch them.

That is usually a good idea. If a screen only shows customer names, loading every item of every order would
be wasted work.

There is one condition: the lazy loading needs an open connection to the database (a **persistence context**,
JPA's working session) at the moment you touch the list. That is why `OrderService`'s methods are marked
`@Transactional(readOnly = true)`: the session stays open for the whole method, so the items can still be
loaded inside it. (Chapter 23 is all about `@Transactional`; for now, read it as "keep the database session open for this
method".)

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

and `toSummary` calls `o.getItems()` for each order. Stop the app in Terminal 1 with `Ctrl+C`, and start it with SQL logging:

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

:::step{type=predict title="Quick check (1 of 3)"}
:::question
In a one-to-many between Order and OrderItem, which table has the foreign key column?
:::
- [ ] `orders`, because an order has the items
- [x] `order_item`, the table of the items
- [ ] A third table that links the two
:::explain
The link lives on the "many" side: each item row stores its order's id. That is why `@JoinColumn` goes on
`OrderItem.order`, and `mappedBy` on `CustomerOrder.items`.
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
