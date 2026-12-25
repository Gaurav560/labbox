:::step{type=story title="Things change"}
So far the Shop API can list products, show one, create new ones and delete them. But shops change their
products all the time: the custard gets a bigger bowl and a new price, the samosa price goes up by two
rupees, a delivery arrives and the stock goes up.

HTTP has two methods for changing something that already exists, **PUT** and **PATCH**, and the
difference between them matters more than it looks. Using the wrong one, or implementing it wrongly, is how
APIs quietly wipe out data. This chapter builds both, carefully.

:::mission
Add `PUT /products/{id}` to replace a product, and `PATCH /products/{id}` to change only some of its fields.
:::
:::

:::step{type=concept title="The project: products, with a repository" file="15-updating-and-deleting/src/main/java/com/shop/product/ProductController.java" line="15-38"}
`ProductController` has opened on the right. It already has what you built in earlier chapters:

- `@RequestMapping("/products")` on the class (chapter 10), so every path below starts with `/products`.
- `GET /products` and `GET /products/{id}`.
- `DELETE /products/{id}`: `204 No Content` when it deleted something, `404` when there was nothing to
  delete (chapter 13).

One small new thing in `one()`: **`ResponseEntity.of(optional)`**. `findById` returns an `Optional`, a box
that either holds a product or is empty (chapter 11). `ResponseEntity.of` turns a full box into `200` with the product,
and an empty box into `404`. So the method needs no `if` and no exception.

The products live in `ProductRepository`, in memory, keyed by id. (To keep this chapter about HTTP, the
controller talks to the repository directly; in chapter 14 you saw where a service would sit in between.)
:::

:::step{type=concept title="PUT: replace the whole thing"}
**PUT** means: "here is the **complete** new version of this thing; replace whatever is there with it".

```text
PUT /products/2
Content-Type: application/json

{"name": "Fruit custard (large)", "pricePaise": 3500, "stock": 20}
```

The client sends **every field**. The server throws away the old version and stores this one, under the
id from the path. Afterwards, `GET /products/2` returns exactly what was PUT.

Three rules for a correct PUT:

1. **The id comes from the path**, never from the body. That is why `ProductInput` (the body's type) has no
   `id` field at all: a client cannot accidentally (or deliberately) change a product's id.
2. **A missing field is not "unchanged".** PUT means "this is the whole product", so the old values are never mixed in.
   If the client leaves out `name`, the new product has no name. If it leaves out `stock`, an `int`, the body is refused
   with 400 (chapter 12). To change one field and keep the others, there is PATCH.
3. **Unknown id: 404.** Some APIs let PUT create a new thing at that id, but for products with
   server-chosen ids, PUT on an id that does not exist should answer 404. Creating is POST's job.

PUT is also **idempotent** (chapter 1): sending the same PUT twice leaves the product in the same state as
sending it once. That makes it safe for a client to retry after a network error.
:::

:::step{type=example title="Worked example: PUT for a customer's address"}
Here is a PUT on a different resource, step by step:

```java
public record AddressInput(String line1, String city, String pin) { }

@PutMapping("/customers/{id}/address")
public ResponseEntity<Address> replaceAddress(@PathVariable long id, @RequestBody AddressInput in) {
    if (customers.findById(id).isEmpty()) {
        return ResponseEntity.notFound().build();                  // 1. unknown customer: 404
    }
    Address saved = addresses.save(new Address(id, in.line1(), in.city(), in.pin()));   // 2. replace it all
    return ResponseEntity.ok(saved);                               // 3. 200 with the new version
}
```

1. **`@PutMapping`** with a path variable for the id, and **`@RequestBody`** for the new version (both
   from chapters 11 and 12).
2. If the customer does not exist, stop with 404.
3. Build the new object **from the path's id and the body's fields**, save it (replacing the old one),
   and answer 200 with what was saved.

Answering with the saved object is a courtesy to the client: it sees the final state without a second GET.
:::

:::step{type=task task=put_product title="Your turn: PUT /products/{id}"}
At the first TODO in `ProductController`, add **`PUT /products/{id}`**:

- the body is a `ProductInput`;
- if there is no product with that id, answer `404`;
- otherwise save `new Product(id, ...)` with the id from the path and every field from the body, and
  answer `200` with it.

Build it and start it in Terminal 1:

```bash run
cd /workspace/15-updating-and-deleting && mvn -q -o package -DskipTests && java -jar target/updating.jar
```

And replace the fruit custard, from the second terminal:

```bash run
curl -i -X PUT localhost:8080/products/2 -H "Content-Type: application/json" -d '{"name": "Fruit custard (large)", "pricePaise": 3500, "stock": 20}'
```

It answers `200` with the new product. Now see rule 2 for yourself. PUT again, **without** the name:

```bash run
curl -X PUT localhost:8080/products/2 -H "Content-Type: application/json" -d '{"pricePaise": 3500, "stock": 20}'
```

```text
{"id":2,"name":null,"pricePaise":3500,"stock":20}
```

The product has lost its name. This is not a bug in your code: that is what "replace the whole thing" means. (In chapter
16 you will learn to refuse such a body.) And once more, **without** the stock:

```bash run
curl -X PUT localhost:8080/products/2 -H "Content-Type: application/json" -d '{"name": "Fruit custard (large)", "pricePaise": 3500}'
```

```text
{"timestamp":"2026-12-23T21:30:01.856Z","status":400,"error":"Bad Request","path":"/products/2"}
```

`stock` is an `int`, which cannot be `null`, so Jackson refused the whole body, and nothing was stored. In both cases the
old value was not kept. (All three answers come from our lab machine.) Press **Check**.

Usual slips: taking the id from the body (`ProductInput` has none on purpose; use the path's `id`), answering 200
for an unknown id instead of 404 (on our lab machine, the finished version answered `404` for `PUT
/products/99`), `@PutMapping("/products/{id}")` (the class already adds `/products`), or `@PostMapping` instead of
`@PutMapping`.
:::

:::step{type=concept title="PATCH: change only what is sent"}
Usually a client wants to change **one thing**: just the price. With PUT it would have to fetch the
product first, change the price, and send everything back. And if two staff members do that at the same
time, one silently undoes the other's change.

**PATCH** means: "change **only these fields**; leave everything else alone".

```text
PATCH /products/1
Content-Type: application/json

{"pricePaise": 2200}
```

After this, product 1 has the new price, and its name and stock are untouched.

The challenge is on the server: how does Java know which fields were **sent** and which were **not**? Look
at `ProductPatch.java` in the project:

```java
public record ProductPatch(String name, Integer pricePaise, Integer stock) { }
```

The numbers are **`Integer`**, not `int`. An `int` can never be empty: with `int stock`, a body that sends only the
price would be refused with 400, as you just saw. (Up to Spring Boot 3, a missing `int` became `0`. Then you could not
tell "the client wants stock 0" from "the client did not mention stock", which is worse.) An `Integer` is an object, and
a missing field leaves it **`null`**. So the rule in your code becomes simple: **null means "keep the old value"**.

(`String` is already an object, so a missing `name` is `null` too.)
:::

:::step{type=example title="Worked example: PATCH for a customer"}
Here is PATCH on a customer, who has a name and a phone number:

```java
public record CustomerPatch(String name, String phone) { }

@PatchMapping("/customers/{id}")
public ResponseEntity<Customer> patch(@PathVariable long id, @RequestBody CustomerPatch patch) {
    return customers.findById(id).map(old -> {
        Customer updated = new Customer(id,
                patch.name() != null ? patch.name() : old.name(),      // sent? use it. Not sent? keep it.
                patch.phone() != null ? patch.phone() : old.phone());
        return ResponseEntity.ok(customers.save(updated));
    }).orElse(ResponseEntity.notFound().build());
}
```

Read the pattern `patch.name() != null ? patch.name() : old.name()`. It is Java's **conditional
operator**: `condition ? valueIfTrue : valueIfFalse`. For each field: if the patch has a value, take it;
otherwise keep the old one.

The shape around it, `findById(id).map(old -> ...).orElse(...)`, is new. `findById` gives an `Optional`, the box that is
full or empty. **`map`** means: if the box is full, run this code on what is inside, and put the result into a new box;
if it is empty, leave it empty. **`orElse`** then opens the box: it gives what is inside, or, if the box is empty, the
answer in its brackets. So: the customer exists, build and save the updated one, answer 200; no customer, answer 404. (A
lambda with several lines stands in `{ }` and needs a `return`. An `if` like the one in the PUT example works just as
well; use what you can read more easily.)

:::trace{title='PATCH /customers/7 with {"phone": "9876500000"}'}
| field | old value | in the patch | new value |
|---|---|---|---|
| id | 7 | (from the path) | 7 |
| name | Asha | null: not sent | Asha |
| phone | 9123400000 | 9876500000 | 9876500000 |
:::
:::

:::step{type=task task=patch_price title="Your turn: PATCH /products/{id}"}
At the second TODO, add **`PATCH /products/{id}`** with a `ProductPatch` body: each field that is not
`null` replaces the old value, each `null` keeps it. Answer `200` with the updated product, or `404` if
there is no such product.

Build and start again in Terminal 1:

```bash run
cd /workspace/15-updating-and-deleting && mvn -q -o package -DskipTests && java -jar target/updating.jar
```

And change just the price of the mango kulfi, in the second terminal:

```bash run
curl -X PATCH localhost:8080/products/1 -H "Content-Type: application/json" -d '{"pricePaise": 2200}'
```

```text
{"id":1,"name":"Mango kulfi","pricePaise":2200,"stock":40}
```

The price changed; the name and the stock (40) did not. That is the real answer from our lab machine, and `PATCH
/products/99` answered `404`. Press **Check**.

Usual slips: `patch.stock() != 0` instead of `!= null` (a missing `Integer` is `null`, not 0, and comparing `null` with a
number crashes), keeping the old value when the patch *has* one (the `? :` the wrong way round), or building the new
product without saving it (then the answer looks right, but the next `GET` shows the old price again).
:::

:::step{type=concept title="DELETE, once more, and what to answer"}
You already have `DELETE /products/{id}`. A few points to round off the picture of changing data:

- **204 No Content** is the usual answer to a successful DELETE: there is nothing left to show.
- **DELETE is idempotent**: deleting product 3 twice leaves it deleted. The *second* DELETE answers 404
  (it is not there), and that is fine; the state of the server is the same either way.
- In real shops, products are often not truly deleted but **marked** inactive, because old orders still refer to
  them. That is called a **soft delete**. The API still says `DELETE`; the database keeps a record. Once orders
  point at products (chapter 21 links records like that), truly deleting a product that old orders used would
  leave those orders pointing at nothing.

Here is the full picture of a REST resource, which the Shop API's products now have:

```text
GET    /products        list them
GET    /products/{id}   read one                      200 or 404
POST   /products        create one                    201 + Location
PUT    /products/{id}   replace one (every field)     200 or 404
PATCH  /products/{id}   change some fields            200 or 404
DELETE /products/{id}   remove one                    204 or 404
```
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A product has the name "Samosa", the price 1800 and the stock 60. A client sends `PUT /products/3` with `{"pricePaise": 2000, "stock": 60}`. What is the name afterwards?
:::
- [ ] "Samosa": PUT keeps what the client does not send
- [ ] "Samosa": Spring refuses the body with a 400
- [x] `null`: PUT replaces the whole product, and this body has no name
:::explain
PUT means "this is the complete new version", and this version has no name. Only a missing `int` is refused, because an
`int` cannot be null. To change the price and keep the rest, use PATCH. (Chapter 16's validation refuses PUT bodies
without a name.)
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Why does `ProductPatch` use `Integer pricePaise` instead of `int pricePaise`?
:::
- [x] It can be `null` when the field was not sent
- [ ] Jackson can only fill objects, never an `int`
- [ ] An `Integer` holds bigger numbers than an `int`
:::explain
Objects can be null; primitives like `int` cannot. For a PATCH, null is exactly the signal you need: "the
client did not send this field". With `int`, Spring Boot 4 refuses the body, and older versions silently put 0 there.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Which of these requests are idempotent (sending it twice has the same effect as once)?
:::
- [ ] Only the ones that read, such as GET /products/2
- [x] PUT /products/2 and DELETE /products/2
- [ ] POST /products and PUT /products/2
:::explain
PUT stores the same complete version again; DELETE leaves the product deleted. POST creates a second
product. GET is idempotent too, because it only reads, but it is not the only one. (PATCH can go either way: "set price to
2200" is idempotent, "add 5 to stock" is not.)
:::
:::

:::step{type=deep-dive title="Go deeper: concurrent changes, and JSON Merge Patch"}
**Two people, one product.** Two staff members load product 1, both change it, both PUT. The second PUT
silently overwrites the first change: a **lost update**. The standard fix is **optimistic locking**: the
product carries a version number, the client sends it back, and the server refuses (409 Conflict) if the
version has changed meanwhile. HTTP has headers for exactly this (`ETag` and `If-Match`), and JPA has
`@Version` (chapter 23's deep dive mentions it again).

**Standards for PATCH bodies.** What we built is close to **JSON Merge Patch** (RFC 7396): send the fields to
change. There is also **JSON Patch** (RFC 6902), a list of operations like
`[{"op": "replace", "path": "/pricePaise", "value": 2200}]`, which can also express things like "remove
this field" or "add to this list". Most APIs use the simpler merge style.
:::

:::step{type=recap title="What you can do now"}
Products in the Shop API now have the full set of operations:

- **PUT** replaces the **whole** resource: id from the path, every field from the body, a missing field is never
  "unchanged", unknown id is 404. It is idempotent.
- **PATCH** changes **only the fields sent**: use object types (`Integer`, `String`) so a missing field is
  `null`, and keep the old value for each `null`.
- `condition ? a : b` picks a value; `ResponseEntity.of(optional)` answers 200 or 404 from an Optional; `map(...)` works
  on what is in the box, `orElse(...)` answers when it is empty.
- **DELETE** answers 204, is idempotent, and real systems often soft-delete instead.

:::photo{src="/lesson-images/spring/spring-15-notes.webp" alt="Sketchnote: Updating and deleting. PUT replaces the whole thing; PATCH changes only the fields sent. Flow: find by id, 404 if missing, merge or replace, save, 200 with the result. Remember: the id comes from the path; a field missing from a PUT becomes its default; in a PATCH use Integer, not int, so null means not sent; DELETE gives 204, or 404 if nothing was there." ai="true"}
One page of notes for this chapter. (One line on it is older than Spring Boot 4: "a field missing from a PUT becomes its
default". That is still so for a name, which becomes `null`. A missing `int`, like the stock, is refused with 400, as you
saw.)
:::

Next, chapter 16: never trust a request body. Validation, done properly.
:::
