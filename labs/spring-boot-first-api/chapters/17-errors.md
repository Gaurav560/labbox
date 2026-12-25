:::step{type=story title="Errors are part of the API"}
When things go wrong, the client still needs an answer it can use. A phone app must be able to tell
"this product no longer exists" (show a friendly message) from "your form has two mistakes" (highlight the
fields) from "the server is broken" (try again later). That only works if errors come back **in one
predictable shape**, with enough detail, and without leaking the server's insides.

Right now the Shop API is not there yet. A missing product causes a **500** (as if the server broke), and a
validation failure says "Bad Request" without saying what was bad. This chapter fixes both, in one place,
for every controller at once, using the standard error format for HTTP APIs.

:::mission
Answer every missing product with a clear 404, and every invalid request with a 400 that lists each
field's problem, from one error-handling class.
:::
:::

:::step{type=concept title="See what the client gets today" file="17-errors/src/main/java/com/shop/product/ProductController.java" line="28-31"}
This chapter's project is layered (chapter 14): `ProductController` calls `ProductService`, and when a
product does not exist, the service **throws** a `ProductNotFoundException`. That is good design: the service
says "this product does not exist" in business terms, with no idea about HTTP.

But nobody translates that exception into HTTP. Start the app and ask for a missing product:

```bash run
cd /workspace/17-errors && mvn -q -o package -DskipTests && java -jar target/errors.jar
```

In a second terminal:

```bash run
curl -i localhost:8080/products/99
```

```text
HTTP/1.1 500 
Content-Type: application/json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:38:07 GMT
Connection: close

{"timestamp":"2026-12-23T21:38:07.492Z","status":500,"error":"Internal Server Error","path":"/products/99"}
```

**500 Internal Server Error**: "the server is broken". It is not; the client asked for something that does not exist,
which is a 404. And look at Terminal 1: an `ERROR` line followed by a long **stack trace** (the list of method calls
that were running when the exception was thrown, one `at ...` line each; on our lab machine, 47 of them). That is
the kind of alarm that wakes up the on-call engineer at night, for a perfectly normal situation.

An exception of your own that nothing handles becomes a 500. (Some of Spring's own exceptions carry a status, like
the `ResponseStatusException` from chapter 11 or chapter 16's validation failure; those become their status. Yours
do not.) So: we need to handle ours.
:::

:::step{type=concept title="One place for every error: @RestControllerAdvice" file="17-errors/src/main/java/com/shop/ApiErrors.java" line="5-14"}
You could catch the exception in every controller method with `try`/`catch`. Thirty endpoints, thirty
copies, thirty chances to answer differently.

Spring offers a single place instead: a class marked **`@RestControllerAdvice`**. It "advises" all the
controllers: when any controller method throws, Spring looks in the advice class for a method that handles
that exception type, and uses it to build the response.

```java
@RestControllerAdvice
public class ApiErrors {

    @ExceptionHandler(CustomerNotFoundException.class)
    public ProblemDetail customerNotFound(CustomerNotFoundException e) {
        ...   // build the error answer
    }
}
```

- **`@ExceptionHandler(X.class)`** on a method means: "call me when a controller throws an `X`".
- The method receives the exception as its parameter, so it can use its message and data.
- Whatever it returns becomes the response, exactly like a controller method.

`ApiErrors.java`, on the right, is already a `@RestControllerAdvice`, with a TODO for each handler.
:::

:::step{type=concept title="The standard error shape: ProblemDetail"}
What should an error look like? There is an official standard for HTTP APIs, **RFC 9457, "Problem Details"**,
and Spring supports it directly with the class **`ProblemDetail`**. The standard names five fields. Here is a problem that
uses all of them, for an order that asks for too much:

```json
{
  "type": "https://api.myshop.in/problems/out-of-stock",
  "title": "Out of stock",
  "status": 409,
  "detail": "Only 2 kulfis are left, you asked for 5",
  "instance": "/orders/7"
}
```

- **`title`**: a short, fixed summary of the *kind* of problem. The same for every order that asks for too much.
- **`status`**: the HTTP status, repeated in the body for convenience. (409 Conflict: the request does not fit the state
  the server is in.)
- **`detail`**: the explanation for *this* occurrence.
- **`instance`**: an address for this one occurrence, here the order it happened to.
- **`type`**: an address for this kind of problem, best a page of documentation about it.

Every field is optional, and Spring leaves out what you do not set. Most problems need only `title`, `status` and
`detail`. (In older projects you will also see `"type":"about:blank"`, which means "no special type", and an `instance`
with the path of the request. Spring used to fill in both by itself.)

The response also gets a special content type, `application/problem+json`, so clients can recognise an error
body without even reading it. And you can add your **own fields** (like the list of invalid fields, coming
up). Using a standard means every client developer, and every tool, already knows how to read your errors.
:::

:::step{type=example title="Worked example: a handler for a missing customer"}
```java
@ExceptionHandler(CustomerNotFoundException.class)
public ProblemDetail customerNotFound(CustomerNotFoundException e) {
    ProblemDetail problem = ProblemDetail.forStatusAndDetail(HttpStatus.NOT_FOUND, e.getMessage());
    problem.setTitle("Customer not found");
    return problem;
}
```

