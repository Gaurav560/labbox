:::step{type=story title="When the client sends data"}
Reading data is half of an API. The other half is accepting it: a shop owner adds a new product, a
customer places an order, someone updates their address. That data arrives as **JSON in the request
body**, and your code needs it as a Java object.

This chapter covers that, and something just as important: **what you send back**. (The body is the part of a
request or response after the headers and the empty line, chapter 1.) Right now the Shop API
has a quiet data leak. Every product it returns includes `costPaise`, what the shop *paid* for it, which
customers (and competitors) should never see. The fix is a habit every professional API follows: separate
classes for what comes in, what is stored, and what goes out. They are called **DTOs**, and you will
understand exactly why they exist.

:::mission
Accept new products with `POST /products`, and stop leaking the shop's costs with a `ProductView`.
:::
:::

:::step{type=concept title="The project, and the leak" file="12-request-bodies/src/main/java/com/shop/product/Product.java" line="3-4"}
`Product.java` is on the right:

```java
public record Product(long id, String name, int pricePaise, int costPaise) { }
```

`costPaise` is what the shop paid the supplier. It is needed inside the shop (to calculate profit), but it
is **internal**. Now start the app and look at what `GET /products` sends to anyone who asks:

```bash run
cd /workspace/12-request-bodies && mvn -q -o package -DskipTests && java -jar target/request-bodies.jar
```

In a second terminal:

```bash run
curl localhost:8080/products
```

```text
[{"id":1,"name":"Mango kulfi","pricePaise":2000,"costPaise":900}, ...]
```

That is the start of what our lab machine sent. There it is: kulfi costs the shop Rs 9 (900 paise) and sells for
Rs 20 (2000 paise). Jackson writes **every field** of the object you
return. It has no idea which ones are secret. Keep that in mind; we will fix it in the second task. Leave
the app running.
:::

:::step{type=concept title="Reading the body: @RequestBody"}
To read the request body, you add a parameter marked **`@RequestBody`**:

```java
public record NewCustomer(String name, String email) { }

@PostMapping("/customers")
public Customer create(@RequestBody NewCustomer body) {
    return customers.add(body.name(), body.email());
}
```

When a request arrives with this body:

```json
{"name": "Asha", "email": "asha@shop.in"}
```

Spring hands the body to Jackson (the same message converter that writes your responses, now working in
reverse). Jackson creates a `NewCustomer`, matching each JSON field to the record component **with the same
name**: `"name"` to `name`, `"email"` to `email`. Your method receives a ready Java object; you never touch
the raw JSON text.

Three details worth knowing:

- **A missing field** becomes `null`, if its type is an object, like `String`. An `int` or a `boolean` cannot hold
  `null`, so there Jackson refuses the whole body, and the client gets **400**. (We tried both on our lab machine. A
  product without a name was stored with `"name":null`. A product without a price got a 400, and the log said: Cannot
  map `null` into type `int`. In projects on Spring Boot 3 or older, a missing `int` silently becomes `0`. Chapter 16
  adds validation, which refuses every missing or wrong value with a clear message.)
- **An extra field** the record does not have is **ignored**, without any error.
- The client must say the body is JSON, with the header `Content-Type: application/json`.
:::

:::step{type=example title="Worked example: one body, three outcomes"}
Let's see what happens with a good body, a forgotten header, and broken JSON, using the solved version of this
chapter's endpoint on our lab machine:

```text
POST /products   Content-Type: application/json   {"name": "Vada pav", "pricePaise": 2500}
-> 200   {"id":4,"name":"Vada pav","pricePaise":2500,"costPaise":0}

POST /products   (no Content-Type header)          {"name": "Vada pav", "pricePaise": 2500}
-> 415 Unsupported Media Type

POST /products   Content-Type: application/json   {"name": "Vada pav", pricePaise: 2500
-> 400 Bad Request
```

- **415** happens because curl, without `-H "Content-Type: application/json"`, labels the body as a web form
  (`application/x-www-form-urlencoded`, what an HTML form sends). Spring has no converter that turns a form into a
  `NewProduct`, so it refuses. The server log even says why: `Content-Type
  'application/x-www-form-urlencoded;charset=UTF-8' is not supported`.
