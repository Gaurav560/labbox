:::step{type=story title="The capstone: your checkout"}
This is the last chapter, and it is different from the others. There is very little new to learn. Instead, you
build the most important endpoint of any shop, **checkout**, mostly on your own, using what you learned across the
whole course.

A customer sends their email and the items they want. Your API checks the input, takes the items from stock, works
out the total from the shop's own prices, saves the order, and answers with where to find it. If anything is wrong,
it answers with a clear problem, and **nothing in the database changes**. That one endpoint touches almost every
chapter: request bodies, validation, layers, entities, repositories, transactions, status codes and errors.

Take your time with it. When it passes, you will have built a real piece of a real backend, the way it is done in
production.

:::mission
Build `POST /checkout` and its error answers, so a failed checkout never changes anything.
:::
:::

:::step{type=concept title="The contract: what checkout must do"}
Before any code, the contract. This is how teams start: agree on the requests and responses first.

**The request:**

```json
POST /checkout
{"customerEmail": "asha@shop.in", "items": [{"sku": "KUL-1", "quantity": 2}, {"sku": "CUS-1", "quantity": 1}]}
```

**The answers:**

- **201 Created**, a `Location: /orders/{id}` header, and the order as the body, with its `id`, `customerEmail` and
  `totalPaise`.
- **400** with a problem titled `Invalid request` and an `errors` map, when the body breaks the rules (a bad email,
  no items, a quantity of 0).
- **409 Conflict** with a problem titled `Out of stock`, a detail that says which item, and the `sku`, when there is not
  enough of an item, or the sku does not exist.

**The rules:**

- The total is calculated **on the server**, from the shop's own prices. Never from the request.
- Stock goes down by the quantities bought.
- **All or nothing**: if any item fails, no stock changes and no order is saved.

The stock starts at: Mango kulfi (KUL-1) 10 at Rs 20, Samosa (SAM-1) **1** at Rs 18, Fruit custard (CUS-1) 5 at Rs 30.
:::

:::step{type=concept title="What is already built, and what you build"}
Open the project's file tree. It is layered, like chapter 14:

**Ready for you:**

- `CheckoutRequest`: the request body, a record with validation rules already on it (`@NotBlank @Email` email,
  `@NotEmpty` items, each line with a `@NotBlank` sku and a `@Positive` quantity, and `@Valid` on the lines so
  each line is checked too, chapter 16). A line is a record inside that record: its type is `CheckoutRequest.Line`.
- `StockItem` (entity: sku, name, price, quantity, and a `take(n)` method that throws `OutOfStockException` when
  there is not enough), `ShopOrder` (entity: id, email, total), and their repositories.
- `OutOfStockException`, which carries the sku.
- `CheckoutController` with `GET /orders/{id}`.
- The settings, among them `spring.jpa.open-in-view=false` (chapter 21): the service works with the database, and the
  controller does not.

**Yours to build:**

1. `CheckoutService.checkout(...)`: the business logic, in one transaction.
2. `POST /checkout` in `CheckoutController`.
3. Two handlers in `ApiErrors`: out of stock, and invalid requests.

Each piece is something you have done before, in an earlier chapter. The next steps point you to which one.
:::

:::step{type=concept title="The service: one transaction, server-side prices" file="30-capstone/src/main/java/com/shop/checkout/CheckoutService.java"}
`CheckoutService` is on the right. Its `checkout` method should:

1. run in **one transaction** (chapter 23);
2. for each line of the request: find the `StockItem` by sku (an unknown sku counts as out of stock: throw
   `OutOfStockException` with that sku), call `take(quantity)`, and add `price x quantity` to the total;
3. save a new `ShopOrder` with the email and the total, and return it.

Here is one small piece of such a service, from a library that lends a book:

```java
@Transactional
public Loan lend(String isbn, String reader) {
    Book book = books.findById(isbn).orElseThrow(() -> new NoCopyLeftException(isbn));
    book.takeOneCopy();                          // throws NoCopyLeftException when none is left
    return loans.save(new Loan(isbn, reader));
}
```

It is one book and no money. The lines of a checkout, and the total, are yours to work out.

Notice that `book.takeOneCopy()` is never followed by `save(book)`. Inside a transaction, JPA tracks the entities it
loaded and writes their changes at commit (chapter 23). **Outside** a transaction nobody tracks them, and the change is
lost without any error. We took `@Transactional` away from our finished checkout to see it: one customer bought all ten
kulfis, and then the next one bought ten more.

The transaction also does the "all or nothing". If the second item of an order runs out, the first item's change is
rolled back too:

