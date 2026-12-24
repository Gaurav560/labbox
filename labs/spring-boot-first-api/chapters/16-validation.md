:::step{type=story title="Never trust the request"}
Right now, the Shop API accepts anything. A product with an empty name? Saved. A price of minus five rupees?
Saved. A customer whose email is "hello" and whose phone is "12"? Saved. Every one of those will cause
trouble later: an empty line on the menu, a negative bill, an email that bounces, an SMS that never arrives.

Clients make mistakes, and some clients are not friendly at all. The rule every backend lives by is: **check
everything that comes in, before using it.** Spring makes this almost effortless with **Bean Validation**:
you write the rules as annotations on your input classes, and Spring checks every request against them
before your method ever runs.

:::mission
Reject bad products and bad customers with a clear 400, using validation annotations.
:::
:::

:::step{type=concept title="See the problem first" file="16-validation/src/main/java/com/shop/product/NewProduct.java" line="3-5"}
`NewProduct` is on the right: a name and a price, no rules at all. Start the app and send it nonsense:

```bash run
cd /workspace/16-validation && mvn -q -o package -DskipTests && java -jar target/validation.jar
```

In a second terminal:

```bash run
curl -i -X POST localhost:8080/products -H "Content-Type: application/json" -d '{"name": "", "pricePaise": -5}'
```

```text
HTTP/1.1 201 
Location: /products/4
Content-Type: application/json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:00:03 GMT

{"id":4,"name":"","pricePaise":-5}
```

That is what our lab machine answered: `201 Created`. The shop now sells a nameless product for minus five paise. Every
client of the API can do this. Let's close the door.
:::

:::step{type=concept title="Rules as annotations: Bean Validation"}
**Bean Validation** (the `jakarta.validation` standard, provided by a library called Hibernate Validator) lets
you write rules directly on the fields of a class. The validation starter, `spring-boot-starter-validation`,
is already in this project's pom.

Here is a customer address with rules:

```java
public record NewAddress(
        @NotBlank @Size(max = 100) String line1,
        @NotBlank String city,
        @Pattern(regexp = "[0-9]{6}") String pin,
        @Min(1) @Max(5) int floor) {
}
```

Read each annotation as a sentence about its field:

- `line1` must **not be blank** (not null, not empty, not only spaces), and at most **100 characters**.
- `city` must not be blank.
- `pin` must **match the pattern** "exactly six digits".
- `floor` must be **between 1 and 5**.

The rules sit right next to the data they protect, so anyone reading the class sees exactly what a valid
address is. That is documentation and enforcement in one place.
:::

:::step{type=concept title="The annotations you will use most"}
A reference you can come back to. All come from `jakarta.validation.constraints`:

- **`@NotNull`**: must be present (not null). Empty text is allowed. (On an `int` it does nothing: an `int` is never null,
  and Jackson already refuses a body without it, chapter 12.)
- **`@NotBlank`**: text must have at least one non-space character. The usual choice for names.
- **`@NotEmpty`**: a text, list or map must not be null or empty. Good for "at least one item".
- **`@Size(min = .., max = ..)`**: length of a text, or size of a list.
- **`@Min(..)`, `@Max(..)`**: number range (inclusive).
- **`@Positive`**, **`@PositiveOrZero`**: greater than 0, or 0 and up.
- **`@Email`**: looks like an email address. (It checks only the form. On our lab machine even `asha@shop` passed; whether
  someone reads mail there, only a mail can show.)
- **`@Pattern(regexp = "...")`**: matches a regular expression.
- **`@Past`**, **`@Future`**: a date before or after now.

One subtle point that catches everyone: **most rules accept `null`**. `@Size`, `@Email`, `@Pattern`, `@Min`
all say "if there is a value, it must...". A missing email passes `@Email`.

And an **empty** text is not `null`. We tried `"email": ""` on our lab machine: `@Email` let it pass, and `@NotNull @Email` let it
pass too. So for a text that must be there, one rule does the job: **`@NotBlank`**. To make a text required *and* checked,
write both: `@NotBlank @Email String email`. Keep `@NotNull` for values that are not texts, like a date or an object inside
the body.
:::

:::step{type=concept title="Switching it on: @Valid"}
Annotations on the record only *describe* the rules. Nothing checks them until you ask. You ask with
**`@Valid`** on the controller parameter:

```java
@PostMapping("/addresses")
public ResponseEntity<Address> create(@Valid @RequestBody NewAddress body) { ... }
```

Now, for every request, Spring:

1. reads the JSON into a `NewAddress` (chapter 12),
2. **validates** it against every annotation,
3. if anything fails, **stops**: your method is never called, and the client gets **400 Bad Request**,
4. if everything passes, calls your method with a body you can trust.

Forgetting `@Valid` is the most common validation bug: the annotations are there, everything looks right,
and nothing is checked. If your rules "do not work", look for `@Valid` first.
:::