- **400** happens because the JSON is broken (a name without quotes, a missing `}`). Jackson cannot read it, and the
  log says `JSON parse error: Unexpected character ('p' (code 112)): was expecting double-quote to start property
  name`. (112 is the computer's number for the letter `p`.)

In both error cases, your method never runs. When a POST "does nothing", check these two things first:
the Content-Type header, and the JSON itself.
:::

:::step{type=task task=create_product title="Your turn: POST /products"}
At the first TODO in `ProductController`, add **`POST /products`**:

- its parameter is a `NewProduct` read from the body;
- it stores it with `repository.add(name, pricePaise, NEW_PRODUCT_COST_PAISE)` (the cost is filled in later
  by the back office, so new products start at 0);
- it returns the stored `Product`.

New imports for this task, at the top of the file:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
```

Build and start again in Terminal 1 (Ctrl+C stops the old app first):

```bash run
cd /workspace/12-request-bodies && mvn -q -o package -DskipTests && java -jar target/request-bodies.jar
```

And add a product from the second terminal:

```bash run
curl -X POST localhost:8080/products -H "Content-Type: application/json" -d '{"name": "Vada pav", "pricePaise": 2500}'
```

You get it back with its new id, 4: `{"id":4,"name":"Vada pav","pricePaise":2500,"costPaise":0}`. Then `curl
localhost:8080/products` shows four products. Press **Check**.

Usual slips: a missing `@RequestBody` (then Spring does not read the body at all, finds no price, and answers `400`),
`@GetMapping` instead of `@PostMapping`, or a different cost than `NEW_PRODUCT_COST_PAISE`.
:::

:::step{type=concept title="Why one class is not enough: DTOs"}
Look at the two classes the body went through. The client sent a **`NewProduct`** (name and price), and
the shop stored a **`Product`** (id, name, price *and cost*). Why not just use `Product` for both?

Try to imagine `@RequestBody Product body`. The client could then send:

```json
{"id": 1, "name": "Mango kulfi", "pricePaise": 1, "costPaise": 999999}
```

and choose the id (overwrite someone else's product?) and the cost (corrupt the shop's accounts). Fields
that the *server* should control would be in the client's hands. This is a real class of security bug,
called **mass assignment**.

`NewProduct` simply has no `id` or `costPaise`. A client can send them, and Jackson ignores them, because
there is nowhere to put them. Try it:

```bash run
curl -X POST localhost:8080/products -H "Content-Type: application/json" -d '{"name": "Poha", "pricePaise": 2200, "costPaise": 5}'
```

```text
{"id":5,"name":"Poha","pricePaise":2200,"costPaise":0}
```

The cost stayed 0. That is the idea of a **DTO** (Data Transfer Object): a class shaped exactly for **one
direction of one conversation**. A typical API has:

- an **input DTO** per kind of request (`NewProduct`): only what the client may set;
- the **internal model** (`Product`): everything the shop stores;
- an **output DTO** per kind of response (`ProductView`): only what the client may see.

They look like duplication at first. They are protection: each one is a written contract about what
crosses the boundary.
:::

:::step{type=concept title="The output side: a ProductView" file="12-request-bodies/src/main/java/com/shop/product/ProductView.java" line="3-4"}
Now the leak in the other direction. `ProductView.java` is on the right:

```java
public record ProductView(long id, String name, String price) { }
```

No cost. And the price is a **formatted text**, `"Rs 20.00"`, ready to show in an app, instead of a raw
number of paise. Building it from a `Product` is your job in the second task.

Formatting money: `String.format` builds text from a pattern. `%d` puts an integer in; `%02d` puts an
integer in with at least two digits, padding with zeros. So for 2050 paise:

```java
String.format("Rs %d.%02d", 2050 / 100, 2050 % 100)   // "Rs 20.50"
String.format("Rs %d.%02d", 2000 / 100, 2000 % 100)   // "Rs 20.00"  (%02d turns 0 into "00")
String.format("Rs %d.%02d", 1805 / 100, 1805 % 100)   // "Rs 18.05"
```

`/ 100` is integer division (the rupees), `% 100` is the remainder (the paise). Because prices are kept in
paise as whole numbers, there are never rounding errors, which is exactly why shops do it this way.
:::

:::step{type=task task=product_view title="Your turn: GET /products/{id}/view, without the cost"}
The method at the second TODO already exists, but it returns the whole `Product`. Change it so it returns a
**`ProductView`**: the same id, the same name, and the price formatted as `Rs 20.00`. Unknown id stays 404.

Build and start again in Terminal 1:

```bash run
cd /workspace/12-request-bodies && mvn -q -o package -DskipTests && java -jar target/request-bodies.jar
```

And look at the kulfi through its view, in the second terminal:

```bash run
curl localhost:8080/products/1/view
```

```text
{"id":1,"name":"Mango kulfi","price":"Rs 20.00"}
```

No `costPaise` anywhere. (An unknown id, like `/products/99/view`, still answers 404.) Press **Check**.

This address is clean now. The old one, `GET /products`, still shows every cost to everybody, because it still returns
`Product`. You close it the same way: turn each product of the list into a view, with a stream and `.map(...)` (chapter 6),
and return a `List<ProductView>`. Do it if you like; Check accepts the list in both shapes. (The answer to `POST /products`
goes to the shop's own people, who may see the cost.)

Usual slips: `%2d` instead of `%02d` (that pads with a space, giving `Rs 20. 0`), or `/ 100.0` (that makes a
decimal number, and `%d` then fails with an error).
:::

:::step{type=try title="When the shape must change: a second version" file="12-request-bodies/src/main/java/com/shop/product/ProductController.java" line="32-35"}
`ProductView` is a promise now. Say the shop's phone app relies on it: it reads `price` as a text and shows it. Then the
people who build the web shop ask for something else. They want to add up the prices in a basket, and nobody can add up
`"Rs 20.00"`. They need the number, with the currency next to it:

```json
{"id": 1, "name": "Mango kulfi", "price": 2000, "currency": "INR"}
```

If you just change `ProductView`, the web shop is happy. But from that minute on, every phone app that is already installed
shows `2000` where `Rs 20.00` should be, and nobody can make all customers update at once. (An **extra** field would have
been harmless, because a well-made client ignores what it does not know. A field that goes away, or that changes its name or
its type, breaks it.)

So the old shape stays, and the new one comes next to it, as **version 2**. In chapter 10 the version was a part of the path,
`/api/v1/...`. Since Spring Boot 4 there is a second way: the path stays the same, the client says in a **header** which
version it wants, and Spring chooses the method.

The class for version 2 is ready, in `ProductViewV2.java`:

```java
public record ProductViewV2(long id, String name, int price, String currency) {
}
```

**1.** In `ProductController`, on the right, add a second method below `view`:

```java
    @GetMapping(path = "/products/{id}/view", version = "2")
    public ProductViewV2 viewV2(@PathVariable long id) {
        Product p = repository.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return new ProductViewV2(p.id(), p.name(), p.pricePaise(), "INR");
    }
```

The method `view` needs no change. A method without a version serves every version that has no method of its own.

**2.** In `src/main/resources/application.properties`, add two lines:

```properties
spring.mvc.apiversion.use.header=X-API-Version
spring.mvc.apiversion.default=1
```

The first line names the header in which a client writes its version. The second line decides for the clients that send no
such header. The old phone apps have never heard of versions, and for them everything must stay as it was.

Build and start again in Terminal 1:

```bash run
cd /workspace/12-request-bodies && mvn -q -o package -DskipTests && java -jar target/request-bodies.jar
```

In the second terminal, ask three times: without a version, for version 2, and for a version 3 that does not exist.

```bash run
curl localhost:8080/products/1/view; echo; curl -H "X-API-Version: 2" localhost:8080/products/1/view; echo; curl -H "X-API-Version: 3" localhost:8080/products/1/view
```

```text
{"id":1,"name":"Mango kulfi","price":"Rs 20.00"}
{"id":1,"name":"Mango kulfi","price":2000,"currency":"INR"}
{"timestamp":"2026-12-24T02:41:11.999Z","status":400,"error":"Bad Request","path":"/products/1/view"}
```

One address, two shapes, and the phone apps notice nothing. A version that nobody offers is refused with `400`.

Behind both answers stands the same `Product`. Only the last step differs, the DTO. That is the reward for keeping the two
apart: the shop can change what it sends without touching what it stores.

Two slips, and what they look like:

- **The default is missing.** Then every request that names no version answers `400`, also `GET /products`, which has no
  second version at all.
- **The header setting is missing.** Then the app does not start, and the last reason in the log is `API version config
  customized, but no ApiVersionResolver provided`. With both lines missing it is `API version specified, but no
  ApiVersionStrategy configured`.

Which way should you choose at work? The version in the path is more common: everyone sees it in the address, and can try it
in a browser. The header keeps one address for one thing. More important than the choice is the promise behind it: the old
version goes on working until its last client has moved.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A client POSTs `{"name": "Kulfi", "pricePaise": 2000, "discount": 50}`, and `NewProduct` has no `discount`. What happens?
:::
- [ ] The answer is 400, because the field is unknown
- [x] The product is created, without the discount
- [ ] The product is created, and the discount is stored too
:::explain
Jackson, as Spring Boot sets it up, ignores fields it has nowhere to put. That is part of why input DTOs protect you: a
client cannot set fields the DTO does not have.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`curl -X POST localhost:8080/products -d '{"name": "Kulfi", "pricePaise": 2000}'` (no -H) answers 415. Why?
:::
- [ ] The JSON has a mistake, so Spring cannot read it
- [ ] This address does not accept the method POST
- [x] Without the header, the body is not labelled as JSON
:::explain
415 Unsupported Media Type is about the label on the body, not the content. Add
`-H "Content-Type: application/json"`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why does the shop return a `ProductView` instead of a `Product`?
:::
- [x] The client gets the agreed fields, and no others
- [ ] A record with fewer fields is turned into JSON faster
- [ ] Jackson cannot turn the class `Product` into JSON
:::explain
Jackson writes every field of whatever you return. An output DTO decides deliberately what leaves the
server. It also lets the internal model change without breaking clients.
:::
:::

:::step{type=deep-dive title="Go deeper: @JsonIgnore, JSON names, and dates"}
**@JsonIgnore.** You could put `@JsonIgnore` on `costPaise` so Jackson never writes it. It works, but it ties
the internal class to one API's needs, and it is easy to forget on the next secret field. Separate DTOs keep
the decision visible.

**Different names in JSON.** `@JsonProperty("price_paise")` on a component renames it in JSON, when a client
expects snake_case names. The annotation comes from `com.fasterxml.jackson.annotation`. Spring Boot 4 uses Jackson 3,
whose own classes moved to `tools.jackson`; only the annotations kept their old package, so both names are right.

**The order of the fields.** A record's fields are written in the order of its components. For an ordinary class with
getters, Jackson 3 writes the fields that its constructor takes first, and then the others in alphabetical order. The
order has no meaning in JSON; clients read fields by name.

**Dates and times.** Jackson writes `LocalDate` as `"2026-11-21"` and `Instant` as an ISO timestamp, such as
`"2026-11-21T10:15:30.123456Z"`. Jackson 3 can do this by itself; projects with Jackson 2 needed an extra module.

**Mapping helpers.** Converting between models and DTOs by hand is clear and simple, as you did here. Big
projects sometimes use a library like MapStruct to generate that code.
:::

:::step{type=recap title="What you can do now"}
You can now accept data safely and control exactly what you send:

- **`@RequestBody`** turns the JSON body into a Java object; fields match by name; a missing `String` is `null`, a
  missing `int` is refused with 400; unknown fields are ignored.
- The client must send `Content-Type: application/json`, or gets **415**; broken JSON gets **400**; in both
  cases your method never runs.
- **DTOs**: an input DTO holds only what a client may set (no **mass assignment**); an output DTO holds only
  what a client may see (no leaks); the internal model holds everything.
- **A second version**: when a field must go, or change its name or its type, `version = "2"` on a new method serves the new
  shape. Clients name the version in a header, and those that name none keep the old one
  (`spring.mvc.apiversion.default=1`).
- Money in paise, formatted with `String.format("Rs %d.%02d", paise / 100, paise % 100)`.

:::photo{src="/lesson-images/spring/spring-12-notes.webp" alt="Sketchnote: Request bodies and DTOs. The client sends JSON in the body, and @RequestBody turns it into a Java object. Flow: JSON body, Jackson, input DTO, stored model, output DTO. Remember: no Content-Type header gives 415; broken JSON gives 400; an input DTO holds only what clients may set; an output DTO holds only what clients may see." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 13: answering with the right status code, every time, with `ResponseEntity`.
:::