:::trace{title="checkout: KUL-1 x1, then SAM-1 x5 (only 1 left)"}
| step | KUL-1 stock | SAM-1 stock | total |
|---|---|---|---|
| transaction starts | 10 | 1 | 0 |
| take 1 KUL-1 | 9 | 1 | 2000 |
| take 5 SAM-1 | 9 | 1 | OutOfStockException |
| rollback | 10 | 1 | the error handler answers 409 |
:::
:::

:::step{type=predict title="Guess first"}
:::question
Why is the total worked out from `StockItem` prices, and not taken from a price field in the request?
:::
- [ ] The server works faster with its own numbers
- [x] A client can send any price it likes
- [ ] JSON has no exact way to write a price
:::explain
Never trust prices, totals, roles or other users' ids from a request. Anyone can send any JSON. The server decides
from its own database.
:::
:::

:::step{type=concept title="The endpoint, and the errors"}
**`POST /checkout`** in `CheckoutController` does three things, and no business logic:

- it takes the body as a `CheckoutRequest`, checked against the rules the record carries (chapters 12 and 16);
- it calls the service;
- it answers **201**, with the address of the new order in `Location` and the order as the body (chapter 13).

**`ApiErrors`** needs two handlers, and both answer with a problem (chapter 17):

| what happened | status | title | also |
|---|---|---|---|
| the service threw `OutOfStockException` | 409 | `Out of stock` | the exception's own message as the detail, and a property `sku` with the sku |
| the body breaks the rules | 400 | `Invalid request` | a property `errors`: each field with its message |

Chapter 17 has the name of the exception that Spring throws in the second case, and the way to get the fields out of it. One
field can break two rules at once: an email of three spaces is blank, and it is not an address either. One of its two
messages is enough then.

The service's exception travels up through the controller to the advice. The transaction has already rolled back by
then, so the client gets a clear 409 **and** the stock is untouched.
:::

:::step{type=task task=checkout title="Your turn: POST /checkout"}
Build the **service** and the **endpoint** (the first two pieces).

You have written every import line you need in an earlier chapter, and your own files still hold them. For the service, look
into `/workspace/23-transactions/src/main/java/com/shop/stock/OrderService.java`; for the endpoint, into
`/workspace/16-validation/src/main/java/com/shop/product/ProductController.java`. If one is missing, the build stops with
`cannot find symbol` and names the class.

Then build the app and start it in Terminal 1:

```bash run
cd /workspace/30-capstone && mvn -q -o package -DskipTests && java -jar target/capstone.jar
```

Send a checkout from a second terminal, and then read the order it made:

```bash run
curl -i -X POST localhost:8080/checkout -H "Content-Type: application/json" -d '{"customerEmail": "asha@shop.in", "items": [{"sku": "KUL-1", "quantity": 2}, {"sku": "CUS-1", "quantity": 1}]}'; echo; curl localhost:8080/orders/1
```

```text
HTTP/1.1 201
Location: /orders/1
Content-Type: application/json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:10:12 GMT

{"customerEmail":"asha@shop.in","totalPaise":7000,"id":1}
{"customerEmail":"asha@shop.in","totalPaise":7000,"id":1}
```

2 kulfis (Rs 40) + 1 custard (Rs 30) = Rs 70, so 7000 paise. (These are the answers our lab machine gave.)

Did the stock go down? There were ten kulfis, so eight are left. Try to buy nine:

```bash run
curl -i -X POST localhost:8080/checkout -H "Content-Type: application/json" -d '{"customerEmail": "asha@shop.in", "items": [{"sku": "KUL-1", "quantity": 9}]}'
```

This must fail. It answers with a bare `500` for now, because the clear error answer is the next task. A `201` here means
that the stock never went down. Press **Check**.

Usual slips:

- No `@Transactional` on `checkout`. The order is saved, but the stock stays as it was.
- No `@Valid` on the request body. Then a quantity of -3 is accepted. We tried it: the total was `-6000`, so the shop owed
  the customer money.
- `ResponseEntity.ok(...)` instead of `created(...)`: 200 instead of 201, and no `Location`.
:::

:::step{type=task task=checkout_errors title="Your turn: clear errors, nothing half-done"}
Add the two handlers to **`ApiErrors`**. One import is new, because the exception lives in another package now:

```java
import com.shop.checkout.OutOfStockException;
```

The other imports are in your own `/workspace/17-errors/src/main/java/com/shop/ApiErrors.java`.

Stop the app with Ctrl+C, build and start again in Terminal 1 (the stock is back at its first numbers then):

```bash run
cd /workspace/30-capstone && mvn -q -o package -DskipTests && java -jar target/capstone.jar
```

In the second terminal, order one kulfi and five samosas. There is only one samosa:

```bash run
curl -i -X POST localhost:8080/checkout -H "Content-Type: application/json" -d '{"customerEmail": "ravi@shop.in", "items": [{"sku": "KUL-1", "quantity": 1}, {"sku": "SAM-1", "quantity": 5}]}'
```