:::step{type=task task=validate_product title="Your turn: validate new products"}
Two changes:

1. In `NewProduct.java`: the `name` must not be blank and at most **40** characters; `pricePaise` must be
   **positive**.
2. In `ProductController.java`, switch validation on for the `create` method's body.

Every annotation needs its `import` line, in the file where you use it. For `NewProduct.java`, below the `package` line:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;
```

And for `ProductController.java`:

```java
import jakarta.validation.Valid;
```

Build and start again in Terminal 1:

```bash run
cd /workspace/16-validation && mvn -q -o package -DskipTests && java -jar target/validation.jar
```

In the second terminal, send the same nonsense again, and then a good product:

```bash run
curl -i -X POST localhost:8080/products -H "Content-Type: application/json" -d '{"name": "", "pricePaise": -5}'
```

```bash run
curl -i -X POST localhost:8080/products -H "Content-Type: application/json" -d '{"name": "Vada pav", "pricePaise": 2500}'
```

This time the nonsense gets `400 Bad Request`, and nothing is saved. The good product still gets `201`, with the id 4: that
number was never used up. Press **Check**.

Usual slips: the rules written but `@Valid` forgotten (everything is still accepted), `@Positive` from the wrong
package (it must be `jakarta.validation.constraints.Positive`), or `@Size(40)` instead of `@Size(max = 40)` (that
does not compile: `@Size` has no single value).
:::

:::step{type=example title="What the server knows, and the client does not (yet)"}
Look at the 400 the client received:

```text
HTTP/1.1 400 
Content-Type: application/json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:32:43 GMT
Connection: close

{"timestamp":"2026-12-23T21:32:43.274Z","status":400,"error":"Bad Request","path":"/products"}
```

It says *something* was wrong, but not what. Now look at the server's log in Terminal 1. Spring logged the full
story; on our lab machine it was one very long line, shortened here:

```text
Resolved [org.springframework.web.bind.MethodArgumentNotValidException: Validation failed for argument [0] ... with 2 errors:
 [Field error in object 'newProduct' on field 'pricePaise': rejected value [-5]; ... default message [must be greater than 0]]
 [Field error in object 'newProduct' on field 'name': rejected value []; ... default message [must not be blank]] ]
