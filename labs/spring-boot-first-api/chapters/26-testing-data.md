:::step{type=story title="What a mock cannot test"}
In chapter 25 you replaced the service with a mock, and that was right: the test was about the controller. But
look at what a mock can never tell you. If a repository's query is wrong (wrong condition, wrong sort order, a
join that loses rows), a mock will happily return whatever you told it to. The test passes; the bug ships.

A query is only tested when it **actually runs against a database**. Spring Boot makes that easy and fast with a
second test slice, `@DataJpaTest`, which gives each test a real (in-memory) database, empty and clean. This
chapter teaches it, and one assertion detail that decides whether your test really protects you.

:::mission
Test `findByCategoryOrderByNameAsc` against a real database. The check runs your test on the correct repository,
and then on broken ones, whose query finds the wrong products or sorts them the wrong way.
:::
:::

:::step{type=concept title="@DataJpaTest: the data slice"}
**`@DataJpaTest`** starts only the data layer:

- your `@Entity` classes and your Spring Data repositories;
- an **embedded database** (H2), used instead of whatever `spring.datasource.url` says, so your tests never
  touch a real server's data;
- **a transaction around each test, rolled back at the end**. Whatever a test inserts disappears when it
  finishes, so every test starts with empty tables, and tests never affect each other.

No controllers, no services, no web layer. You inject the repository with `@Autowired`, and call it:

```java
@DataJpaTest
class CustomerRepositoryTest {

    @Autowired
    CustomerRepository repository;
}
```

A class of your own is left out too, even when it reads the database: the `PriceReport` of chapter 22 is one. We wrote a
`@DataJpaTest` for it, and it ended with `No qualifying bean of type 'com.shop.report.PriceReport' available`. One line above
the test class brings it in: `@Import(PriceReport.class)`, from `org.springframework.context.annotation`. With that line the
test passed.