```text
HTTP/1.1 409
Content-Type: application/problem+json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:10:12 GMT

{"detail":"Not enough stock for SAM-1","status":409,"title":"Out of stock","sku":"SAM-1"}
```

An unknown sku is out of stock too:

```bash run
curl -X POST localhost:8080/checkout -H "Content-Type: application/json" -d '{"customerEmail": "ravi@shop.in", "items": [{"sku": "NOPE", "quantity": 1}]}'
```

```text
{"detail":"Not enough stock for NOPE","status":409,"title":"Out of stock","sku":"NOPE"}
```

And a request that breaks the rules:

```bash run
curl -i -X POST localhost:8080/checkout -H "Content-Type: application/json" -d '{"customerEmail": "not-an-email", "items": []}'
```

```text
HTTP/1.1 400
Content-Type: application/problem+json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:10:12 GMT
Connection: close

{"status":400,"title":"Invalid request","errors":{"items":"must not be empty","customerEmail":"must be a well-formed email address"}}
```

Those are our lab machine's answers. (As in chapter 17, the two `errors` fields come in no fixed order. We saw both.)

Last, the promise of the contract: a failed checkout changes nothing. The first request above took a kulfi before the
samosas ran out. If it was **put back**, all ten are still for sale:

```bash run
curl -X POST localhost:8080/checkout -H "Content-Type: application/json" -d '{"customerEmail": "asha@shop.in", "items": [{"sku": "KUL-1", "quantity": 10}]}'
```

```text
{"customerEmail":"asha@shop.in","totalPaise":20000,"id":1}
```

Ten kulfis for Rs 200, and the order has the number 1: the failed ones left no trace. Press **Check**.

Usual slips:

- The `sku` property is forgotten on the 409, or the detail is missing (`forStatus` instead of `forStatusAndDetail`).
- `findById(...).orElseThrow()` without an exception of your own. An unknown sku then ends in a 500.
- The handlers are written in `CheckoutController`. They work there too, but only for that controller. A class with
  `@RestControllerAdvice` covers the whole app.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Two customers check out the last samosa at exactly the same moment. Can both succeed with this design?
:::
- [ ] No: the transaction of the first one locks the item
- [ ] No: the second one finds the item deleted
- [x] Yes: both may read the quantity 1 before one of them commits
:::explain
Transactions make each checkout all-or-nothing, but two of them can still read the same old value. We let 20 customers
buy our one samosa at the same moment: 10 of them got an order for it. Real shops add
**optimistic locking** (a `@Version` field: the second commit fails and can be retried) or an atomic
`UPDATE ... SET quantity = quantity - ? WHERE sku = ? AND quantity >= ?`. Both are worth learning next, after this
course.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The phone app's network drops just after it sends the checkout, so it retries. What could go wrong?
:::
- [x] The customer may get two orders
- [ ] Nothing, because a POST is safe to repeat
- [ ] The second request always gets a 409
:::explain
POST creates something each time. Production checkouts accept an **idempotency key** (a unique id the client sends
with the request): a retry with the same key returns the first result instead of creating a second order.
:::
:::

:::step{type=try title="At home: your shop as a Docker image" file="30-capstone/Dockerfile" line="1-15"}
Your jar runs on every computer that has Java 25. So a server would need Java first, in the right version, and so would the
next server. Most teams pack everything into one thing instead: a **container image**. It holds a small Linux, Java, and your
jar. **Docker** starts it in the same way on your laptop, on a test server and in the cloud.

This step is for **your own computer**, because this machine has no Docker. It is optional: Check does not ask for it. You need
only Docker, not even Java or Maven.

The recipe for an image is a **Dockerfile**. This project has one, on the right. Read it from top to bottom:

| Lines | What they do |
|---|---|
| `FROM maven... AS build` | Start from a ready image with Maven and a JDK. This part only builds the jar. |
| `COPY pom.xml`, then `RUN mvn ... go-offline` | Load the libraries, before your code comes in. Docker remembers each finished line. As long as the pom stays the same, it never loads them again. |
| `COPY src`, then `RUN mvn ... package` | Now your code, and the jar as in chapter 2. |
| `FROM eclipse-temurin:25-jre` | Start again from a smaller image. It has Java to **run** programs (a JRE), but no compiler and no Maven. |
| `COPY --from=build` | Take only the jar out of the first part. |
| `USER 1000` | Run as an ordinary user, not as root. |
| `ENTRYPOINT` | The command that starts the container. |

Pack the project, without `target`:

```bash run
cd /workspace && tar -czf shop.tgz --exclude=target 30-capstone && ls -lh shop.tgz
```

