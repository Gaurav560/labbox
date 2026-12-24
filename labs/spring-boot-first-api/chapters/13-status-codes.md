:::step{type=story title="Saying exactly what happened"}
Every response starts with a status code, and clients rely on it. A phone app checks for `201` to show
"Product added", for `404` to show "This product no longer exists", for `5xx` to show "Something went
wrong, try again". If your API answers `200` to everything, every client has to dig through the body to
guess what happened, and many will guess wrong.

So far your methods only chose the **body**; Spring always answered `200` (or threw for errors). In this
chapter you take control of the **whole response**: the status code, the headers and the body, with one
class, `ResponseEntity`. And you fix two places where the Shop API is currently not telling the truth.

:::mission
Make `POST /products` answer `201 Created` with a `Location`, and `DELETE /products/{id}` answer `204` or `404`.
:::
:::

:::step{type=concept title="Two endpoints that say 200 for everything" file="13-status-codes/src/main/java/com/shop/product/ProductController.java" line="33-43"}
Look at the two methods with TODOs on the right. (Above them, `GET /products/{id}` is ready, as you wrote it in chapter
11. And `Product` has no cost field in this chapter, so nothing internal can leak while we look at status codes.)

`create` returns a `Product`, so Spring answers **200** with it. But something new was just created. HTTP
has a precise code for that, **201 Created**, plus a convention: a **`Location`** header saying where the
new thing now lives, so the client can fetch it later.

`delete` returns `void` (nothing). Spring answers **200** with an empty body. Worse, it answers 200 even when
there was **nothing to delete**: `repository.delete(id)` returns `false` in that case, and the method ignores
it. The client is told "done" for an id that never existed.

See both for yourself:

```bash run
cd /workspace/13-status-codes && mvn -q -o package -DskipTests && java -jar target/status-codes.jar
```

In a second terminal:

```bash run
curl -i -X POST localhost:8080/products -H "Content-Type: application/json" -d '{"name": "Poha", "pricePaise": 2200}'; echo; curl -i -X DELETE localhost:8080/products/99
```

On our lab machine: `200` and `200` (the delete even with `Content-Length: 0`, an empty body). Both technically
"work", and both mislead. Leave the app running.
:::

:::step{type=concept title="ResponseEntity: the whole response in one object"}
**`ResponseEntity<T>`** is a Spring class that represents a complete HTTP response: a status, headers, and
a body of type `T`. When your method returns one, Spring sends exactly what it describes.

You build one with short, readable factory methods:

```java
ResponseEntity.ok(product)                        // 200 with the product as body
ResponseEntity.status(HttpStatus.ACCEPTED).body(x) // any status, with a body
ResponseEntity.notFound().build()                 // 404, no body
ResponseEntity.noContent().build()                // 204, no body
ResponseEntity.created(uri).body(product)         // 201, Location: uri, with a body
```

Two shapes to notice:

- Methods like `ok(...)` take the body directly.
- Methods like `notFound()` and `noContent()` return a **builder** (an object you add parts to, step by step): you
  can add headers to it, and you finish with **`.build()`** (no body) or **`.body(x)`** (with one). Forgetting
  `.build()` is a common compile error. We tried it on our lab machine; the build stopped with:

  ```text
  incompatible types: org.springframework.http.ResponseEntity.HeadersBuilder<capture#1 of ?> cannot be converted to org.springframework.http.ResponseEntity<java.lang.Void>
  ```

  The key words are "HeadersBuilder ... cannot be converted to ... ResponseEntity": a builder is not yet a
  response. (You can skip `capture#1 of ?`. It is only the compiler's name for a type that it does not know exactly.)

The `<T>` is the type of the body: `ResponseEntity<Product>` for a product, and **`ResponseEntity<Void>`**
when there is never a body (note the capital V: `Void` is the "no type" type for generics).
:::

:::step{type=example title="Worked example: 201 with a Location"}
Here is a "create" done properly, for customers:

```java
@PostMapping("/customers")
public ResponseEntity<Customer> create(@RequestBody NewCustomer body) {
    Customer saved = customers.add(body.name(), body.email());
    URI location = URI.create("/customers/" + saved.id());    // where the new customer lives
    return ResponseEntity.created(location).body(saved);      // 201 + Location + body
}
```

- Save first, because the **id is only known after saving**.
- Build the address of the new thing from its id. **`URI`** (from `java.net`) is Java's type for an
  address; `URI.create("...")` makes one from text.
- `ResponseEntity.created(location)` sets status **201** *and* the `Location` header in one go.
  `.body(saved)` adds the new customer as the body.

We ran it on our lab machine, with 12 as the next free id. The answer (without the `Date` and `Transfer-Encoding` lines):

```text
HTTP/1.1 201 
Location: /customers/12
Content-Type: application/json

{"id":12,"name":"Asha","email":"asha@shop.in"}
```

You saw exactly this shape from the menu API in chapter 1. Now you know how it is made.
:::

:::step{type=task task=created_201 title="Your turn: 201 Created for new products"}
Change `create` so it returns a `ResponseEntity<Product>`: status `201`, a `Location` header of
`/products/{the new id}`, and the product as the body.

New imports for this task, at the top of the file:

```java
import java.net.URI;
import org.springframework.http.ResponseEntity;
```

Build and start again in Terminal 1:

```bash run
cd /workspace/13-status-codes && mvn -q -o package -DskipTests && java -jar target/status-codes.jar
```

In the second terminal, POST again with `-i` to see the headers:

```bash run
curl -i -X POST localhost:8080/products -H "Content-Type: application/json" -d '{"name": "Poha", "pricePaise": 2200}'
```

```text
HTTP/1.1 201 
Location: /products/4
Content-Type: application/json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:25:29 GMT

{"id":4,"name":"Poha","pricePaise":2200}
```

That is the real answer from our lab machine. Now do what a client does next: follow the address in `Location`.

```bash run
curl localhost:8080/products/4
```

```text
{"id":4,"name":"Poha","pricePaise":2200}
```

Press **Check**.

Usual slips: leaving the return type as `Product` (then `ResponseEntity` does not fit it and the build fails), or
`Location` built before saving (the id is only known after `repository.add`).
:::

:::step{type=concept title="Choosing the status at run time"}
`ResponseEntity` really shines when the status **depends on what happened**. Take the shop's coupon codes: each one can be
used once. `coupons.use(code)` answers `true` the first time, and `false` when the code has been used before:

```java
@PostMapping("/coupons/{code}/use")
public ResponseEntity<Void> use(@PathVariable String code) {
    if (coupons.use(code)) {
        return ResponseEntity.noContent().build();               // used just now: 204, nothing to send back
    }
    return ResponseEntity.status(HttpStatus.CONFLICT).build();   // used before: 409
}
```

We sent the same request twice on our lab machine. The first answer was `204`, the second `409` (Conflict, chapter 1: the
request clashes with how things are now).

Why **204** and not 200? A used coupon has nothing to show, and neither has a deleted product. `204 No Content` says
precisely "success, and intentionally no body". Clients then do not try to read one.

The `if` can also be written on one line with Java's **conditional operator**, `condition ? valueIfTrue : valueIfFalse`:

```java
return coupons.use(code) ? ResponseEntity.noContent().build() : ResponseEntity.status(HttpStatus.CONFLICT).build();
```

Both are fine; choose whichever reads more clearly to you.

Your delete endpoint is the same kind of case: one request, and two things that can happen.
:::

:::step{type=task task=delete_204 title="Your turn: DELETE answers 204 or 404"}
Change `delete` to return a `ResponseEntity<Void>`: **`204`** when `repository.delete(id)` deleted
something (it returns `true`), and **`404`** when it did not.

Build and start again in Terminal 1:

```bash run
cd /workspace/13-status-codes && mvn -q -o package -DskipTests && java -jar target/status-codes.jar
```

And delete the samosa twice, in the second terminal:

```bash run
curl -i -X DELETE localhost:8080/products/3; echo; curl -i -X DELETE localhost:8080/products/3
```

The first answers `204` with no body; the second `404` (with `Content-Length: 0`), because it is already gone.
That is what our lab machine answered. Press **Check**.

Usual slips: the return type `ResponseEntity<Product>` instead of `ResponseEntity<Void>` (nothing is ever sent
back), or calling `repository.delete(id)` twice, once to test and once to delete (the second call finds nothing).
:::

:::step{type=concept title="Which status for what: a short guide"}
Here is the guide most good APIs follow. You do not have to memorise it; come back to it whenever you write
an endpoint:

- **GET** a thing: `200` with it, or `404` if it does not exist.
- **GET** a list: `200` with the list, even when the list is **empty** (an empty search result is not an
  error, so not 404).
- **POST** to create: `201` with `Location` and the new thing. Invalid input: `400` (chapter 16). Duplicate:
  `409 Conflict` (chapter 20).
- **PUT / PATCH**: `200` with the updated thing, or `404` (chapter 15).
- **DELETE**: `204`, or `404`.
- **Not logged in**: `401`. Logged in but not allowed: `403` (chapter 28).
- **Your code crashed**: `500`, which you never return on purpose; Spring produces it for unexpected
  exceptions, and chapter 17 makes sure it never leaks internal details.

`ResponseEntity` lets you return any of these. `ResponseStatusException` (chapter 11) is the other tool:
throwing it from deep inside your code turns into that status. Use `ResponseEntity` when the method itself
decides the outcome, and the exception when "this cannot continue" is discovered somewhere deeper.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A search for products under Rs 5 finds nothing. Which answer is right?
:::
- [x] 200 with an empty list, `[]`
- [ ] 404, because there is nothing to show
- [ ] 204, because the list is empty
:::explain
The search worked, and its result is "none". 404 would mean the address `/products/search` itself does not
exist. Clients can show "no results" from an empty list.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Which code compiles and answers 404 with no body?
:::
- [ ] `return ResponseEntity.notFound();`
- [ ] `return ResponseEntity.ok(404);`
- [x] `return ResponseEntity.notFound().build();`
:::explain
`notFound()` gives a builder; `.build()` finishes it into a `ResponseEntity`. `ok(404)` would answer 200 with
the number 404 as the body.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why does a create answer include a Location header?
:::
- [ ] A browser needs it before it can show the page
- [x] It tells the client where the new thing is
- [ ] Every answer with the status 200 must have one
:::explain
Only the server knows the new id. `Location` hands the client the exact URL to fetch, update or delete the
new resource.
:::
:::

:::step{type=deep-dive title="Go deeper: @ResponseStatus, and building URIs properly"}
**@ResponseStatus.** For a method that always answers the same non-200 code, you can annotate it instead:
`@ResponseStatus(HttpStatus.CREATED)` on the method makes every successful call answer 201. It cannot add a
`Location` header, though, which is why `ResponseEntity.created(...)` is usually better for creates.

**Full URIs.** We wrote `Location: /products/4`, a relative address, which HTTP allows. To build an absolute
one (`http://api.myshop.in/products/4`) from the current request, Spring has
`ServletUriComponentsBuilder.fromCurrentRequest().path("/{id}").buildAndExpand(id).toUri()`.

**A second DELETE: 404 or 204?** We answer 404 when the product is already gone, so a client that mistypes an id
notices it. Other good APIs answer 204 again, because the wish "this product should be gone" is fulfilled either way.
HTTP allows both. What it asks of DELETE is that sending it twice changes no more than sending it once (this property is
called **idempotent**), and that is true for both answers. Choose one and use it everywhere in your API.

**Headers.** Any builder accepts more headers: `ResponseEntity.ok().header("Cache-Control", "max-age=60").body(x)`.
:::

:::step{type=recap title="What you can do now"}
Your endpoints now tell the truth:

- **`ResponseEntity<T>`** describes the whole response: status, headers, body. `ok(body)`, `created(uri).body(x)`,
  `noContent().build()`, `notFound().build()`, `status(...).body(x)`.
- Builders end with `.build()` (no body) or `.body(x)`; `ResponseEntity<Void>` when there is never a body.
- **Create**: `201` + `Location` (built with `URI.create`) + the new thing.
- **Delete**: `204`, or `404` when there was nothing; the status can be chosen at run time.
- An empty list is `200 []`, not 404.

:::photo{src="/lesson-images/spring/spring-13-notes.webp" alt="Sketchnote: Status codes with ResponseEntity. A ResponseEntity is the whole response: status, headers and body. Flow: your method decides, a builder, .build() or .body(x), the status the client sees. Remember: create gives 201 with Location; delete gives 204, or 404 if nothing was there; an empty list is 200 with []; a builder needs .build() or .body(x)." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 14: the controller is getting busy. Time to split the work into layers.
:::