The slice starts in two or three seconds (this chapter's took 2.1 seconds on our lab machine), and each test runs in
milliseconds. It also prints the SQL of every query, so you can watch your query reach the database.
:::

:::step{type=concept title="Arrange data that can prove something"}
A query test has the same three parts as any test:

1. **Arrange**: save the rows the query **should** find, *and* rows it **should not** find.
2. **Act**: call the query method.
3. **Assert**: check **exactly** which rows came back, and in which order.

The rows that should *not* be found matter as much as the others. Suppose you test "customers in Pune" and save
only Pune customers. A broken query that returns **everyone** would still pass. Save a Delhi customer too, and the
test can tell the difference.

The same for order: to test "sorted by name", save rows **out of order** (Ravi before Meera). If you save them
already sorted, a query that forgot to sort would still pass.

Think of it as: "what is the bug this test could catch?" Then arrange data where that bug would show.
:::

:::step{type=example title="Worked example: customers with at least 100 points"}
A shop has customers who collect points. The repository has a method `findByPointsGreaterThanEqual(int points)`, and
this is its test, with every import:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.jpa.test.autoconfigure.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class CustomerRepositoryTest {

    @Autowired
    CustomerRepository repository;

    @Test
    void findsCustomersWithEnoughPoints() {
        repository.save(new Customer("Asha", 100));      // arrange: exactly 100, must be found
        repository.save(new Customer("Ravi", 99));       // one point short, must NOT be found
        repository.save(new Customer("Meera", 250));

        List<String> names = repository.findByPointsGreaterThanEqual(100)     // act
                .stream().map(Customer::getName).toList();

        assertThat(names).containsExactlyInAnyOrder("Asha", "Meera");         // assert: these two, nobody else
    }
}
```

`.stream().map(Customer::getName).toList()` turns the list of customers into a list of their names. Names are easy to
compare, and easy to read when the test fails.

**`assertThat(...)`** comes from **AssertJ**, a library for checks that comes with the test starters. It reads like a
sentence, and its failure messages are very clear. To see one, we made the query wrong: `points > 100` instead of
`points >= 100`, a mistake that is easy to make. Our lab machine said:

```text
Expecting actual:
  ["Meera"]
to contain exactly in any order:
  ["Asha", "Meera"]
but could not find the following elements:
  ["Asha"]
```

Only the row with exactly 100 points could show that mistake. With 250 and 99 alone, the test would have passed.

:::trace{title="findsCustomersWithEnoughPoints"}
| step | rows in the customer table | result |
|---|---|---|
| save Asha, 100 | 1 | |
| save Ravi, 99 | 2 | |
| save Meera, 250 | 3 | |
| findByPointsGreaterThanEqual(100) | 3 | [Asha, Meera] |
| containsExactlyInAnyOrder("Asha", "Meera") | 3 | passes |
| test ends | 0: rolled back | the next test starts with an empty table |
:::
:::

:::step{type=concept title="Which assertion actually checks the order?"}
In the example, the order of the names did not matter. Often it does. AssertJ has several ways to compare a list, and
they check very different things. Take a query that must return the customers of Pune from A to Z, Meera and then
Ravi:

```java
assertThat(names).containsExactly("Meera", "Ravi");          // these elements, in THIS order, nothing else
assertThat(names).containsExactlyInAnyOrder("Ravi", "Meera"); // these elements, any order, nothing else
assertThat(names).contains("Meera", "Ravi");                  // at least these, any order, others allowed
assertThat(names).hasSize(2);                                 // only the number
```

Now imagine that the query is broken and returns them sorted **Z to A**: `[Ravi, Meera]`. Only the first line fails.
The other three all pass, and the bug ships.

When order is part of what you are testing (and `OrderBy` says it is), use **`containsExactly`**.
:::

:::step{type=predict title="Guess first"}
:::question
The broken query returns `[Ravi, Meera]` instead of `[Meera, Ravi]`. Which assertion catches it?
:::
- [x] assertThat(names).containsExactly("Meera", "Ravi")
- [ ] assertThat(names).containsExactlyInAnyOrder("Meera", "Ravi")
- [ ] assertThat(names).contains("Meera", "Ravi")
:::explain
Only `containsExactly` checks the order. The others pass on the broken query too.
:::
:::

:::step{type=try title="Your test file" file="26-testing-data/src/test/java/com/shop/product/ProductRepositoryTest.java"}
`ProductRepositoryTest` is on the right: a `@DataJpaTest` with no tests yet. The repository under test has:

```java
List<Product> findByCategoryOrderByNameAsc(String category);
```

and `Product` has a constructor `new Product(name, category)`. Run the (empty) tests:

```bash run
cd /workspace/26-testing-data && mvn -o test
```

`Tests run: 0`: nothing can fail yet. Your test comes next. As in chapter 25, you need no running app for it.
:::

:::step{type=task task=repository_test title="Your turn: test the category query" file="26-testing-data/src/test/java/com/shop/product/ProductRepositoryTest.java"}
Write a test in `ProductRepositoryTest` that proves two things about `findByCategoryOrderByNameAsc`: it returns the
products of **one category only**, and it returns them **sorted by name**. That decides what you save and what you
compare:

1. Save a few products of **two categories**, `"snacks"` and another one, with the snacks **out of alphabetical
   order** (for example Samosa, then a sweet, then Bhel puri, then Kachori).
2. Ask the repository for the snacks, and compare their names with the names you expect: **exactly these, in this
   order**.

Run it until it passes:

```bash run
cd /workspace/26-testing-data && mvn -o test
```

You can see your own query run. On our lab machine, near the end:

```text
Hibernate: select p1_0.id,p1_0.category,p1_0.name from product p1_0 where p1_0.category=? order by p1_0.name
[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 5.042 s -- in com.shop.product.ProductRepositoryTest
```

Then make it fail on purpose: expect "Samosa" first, run the same command again, read AssertJ's message, and put it
back. On our lab machine, the wrong expectation said:

```text
[ERROR]   ProductRepositoryTest.findsOneCategorySortedByName:26
Expecting actual:
  ["Bhel puri", "Kachori", "Samosa"]
to contain exactly (and in same order):
  ["Samosa", "Bhel puri", "Kachori"]
but there were differences at these indexes:
  - element at index 0: expected "Samosa" but was "Bhel puri"
```

(and a line for each of the other two positions). It shows what came back, what you expected, and exactly where
they differ. Press **Check**.

Usual slips:

- The snacks are saved in A to Z order already. Then a query that forgets to sort still passes.
- `contains` or `hasSize`: they ignore the order.
- `assertThat` from another library. With the one of Hamcrest, the class does not compile: `no suitable method found
  for assertThat(java.util.List<java.lang.String>)`. The import must be
  `static org.assertj.core.api.Assertions.assertThat`.
- No `@Autowired` above the repository field: `because "this.repository" is null`.
:::

:::step{type=task task=catches_query_bug title="Your turn: catch the wrong order" file="26-testing-data/src/main/java/com/shop/product/ProductRepository.java" line="9"}
The check swaps in a repository whose query returns the **right products in the wrong order**, once from Z to A, and
once in the order in which you saved them. It runs your test on each, and your test must fail on both.

This task may be green already: a good test for the first task passes both at once. Do the next part all the same. You see
your own test catch a bug, and that is what the chapter is about.

The repository is on the right. Put a query of your own above the method, one that sorts the wrong way (chapter 22 taught
`@Query`; it needs the import `org.springframework.data.jpa.repository.Query`):

```java
@Query("select p from Product p where p.category = :category order by p.name desc")
```

Now the query decides, and no longer the method's name. Run your test again, with the same command. On our lab machine:

```text
Expecting actual:
  ["Samosa", "Kachori", "Bhel puri"]
to contain exactly (and in same order):
  ["Bhel puri", "Kachori", "Samosa"]
```

Your test noticed. **Remove the `@Query` line** (and its import), see the test pass again, and press **Check**.

If your test did not fail, it is not checking the order yet: look at your data (are the snacks saved out of order?)
and at your assertion (does it check the order?).
:::

:::step{type=try title="One test for the whole app" file="26-testing-data/src/test/java/com/shop/WholeAppTest.java" line="1-3"}
Your repository test knows the query. The test of chapter 25 knew the controller, with a mock behind it. Neither can say
whether the parts **fit together**. Does the address exist? Does the category from the address reach the query? For such
questions you need one test that starts **everything**: controller, repository and database.

`WholeAppTest.java`, on the right, is still empty. Replace what is in it with this test:

```java
package com.shop;

import com.shop.product.Product;
import com.shop.product.ProductRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class WholeAppTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    ProductRepository repository;

    @Test
    void listsTheSnacksFromTheDatabase() throws Exception {
        repository.save(new Product("Samosa", "snacks"));
        repository.save(new Product("Mango kulfi", "sweets"));
        repository.save(new Product("Bhel puri", "snacks"));

        mvc.perform(get("/products?category=snacks"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(2))
                .andExpect(jsonPath("$[0].name").value("Bhel puri"))
                .andExpect(jsonPath("$[1].name").value("Samosa"));
    }
}
```

You know most of it from your two tests so far. The three annotations at the top are the new part:

- **`@SpringBootTest`** starts the whole app, with every bean. Only Tomcat stays out: `MockMvc` hands the requests to Spring
  directly, as in chapter 25.
- **`@AutoConfigureMockMvc`** creates that `MockMvc`. (`@WebMvcTest` brought its own.)
- **`@Transactional`** removes the rows of the test when it ends. `@DataJpaTest` did so by itself, `@SpringBootTest` does
  not.

And there is no mock. The request goes to the real controller, the controller asks the real repository, and the query runs
in the database. Run only this test:

```bash run
cd /workspace/26-testing-data && mvn -o test -Dtest=WholeAppTest
```

`Tests run: 1, Failures: 0`. Now make a mistake that no other test of this project can see. In `ProductController`, change
the address `"/products"` to `"/product"`, and run **all** tests:

```bash run
cd /workspace/26-testing-data && mvn -o test
```

On our lab machine, near the end:

```text
[ERROR]   WholeAppTest.listsTheSnacksFromTheDatabase:34 Status expected:<200> but was:<404>
[INFO] 
[ERROR] Tests run: 2, Failures: 1, Errors: 0, Skipped: 0
```

Your repository test still passed, because the query is still right. But every customer would have got a 404. Put the
address back, and run all tests once more.

So why not test everything like this? First, starting everything takes longer. In our small app you hardly notice it (3.4
seconds against 2.8 for the repository test, on our lab machine), in an app with hundreds of beans you do. Second, when such
a test fails, it only says that something between the address and the table is wrong, and you must search. So most teams
write many tests of single parts, and a few like this one for the requests that matter most. The hidden checks of this
course start the whole app too.

**One warning.** `@DataJpaTest` puts an empty database of its own in place of yours. `@SpringBootTest` does not. It uses the
address in `application.properties`, and the log of the run shows it: `url=jdbc:h2:mem:shop`. Here that is a database in
memory. If it were the address of the real shop, the test would write there.

(**Check** looks only at your repository test. This file is yours to play with.)
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Two tests in a `@DataJpaTest` class each save three products. How many products does the second test see before it saves anything?
:::
- [ ] 3
- [ ] 6
- [x] 0
:::explain
Each test runs in a transaction that is rolled back at the end, so the tables are empty again.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Why not test a repository with a mock?
:::
- [ ] A mock cannot return a list of objects
- [x] The query never runs, so the test cannot notice that it is wrong
- [ ] Mockito cannot make a mock of an interface
:::explain
The thing under test is the query itself. Only a real database runs it.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Your test for "customers in Pune" only saves Pune customers. Which bug can it NOT catch?
:::
- [ ] A query that finds nobody at all
- [ ] A query that looks for the wrong city
- [x] A query that ignores the city
:::explain
With only Pune rows in the table, "every customer" and "Pune customers" are the same list. Save a row that must
not be found.
:::
:::

:::step{type=deep-dive title="Go deeper: Testcontainers, and a test over real HTTP"}
**H2 is not production.** Most queries behave the same in H2 and PostgreSQL. Some do not (special functions, JSON
columns, locking). Teams that need certainty use **Testcontainers**: the test starts a real PostgreSQL in Docker
for the length of the run. Marked with `@ServiceConnection`, the container tells Spring Boot its address and password
by itself, and `@DataJpaTest` sees that this database was made for the test and does not replace it with H2. (Before
Spring Boot 3.4 you had to say so, with `@AutoConfigureTestDatabase(replace = Replace.NONE)`. Many projects still do.)

**Over real HTTP.** With `@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)` the test also starts
Tomcat, on a free port, and sends real requests over the network. Mind the clean-up then: Tomcat answers in threads of its
own, so `@Transactional` on the test no longer undoes what a request has saved. The test must delete it itself.
:::

:::step{type=recap title="What you can do now"}
You can now test queries properly:

- **`@DataJpaTest`** starts entities, repositories and an embedded database; each test runs in a **rolled-back
  transaction**, so tests never see each other's data.
- Arrange data that can **prove** something: rows that should be found, rows that should not, and rows **out of
  order** when order matters.
- **AssertJ**: `assertThat(list).containsExactly(...)` checks elements *and* order; `contains` and `hasSize` do not.
- A test's value is the bug it can catch. Ask "if someone breaks this, will my test notice?"
- **`@SpringBootTest`** with `@AutoConfigureMockMvc` starts the whole app: one request, the real controller, the real query.
  Write a few of them, to see that the parts fit together. `@Transactional` on the test removes its rows.

:::photo{src="/lesson-images/spring/spring-26-notes.webp" alt="Sketchnote: Testing the data layer. A query is only tested when it runs against a real database. Flow: save rows out of order, run the query, map to names, containsExactly. Remember: @DataJpaTest starts an embedded database; each test is rolled back; save rows that must not be found too; containsExactly checks the items and their order." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 27: when the app is running on a server, how do you know what it is doing? Logs and health checks.
:::