- **`ProblemDetail.forStatusAndDetail(status, detail)`** creates a problem with a status and a detail. The
  detail comes from the exception's message (`"No customer 42"`).
- **`setTitle(...)`** sets the fixed summary.
- Returning the `ProblemDetail` is enough: Spring uses its status for the response and writes it as JSON.

Notice what the service and the controller never had to do: nothing. The service throws, the controller
does not catch, and this one method turns it into a correct 404 for **every** endpoint that can lose a
customer.
:::

:::step{type=task task=not_found_problem title="Your turn: a 404 problem for missing products"}
In `ApiErrors`, add a handler for **`ProductNotFoundException`**: a `ProblemDetail` with status **404**, the
exception's message as the detail, and the title **`Product not found`**.

New imports for this task, at the top of the file:

```java
import com.shop.product.ProductNotFoundException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
```

Build and start again in Terminal 1:

```bash run
cd /workspace/17-errors && mvn -q -o package -DskipTests && java -jar target/errors.jar
```

And ask for product 99 again in the second terminal:

```bash run
curl -i localhost:8080/products/99
```

```text
HTTP/1.1 404 
Content-Type: application/problem+json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:00:58 GMT

{"detail":"No product 99","status":404,"title":"Product not found"}
```

That is the real answer from our lab machine. (Spring writes these fields in alphabetical order; the order means nothing.)
And there is no stack trace in the log. Press **Check**.

Usual slips: no `@ExceptionHandler` above the method (then the answer stays a 500), `forStatus` instead of
`forStatusAndDetail` (then the `detail` is missing), the wrong `HttpStatus` (`NOT_FOUND` is 404), or the handler method inside
`ProductController`. There it works too, but only for that one controller.
:::

:::step{type=concept title="Validation errors, with every field"}
Chapter 16 ended with a promise: the validation failure (`MethodArgumentNotValidException`) holds every
field that failed, and the client deserves to see them. You need two new tools for that.

**Tool 1: reading the failed rules.** `e.getBindingResult().getFieldErrors()` gives a list of **`FieldError`** objects, one
for each rule that failed. Each has **`getField()`**, the field's name, and **`getDefaultMessage()`**, the rule's message.
Here a handler only prints them:

```java
for (FieldError f : e.getBindingResult().getFieldErrors()) {
    System.out.println(f.getField() + ": " + f.getDefaultMessage());
}
```

For a product without a name and with the price -1, our lab machine printed:

```text
name: must not be blank
pricePaise: must be greater than 0
```

The validator does not report them in a fixed order: we sent the same request three times, and once the price came first.
So clients should look fields up by name, never by position.

**Tool 2: a field of your own in a problem.** **`setProperty(name, value)`** adds one. The value can be a text, a number, or
a whole `Map`, which becomes a JSON object. Here is a problem that tells how many pieces are left of each product:

```java
Map<String, Integer> left = new LinkedHashMap<>();
left.put("KUL-1", 2);
left.put("SAM-1", 0);

ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.CONFLICT);
problem.setTitle("Out of stock");
problem.setProperty("left", left);
```

```json
{"status":409,"title":"Out of stock","left":{"KUL-1":2,"SAM-1":0}}
```

- **`forStatus`** creates a problem with only a status. There is no single `detail` when several things are wrong.
- A **`LinkedHashMap`** keeps the order you put things in (a plain `HashMap` does not promise any order).

For the validation failure you want a map from each field's name to its message. A form can then put each message right
next to its field. That is your next task.
:::

:::step{type=task task=validation_problem title="Your turn: a 400 problem that lists every field"}
In `ApiErrors`, add a handler for **`MethodArgumentNotValidException`**: status **400**, title **`Invalid request`**, and
a property **`errors`**: a map from each field name to its message. (If one field breaks two rules, one of the two messages
is enough.)

New imports for this task:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
```

Build and start again in Terminal 1:

```bash run
cd /workspace/17-errors && mvn -q -o package -DskipTests && java -jar target/errors.jar
```

And send an invalid product from the second terminal:

```bash run
curl -i -X POST localhost:8080/products -H "Content-Type: application/json" -d '{"name": "", "pricePaise": -1}'
```

```text
HTTP/1.1 400 
Content-Type: application/problem+json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:00:58 GMT
Connection: close

{"status":400,"title":"Invalid request","errors":{"pricePaise":"must be greater than 0","name":"must not be blank"}}
```

You should see the same, with the two fields in either order. Press **Check**.

Usual slips: `MethodArgumentNotValidException` imported from the wrong package (it is
`org.springframework.web.bind`), `getGlobalErrors()` instead of `getFieldErrors()`, or the map added with a name
other than `errors`.
:::

:::step{type=concept title="What about bugs? The 500 that does not leak"}
Some exceptions are real bugs: a `NullPointerException` you did not expect. Those *should* be 500. But be
careful what a 500 tells the outside world. A stack trace, a database error text or a file path in a
response is a gift to an attacker: it reveals which libraries you use and how your code is structured.

Spring Boot's default 500 body is safe (`"error":"Internal Server Error"`, no stack trace). But it is not a
`ProblemDetail`, and neither are the answers to a wrong method or to broken JSON. Since Spring Boot 4.2, one switch gives
all of them the same shape:

```java
@Configuration
public class WebConfig implements WebMvcConfigurer {