In VS Code (the switch **IDE | Lite** beside the terminal's tabs), right-click `shop.tgz` in the list of files and choose
**Download...**. On your computer, unpack it, build the image and start it:

```bash
tar -xzf shop.tgz
cd 30-capstone
docker build -t shop-api:1.0 .
docker run --rm -p 8080:8080 shop-api:1.0
```

`-p 8080:8080` opens the container's port 8080 on your computer. The checkout from before gives the same answer as here:

```bash
curl -X POST localhost:8080/checkout -H "Content-Type: application/json" -d '{"customerEmail": "asha@shop.in", "items": [{"sku": "KUL-1", "quantity": 2}, {"sku": "CUS-1", "quantity": 1}]}'
```

```text
{"customerEmail":"asha@shop.in","totalPaise":7000,"id":1}
```

On our laptop the first build took 2 minutes, almost all of it for downloads. After a change in one Java class it took 17
seconds. The image needs 579 MB on the disk, and 167 MB travel to a server.

Settings still come from outside, as in chapter 7. `-e` gives the container an environment variable:

```bash
docker run --rm -p 8080:9000 -e SERVER_PORT=9000 -e LOGGING_LEVEL_ROOT=warn shop-api:1.0
```

So one image serves everywhere: the test server and production differ only in their settings. To bring it to a server you push
it to a **registry**, a store for images (`docker push`), and the server pulls it from there. Kubernetes does this for many
servers at once, and asks the health endpoints of chapter 27 before it sends customers to a new copy.

(Spring Boot's Maven plugin can also build an image without any Dockerfile: `mvn spring-boot:build-image`.)
:::

:::step{type=deep-dive title="What a production checkout adds"}
What you built is correct as long as customers come one after the other. When many come at once, the last item can be
sold more than once (see the first question above). A production checkout adds:

- **Concurrency**: `@Version` optimistic locking or atomic updates for the last-item race.
- **Idempotency keys**, so retries never create duplicate orders.
- **Payment outside the transaction**: never hold database locks while calling a payment provider (chapter 29). Save
  the order as `PENDING`, call the provider, then mark it `PAID` or `FAILED`.
- **An outbox**: emails and invoices are sent reliably after the commit, from a table, so a crash cannot lose them or
  send them for an order that rolled back.
- **Metrics and alerts** on checkout successes, failures and latency (chapter 27).

Each of these is a good next step to study once this course is done.

**What this course leaves out.** You will meet these things in your first job, and they are worth learning next:

- users in a database, who log in once and then send a **token** (JWT) with every request;
- a database server such as **PostgreSQL** in the place of H2;
- a description of your API that other teams can read and try out (**OpenAPI**, with its page Swagger UI);
- the permission for web pages from another address to call your API (**CORS**);
- running your image on real servers, with a name, HTTPS and more than one copy: a cloud, or **Kubernetes**.
:::

:::step{type=recap title="You have built a Spring Boot API"}
Look back at what you have learned, from "what is a framework" to a working checkout:

- **Foundations**: HTTP and JSON, Maven, how Spring Boot starts, beans and dependency injection, configuration and
  profiles, auto-configuration and its conditions, the life of a bean.
- **REST APIs**: how Spring handles a request, reading paths, parameters, headers and bodies, DTOs, a second version of an
  endpoint, status codes and `ResponseEntity`, layers, PUT and PATCH, validation, `ProblemDetail` errors, filters and
  interceptors.
- **Data**: JPA entities, Spring Data repositories and derived queries, all three kinds of relationships and the N+1
  problem, paging, JPQL and plain SQL, transactions and an aspect of your own, Flyway migrations.
- **Production basics**: tests for controllers, for queries and for the whole app, logs, health checks and numbers of your
  own, security with hashed passwords, calling other services with timeouts, and a job on a clock.

Three things from this list are not in your checkout. It has no login, it has no test of its own, and Hibernate still
makes its tables new at every start. A shop that goes live needs all three. If you want to go on, add them to this
project, one at a time: tests as in chapters 25 and 26, migrations as in chapter 24, a login as in chapter 28. The
`pom.xml` of each of these chapters shows which starters it needs. We did it on our lab machine, and it worked without the
internet, because all the libraries are there.

(Finish this chapter's two tasks first. Once your checkout asks for a login, **Check** cannot get in any more.)

:::photo{src="/lesson-images/spring/spring-30-notes.webp" alt="Sketchnote: The checkout capstone. One endpoint that uses the whole course, all or nothing. Flow: validate the request, take the stock, price it on the server, save the order, 201 with Location. Remember: never trust prices from the request; one transaction for the whole checkout; out of stock gives 409 and nothing changes; invalid input gives 400 with every field." ai="true"}
One page of notes for this chapter.
:::

These are the building blocks of nearly every Spring Boot service running in production today. You do not just know
the annotations: you know what Spring is doing underneath each one, how to read its logs and errors, and how to check
your own work. Well done.
:::