```

(Your two errors may stand in the other order.) Everything is there: **which field**, **what value was sent**, and **a message** for each rule that failed.
`MethodArgumentNotValidException` is the exception Spring throws when `@Valid` fails, and it carries all of
those errors.

The client deserves that information too: a phone app could highlight the name field and show "must not
be blank". Turning this exception into a clear JSON answer is exactly what chapter 17 does. For now, the
important part works: bad data never reaches your code.
:::

:::step{type=concept title="Regular expressions, just enough" file="16-validation/src/main/java/com/shop/customer/NewCustomer.java" line="3-6"}
The second task validates customers, and an Indian mobile number needs `@Pattern`, which uses a **regular
expression** (a "regex"): a small language for describing text. You only need a few pieces:

- `[0-9]` matches **one digit** (any character from 0 to 9).
- `{6}` after something means **exactly 6 times**.
- So **`[0-9]{6}`** means "exactly six digits, nothing else". That is the form of an Indian PIN code.

`@Pattern` checks the **whole** value against the expression, so `56001` (too short), `5600011` (too long) and `560 001`
(a space) all fail, and `560001` passes.

A few more you will meet: `[A-Z]` one capital letter, `[a-z]+` one or more small letters, `\\d` (written
with two backslashes in Java) is another way to say a digit. Regexes can get complicated; keep yours short
and add a comment saying what it means.
:::

:::step{type=task task=validate_customer title="Your turn: validate new customers"}
In `NewCustomer.java`: `name` must not be blank; `email` is required and must be an email address; `phone` is required
and must be exactly 10 digits. Required means: neither missing nor empty. (Remember which rules accept a missing value, or
an empty one.) Then switch validation on in `CustomerController`.

The imports work as in the first task: `Valid` for the controller, and for `NewCustomer.java` one line for each rule you
use. `Email` and `Pattern` are in the package of `NotBlank`, `jakarta.validation.constraints`.

Build and start again in Terminal 1:

```bash run
cd /workspace/16-validation && mvn -q -o package -DskipTests && java -jar target/validation.jar
```

And try a bad phone, then a good customer, in the second terminal:

```bash run
curl -i -X POST localhost:8080/customers -H "Content-Type: application/json" -d '{"name": "Asha", "email": "asha@shop.in", "phone": "98765"}'
```

```bash run
curl -i -X POST localhost:8080/customers -H "Content-Type: application/json" -d '{"name": "Asha", "email": "asha@shop.in", "phone": "9876543210"}'
```

`400`, then `201` (that is what our lab machine answered). Press **Check**.

Usual slips: only `@Email` on the email, or only `@Pattern` on the phone (a missing value then passes); `@NotNull` instead of
`@NotBlank` on the email (then `""` passes); or `@Pattern` on a number type (a pattern needs a `String`; keep `phone` as text).
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
`NewProduct` has `@NotBlank String name`, but the controller parameter is `@RequestBody NewProduct body` (no `@Valid`). A blank name arrives. What happens?
:::
- [ ] The client gets a 400 that names the field
- [x] The product is saved with the blank name: nobody asked for a check
- [ ] The client gets a 500, because the rule is broken
:::explain
The annotations describe rules; `@Valid` makes Spring check them. Without it, the body goes straight to
your method.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`email` has only `@Email`. A request leaves out the email entirely. Is it valid?
:::
- [x] Yes: `@Email` accepts a missing value
- [ ] No: `@Email` also means that it is required
- [ ] No: Spring refuses every `null` in a body
:::explain
"If there is a value, it must look like an email." To require it, add `@NotBlank` as well. (`@NotNull` is not enough here:
an empty text, `""`, would still pass.)
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
The shop prints coupon codes. Which one matches `@Pattern(regexp = "[A-Z]{3}[0-9]{2}")`?
:::
- [ ] KUL5
- [ ] kul50
- [x] KUL50
:::explain
Three capital letters, then exactly two digits, and nothing else. `KUL5` has one digit too few, and `kul50` has small
letters.
:::
:::

:::step{type=deep-dive title="Go deeper: messages, nested objects, and your own rules"}
**Your own messages.** Every annotation takes a `message`: `@Positive(message = "price must be more than 0")`.
That text is what the client will see in chapter 17.

**Nested objects and lists.** For a body that contains other objects (an order with a list of lines), put
`@Valid` on the nested field too, or on the list's type: `List<@Valid OrderLine> lines`. Otherwise the inner
objects are not checked. The capstone (chapter 30) uses exactly this.

**Path and query parameters.** Rules work there too: with `@RequestParam @Min(0) int maxPrice`, the request
`?maxPrice=-5` gets a 400. You need nothing else for it. In older code you will see `@Validated` on the controller class,
which was needed before Spring 6.1. Leave it out: we tried it on our lab machine, and with `@Validated` the same request
answered 500.

**Your own rule.** Say every price must be whole rupees: `2000` paise is fine, `2050` is not. No ready-made annotation says
that, so you write one. It takes two small files. The first declares the annotation (`@interface` is Java's word for that)
and names the class that decides:

```java
@Target(ElementType.FIELD)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = WholeRupeesRule.class)
public @interface WholeRupees {
    String message() default "must be whole rupees, such as 2000";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

The second one decides. Like the ready-made rules, it accepts `null`:

```java
public class WholeRupeesRule implements ConstraintValidator<WholeRupees, Integer> {

    @Override
    public boolean isValid(Integer paise, ConstraintValidatorContext context) {
        return paise == null || paise % 100 == 0;
    }
}
```

From then on, `@Positive @WholeRupees int pricePaise` works like any other rule. We tried it on our lab machine: the price
`2050` got a 400, and the log said `default message [must be whole rupees, such as 2000]`. (`@Target` says that it may stand
on a field, and `@Retention` that it is still there while the app runs. `groups` and `payload` must be there, but you will
hardly ever use them.) These names come from `java.lang.annotation` and `jakarta.validation`. If you try it in your project,
take it out again before you press **Check**: the task allows every price above 0.

A check that needs the database, such as "is this email already registered?", usually belongs in the service instead.
:::

:::step{type=recap title="What you can do now"}
You can now keep bad data out of your API:

- **Bean Validation** rules are annotations on input classes: `@NotBlank`, `@NotNull`, `@NotEmpty`, `@Size`,
  `@Min`/`@Max`, `@Positive`, `@Email`, `@Pattern`, `@Past`/`@Future`.
- Most rules accept `null`, and `@Email` also accepts an empty text. Add **`@NotBlank`** to make a text required; `@NotNull` is
  for everything that is not a text.
- **`@Valid`** on the `@RequestBody` parameter switches checking on. A failure means **400**, and your
  method never runs.
- The failure is a **`MethodArgumentNotValidException`** carrying every field, value and message, visible in
  the server log.
- `[0-9]{10}`: exactly ten digits.

:::photo{src="/lesson-images/spring/spring-16-notes.webp" alt="Sketchnote: Validation. Write the rules as annotations and switch them on with @Valid. Flow: JSON body, read into a record, @Valid checks each rule, 400 or your method runs. Remember: no @Valid, no checking; most rules accept null, so add @NotNull or @NotBlank to require a field; the pattern [0-9] ten times means exactly ten digits; the log names every failed field." ai="true"}
One page of notes for this chapter. (Where it says "@NotNull or @NotBlank": for a text, take `@NotBlank`.)
:::

Next, chapter 17: turning that exception, and every other error, into clear and consistent JSON answers.
:::