    @Override
    public void configureProblemDetails(ProblemDetailsConfigurer configurer) {
        configurer.renderUnhandledExceptions(true);
    }
}
```

**`WebMvcConfigurer`** is an interface with one method for each part of Spring MVC that you can adjust. You override only
the ones you need. With this switch, your own handlers still come first, and Spring turns every other exception into a
problem.

You do not need the switch for **Check**. If you want to try it, make a new file `WebConfig.java` next to `ApiErrors.java`, with
the class above and these lines at its top:

```java
package com.shop;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.ProblemDetailsConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;
```

We tried it on our lab machine, with one endpoint that crashes on purpose:

```text
DELETE /products               {"detail":"Method 'DELETE' is not supported.","status":405,"title":"Method Not Allowed"}
POST /products, broken JSON    {"detail":"Failed to read request","status":400,"title":"Bad Request"}
a NullPointerException         {"status":500,"title":"Internal Server Error"}
```

The bug tells the client nothing about the inside. Everything about it goes to *your* log: an `ERROR` line with the whole
stack trace. (With the request id from chapter 18 you will find the right one later.)

**An older way, with a trap.** In many projects you will meet a handler for everything, `@ExceptionHandler(Exception.class)`,
that answers 500. It also catches Spring's own exceptions. On our lab machine, such a handler turned a wrong method,
broken JSON and even an unknown path into 500, instead of 405, 400 and 404. The switch above does not have this problem.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A service throws `OrderNotFoundException`, and no handler exists for it. What does the client get?
:::
- [ ] 404, because the name says that it was not found
- [x] 500, as for every exception without a handler
- [ ] 400, because the client asked for a wrong order
:::explain
Spring has no idea what your exception means. Unhandled exceptions are 500. An `@ExceptionHandler` in the
advice class is how you say "this one means 404".
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`ApiErrors` handles `ProductNotFoundException`. A new `ReviewController` also throws it. Does it get the 404 problem?
:::
- [ ] No: each controller needs a handler of its own
- [ ] Only if it extends the class `ApiErrors`
- [x] Yes: the advice covers every controller
:::explain
That is the point of `@RestControllerAdvice`: one class, applied to all controllers. Every endpoint answers
errors the same way.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why should a 500 response not include the exception's stack trace?
:::
- [x] It shows strangers how the app is built, and sometimes its data
- [ ] It is too long for the body of an answer
- [ ] JSON has no way to hold a stack trace
:::explain
Internal details help attackers and confuse users. Log them on the server, with a request id; send the
client a short, generic problem.
:::
:::

:::step{type=deep-dive title="Go deeper: ErrorResponseException, and an older setting"}
**Exceptions that carry their status.** Your own exception can extend Spring's `ErrorResponseException` and
build its `ProblemDetail` itself. With the switch from this chapter (`renderUnhandledExceptions`), Spring then sends that
problem without any handler. Handlers in one advice class are often easier to read, though, because all error answers
are in one place.

**An older setting.** Before Spring Boot 4.2, people used the property `spring.mvc.problemdetails.enabled=true` to get
Spring's own errors as problems. It still works, but its handler comes before yours: on our lab machine, our `errors` list
disappeared from the answer to an invalid product. The switch lets your handlers go first.

**The type field.** An address in `type` pays off when many people use your API. Each kind of problem then has a page that
says what it means and what to do about it.
:::

:::step{type=recap title="What you can do now"}
Your API now fails clearly and consistently:

- An exception of your own with **no handler is a 500**. Business exceptions (like "not found") need a handler.
- **`@RestControllerAdvice`** + **`@ExceptionHandler(X.class)`**: one class that turns exceptions from every
  controller into responses.
- **`ProblemDetail`** (RFC 9457): `title`, `status`, `detail`, and if you like `instance` and `type`, plus your own
  properties with `setProperty`; sent as `application/problem+json`.
- Validation failures: read `getBindingResult().getFieldErrors()` into a field-to-message map, and return a
  400 problem with it.
- Unexpected errors: the details go to the server's log, the client gets a short, generic 500. The switch
  `renderUnhandledExceptions(true)` does this for every exception without a handler.

:::photo{src="/lesson-images/spring/spring-17-notes.webp" alt="Sketchnote: Errors as answers. Turn exceptions into clear, standard error answers in one place. Flow: a service throws, the controller does not catch, the advice's handler runs, a ProblemDetail is sent. Remember: your own exception with no handler is a 500; @RestControllerAdvice applies to every controller; ProblemDetail has title, status, detail and instance; log the details and send the client a short 500." ai="true"}
One page of notes for this chapter. (`instance` is still part of the format. Since Spring Framework 7.1 it is only there
when you set it yourself.)
:::

Next, chapter 18: code that runs around every request, with filters and interceptors.
:::
