:::step{type=story title="Thousands of products"}
The Shop API's catalogue will not stay at six products. A real shop has thousands, a marketplace millions.
`GET /products` returning **all** of them would send megabytes of JSON, make the database read every row, and
make the phone app freeze while it draws a list nobody scrolls to the end of. Every shopping app you have used
shows products **a page at a time**, sorted by what you chose.

Spring Data makes paging and sorting almost free: one parameter, and the database returns exactly one page. This
chapter adds that, and then teaches you to write your own queries when a method name is not enough: **JPQL**
with `@Query`.

:::mission
Serve products a page at a time with sorting, and write a price-range query in JPQL.
:::
:::

:::step{type=concept title="Paging in the database: offset and limit"}
Libraries solved this problem long before databases: a card catalogue is the whole collection, but you only ever
pull out **one drawer at a time**. A page is a drawer.

:::photo{src="/lesson-images/spring/card-catalog.webp" alt="Rows of small wooden drawers with brass label holders in a library card catalogue, with a pull-out shelf" credit="TBurmeister (WMF)" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Card_catalog_at_the_Indiana_State_Library_-_cabinet_exterior.jpg"}
A library card catalogue: everything is there, one drawer at a time, which is exactly how an API serves a big list.
:::

To return page 2 of a list sorted by name, with 20 items per page, the database needs three instructions:
**sort** by name, **skip** the first 20 rows (page 1), and **return** the next 20. In SQL:

```sql
select ... from product order by name offset 20 rows fetch first 20 rows only
```

The skip is the **offset**, the size is the **limit**. The important part: the database does it. Only 20 rows
leave the database, however many products there are.

There is one more thing a client usually wants: **how many pages are there in total?** (To show "page 2 of 47".)
That needs a second, cheap query: `select count(...) from product`. (When the last page is not full, Spring Data can work
the total out by itself, and skips the count.)

Pages are numbered **from 0** in Spring Data: `page=0` is the first page. Keep that in mind; it surprises
everyone once.

:::

:::step{type=concept title="Pageable and Page"}
Spring Data wraps all of that in two types:

- **`Pageable`**: "which page, how big, sorted how". It is the *question*.
- **`Page<T>`**: one page of results, plus the totals. It is the *answer*.

Every `JpaRepository` already has `findAll(Pageable pageable)`. And here is the nice part: if a controller
method has a **`Pageable` parameter**, Spring **builds it from the query string for you**:

```java
@GetMapping("/customers")
public Page<Customer> list(Pageable pageable) {
    return customers.findAll(pageable);
}
```

```text
GET /customers?page=0&size=20&sort=name           first 20, by name
GET /customers?page=3&size=10&sort=city,desc      page 4 of 10 per page, by city Z to A
GET /customers                                    defaults: page 0, size 20, unsorted
```

`sort` takes a field name, and optionally `,asc` or `,desc`. You can even repeat it:
`sort=city&sort=name` sorts by city, then by name within each city.

Sort whenever you page. Without a sort, a database may give the rows in any order, and in another order for the next page.
Then one customer could turn up on two pages, and another one on none.
:::

:::step{type=try title="Today: everything, every time" file="22-paging/src/main/java/com/shop/product/ProductController.java" line="18-23"}
`ProductController.all()`, on the right, returns `findAll()`: every product. Build the app and start it in Terminal 1, with
SQL logging:

```bash run
cd /workspace/22-paging && mvn -q -o package -DskipTests && java -jar target/paging.jar --spring.jpa.show-sql=true
```

In the second terminal, ask for page 1 with two products on each page, sorted by name:

```bash run
curl "localhost:8080/products?page=1&size=2&sort=name"
```

```text
[{"name":"Mango kulfi","pricePaise":2000,"category":"sweets","sku":"KUL-1","id":1},{"name":"Fruit custard","pricePaise":3000,"category":"sweets","sku":"CUS-1","id":2},{"name":"Samosa","pricePaise":1800,"category":"snacks","sku":"SAM-1","id":3},{"name":"Kachori","pricePaise":2200,"category":"snacks","sku":"KAC-1","id":4},{"name":"Bhel puri","pricePaise":4000,"category":"snacks","sku":"BHE-1","id":5},{"name":"Vada pav","pricePaise":2500,"category":"snacks","sku":"VAD-1","id":6}]
```

All six products come back, and they are not sorted. The parameters are ignored, because nothing in the method reads them.
:::

:::step{type=task task=paged_products title="Your turn: products a page at a time"}
Change `ProductController.all()` so that `GET /products` answers with **one page** of products. The client chooses the page,
its size and the order with `page`, `size` and `sort`. The answer holds the products of that page **and** the totals.

Let Spring read the query string, and let the database do the paging. New imports for this task (Java has other classes
called `Pageable`, so take exactly these):

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
```

Build and start again in Terminal 1:

```bash run
cd /workspace/22-paging && mvn -q -o package -DskipTests && java -jar target/paging.jar --spring.jpa.show-sql=true
```

And ask for the second page of two, by name, in the second terminal:

```bash run
curl "localhost:8080/products?page=1&size=2&sort=name"
```

```text
{"content":[{"name":"Kachori","pricePaise":2200,"category":"snacks","sku":"KAC-1","id":4},{"name":"Mango kulfi","pricePaise":2000,"category":"sweets","sku":"KUL-1","id":1}],"page":{"size":2,"number":1,"totalElements":6,"totalPages":3}}
```

Read the answer: `content` is the page (Kachori and Mango kulfi: positions 3 and 4 by name, because page 0 held
Bhel puri and Fruit custard), and `page` tells the client everything it needs for a pager: 6 products, 3 pages,
this is number 1. And Terminal 1 shows the two queries from the first step:

```text
Hibernate: select p1_0.id,p1_0.category,p1_0.name,p1_0.price_paise,p1_0.sku from product p1_0 order by p1_0.name offset ? rows fetch first ? rows only
Hibernate: select count(p1_0.id) from product p1_0
```

(The shape `content` plus `page` comes from one line that is already in this project's `application.properties`:
`spring.data.web.pageable.serialization-mode=via-dto`. Without that line, Spring Data writes its own page object as it is. It
has many more fields, and a warning in the log says that its shape can change between versions.)

Press **Check**.

Usual slips: a method that says it returns `List<Product>` (it does not compile, because a `Page` is not a `List`), calling
`findAll()` without passing the `Pageable` on, or asking for `page=2` and expecting the second page (pages start at 0). And do
not read all products and cut the page out in Java. The answer looks the same, but the whole table leaves the database for
every page.
:::

:::step{type=concept title="When a name is not enough: @Query and JPQL"}
Derived queries (chapter 20) cover most simple questions. For anything more, you write the query yourself, with
**`@Query`** on a repository method. You already used one for `join fetch` in chapter 21.

The language is **JPQL** (Jakarta Persistence Query Language). It looks like SQL, with one big difference: it
talks about your **entities and their fields**, not tables and columns:

```java
@Query("select c from Customer c where c.city = :city and c.joinedOn >= :since order by c.name")
List<Customer> joinedRecently(@Param("city") String city, @Param("since") LocalDate since);
```

- `from Customer c`: the **entity** `Customer` (not the table `customer`), with a short name `c`.
- `c.city`, `c.joinedOn`: entity **fields**, in Java's camelCase (Hibernate maps `joinedOn` to `joined_on`).
- `:city`, `:since`: **named parameters**. `@Param("city")` connects each method parameter to its name. (Spring Boot
  projects like ours compile with `-parameters`, so Spring can also read the names of the parameters themselves, and it
  works without `@Param`. Many projects write it all the same.)
- `select c`: return whole `Customer` entities.

Why not plain SQL? JPQL keeps working if you rename a column (you only change the entity mapping), it is checked
when the app starts (a misspelt field stops the start-up), and Hibernate translates it for whichever database you
use. (A query that only plain SQL can express is possible too, with `@Query(value = "...", nativeQuery = true)`, or with
`JdbcClient`, which you meet at the end of this chapter.)

Never build a query by gluing strings with user input: `"... where city = '" + city + "'"`. That is how **SQL
injection** happens. Parameters (`:city`) are always passed safely, separately from the query text.
:::

:::step{type=task task=price_range title="Your turn: a price range in JPQL"}
1. In `ProductRepository`, write a method **`inPriceRange(int min, int max)`** with a `@Query` in JPQL: the products
   whose price is **between** `min` and `max` (both included), **cheapest first**. Use named parameters.
2. In `ProductController.priceRange`, return its result.

New imports for `ProductRepository.java` (the last one only if you write `@Param`):

```java
import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
```

Hint for JPQL: `between ... and ...` includes both ends, and the entity's field is `pricePaise`.

Build and start again in Terminal 1:

```bash run
cd /workspace/22-paging && mvn -q -o package -DskipTests && java -jar target/paging.jar --spring.jpa.show-sql=true
```

And try it in the second terminal:

```bash run
curl "localhost:8080/products/price-range?min=2000&max=3000"
```

```text
[{"name":"Mango kulfi","pricePaise":2000,"category":"sweets","sku":"KUL-1","id":1},{"name":"Kachori","pricePaise":2200,"category":"snacks","sku":"KAC-1","id":4},{"name":"Vada pav","pricePaise":2500,"category":"snacks","sku":"VAD-1","id":6},{"name":"Fruit custard","pricePaise":3000,"category":"sweets","sku":"CUS-1","id":2}]
```

Terminal 1 shows your JPQL, translated to SQL:

```text
Hibernate: select p1_0.id,p1_0.category,p1_0.name,p1_0.price_paise,p1_0.sku from product p1_0 where p1_0.price_paise between ? and ? order by p1_0.price_paise
```

Press **Check**.

Usual slips:

- `price_paise` (the column) instead of `pricePaise` (the field) in JPQL. The app stops with
  `Could not resolve attribute 'price_paise' of 'com.shop.product.Product'`.
- `from product` (the table) instead of `from Product` (the entity): `Could not resolve root entity 'product'`.
- The name after the colon and the name in `@Param` are not the same. The app starts, but the request gets a 500.
:::

:::step{type=try title="Plain SQL with JdbcClient: a price report" file="22-paging/src/main/java/com/shop/report/PriceReport.java" line="19-21"}
Every query so far gave back whole products. Some questions have another kind of answer. The owner of the shop asks: "How
many products do we have in each category, and how far apart are their prices?" The answer is not a product. It is one
line for each category, worked out from many rows.

For such questions, many teams write the SQL themselves. Spring's **`JdbcClient`** sends it to the database and makes an
object out of every row that comes back. It came into this project with the JPA starter, so it is ready to use.

The project has a small report that is not finished yet. `CategoryPrices` is one line of it:

```java
public record CategoryPrices(String category, int products, int cheapest, int dearest) {
}
```

`ReportController` answers `GET /reports/prices`. `PriceReport`, on the right, should read the lines from the database, but it
gives back an empty list. Replace its `return` line with this:

```java
        return jdbc.sql("""
                        select category, count(*) as products, min(price_paise) as cheapest, max(price_paise) as dearest
                        from product
                        where price_paise >= :min
                        group by category
                        order by category
                        """)
                .param("min", min)
                .query(CategoryPrices.class)
                .list();
```

From top to bottom:

- **`sql(...)`** takes real SQL, with the **table** `product` and its **column** `price_paise`. (Between `"""` and `"""` a text
  may go over several lines.) `group by category` makes one row out of all products of a category, and `count`, `min` and
  `max` look at the products behind that row.
- **`param("min", min)`** fills in `:min`. As in JPQL, the value travels apart from the query, so it is safe from SQL injection.
- **`query(CategoryPrices.class)`** makes a `CategoryPrices` out of each row. Every column finds its place in the record by its
  **name**. That is why the SQL says `as products`, `as cheapest` and `as dearest`.
- **`list()`** gives you all rows. When you expect at most one, take `optional()`.

Build and start again in Terminal 1. This time a log setting shows the SQL, because `show-sql` only knows what Hibernate sends:

```bash run
cd /workspace/22-paging && mvn -q -o package -DskipTests && java -jar target/paging.jar --logging.level.org.springframework.jdbc.core=debug
```

Ask for the report in the second terminal, first over all products, then only over those that cost Rs 20 or more:

```bash run
curl localhost:8080/reports/prices; echo; curl "localhost:8080/reports/prices?min=2000"
```

```text
[{"category":"snacks","products":4,"cheapest":1800,"dearest":4000},{"category":"sweets","products":2,"cheapest":2000,"dearest":3000}]
[{"category":"snacks","products":3,"cheapest":2200,"dearest":4000},{"category":"sweets","products":2,"cheapest":2000,"dearest":3000}]
```

Six products, two lines. In the second answer the samosa for 1800 paise is out, so only three snacks are left. Terminal 1
shows what the database received, with a `?` in the place of the value:

```text
o.s.jdbc.core.JdbcTemplate               : Executing prepared SQL statement [select category, count(*) as products, min(price_paise) as cheapest, max(price_paise) as dearest
from product
where price_paise >= ?
group by category
order by category
]
```

(`JdbcTemplate` is the older class that does the work behind `JdbcClient`. You will meet it in many projects.)

Which one do you take, and when?

| | JPQL with `@Query` | SQL with `JdbcClient` |
|---|---|---|
| speaks of | entities and their fields | tables and their columns |
| gives you | entities, which you can change and save | any record you like, only to read |
| a typing mistake shows | when the app starts | when the query runs |
| good for | the daily work with your objects | reports, and SQL that only your database knows |

Take the third line seriously. We wrote `min(price)` instead of `min(price_paise)`. The app started without a word. Only the
first request got a `500`, and the log said `Column "PRICE" not found`. So a query like this one needs a test that runs it on
a real database. You write your first tests of that kind in chapter 26.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A client wants the first 10 products. Which request?
:::
- [ ] /products?page=1&size=10
- [ ] /products?page=10&size=1
- [x] /products?page=0&size=10
:::explain
Spring Data numbers pages from 0. `page=1` would be products 11 to 20.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
In `@Query("select p from Product p where p.pricePaise < :max")`, what is `p.pricePaise`?
:::
- [x] A field of the entity `Product`
- [ ] A column of the table `product`
- [ ] A parameter of the repository method
:::explain
JPQL talks about entities and fields. Hibernate translates them to tables and columns.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why does a paged request run two queries?
:::
- [ ] One reads this page, the other reads the next one
- [x] One reads the rows of the page, the other counts all rows for the totals
- [ ] One reads the ids, the other reads the products
:::explain
The rows come with offset and limit; the totals need a `count`. If the client does not need totals (infinite
scroll), a `Slice` instead of a `Page` skips the count.
:::
:::

:::step{type=deep-dive title="Go deeper: page size limits, Slice, and keyset paging"}
**Limit the size.** A client can ask for `size=1000000`. Spring Data gives at most 2000 rows on one page: we asked, and the
answer said `"size":2000`. For most APIs that is still a lot. Set your own limit in `application.properties`:
`spring.data.web.pageable.max-page-size=100`. The size when the client names none (20) is
`spring.data.web.pageable.default-page-size`.

**The client chooses the sort field.** `?sort=prize`, a field that does not exist, gave a 500 on our lab machine, with
`No property 'prize' found for type 'Product'` in the log. It is the client's mistake, so a public API should answer 400: with
an exception handler (chapter 17), or by allowing only a short list of sort fields.

**Slice.** Return `Slice<T>` instead of `Page<T>` to skip the count query: you only learn whether there is a next
page. Good for infinite scrolling.

**Deep pages are slow.** `offset 100000` still makes the database walk past 100,000 rows. For huge tables, APIs
use **keyset paging**: "the next 20 after id 4711" (`where id > :last order by id`), which stays fast at any
depth. It is worth learning once you work with big tables.

**Pageable with your own queries.** A `@Query` method can also take a `Pageable` and return a `Page`; Spring Data
adds the sorting, offset and limit to your JPQL.

**Databases without SQL.** Some databases store documents or simple pairs of key and value instead of tables (**NoSQL**).
Spring Data has the same kind of repository for many of them: for MongoDB you write `extends MongoRepository<Product, String>`,
and `findByCategory` works there too. This course stays with SQL.
:::

:::step{type=recap title="What you can do now"}
Your API can now serve big catalogues:

- **Paging** is done by the database: `order by`, **offset**, **limit**; plus a `count` for the totals. Always sort
  when you page.
- A **`Pageable`** controller parameter is built from `?page=` (from 0), `&size=` and `&sort=field,asc|desc`;
  `findAll(pageable)` returns a **`Page<T>`**: `content` plus size, number, totalElements, totalPages.
- **`@Query`** with **JPQL** writes your own queries about entities and fields, with **named parameters**
  (`:name` + `@Param`), its entities and fields checked at start-up, safe from SQL injection.
- **`JdbcClient`** runs plain SQL and makes a record out of each row: for reports, whose lines are no entity. Mistakes in it
  show up only when it runs.

:::photo{src="/lesson-images/spring/spring-22-notes.webp" alt="Sketchnote: Paging and JPQL. Let the database return one page at a time. Flow: page, size and sort in the query string, a Pageable, order by with offset and limit, a Page with the totals. Remember: Spring Data pages start at 0; a Page costs a second count query; JPQL talks about entities and fields; named parameters keep queries safe." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 23: when one action changes several rows, they must all succeed or all fail. Transactions.
:::
