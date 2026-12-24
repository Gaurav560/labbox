:::step{type=story title="Part 4: production-ready"}
Welcome to Part 4. The Shop API now has endpoints, validation, errors, a database and transactions. Part 4 is about
what makes code safe to run for real customers, and safe to change next month: **tests**, **logs and health
checks**, **security**, and **calling other services**. It ends with a capstone where you build a complete
checkout yourself.

We start with tests, because every other change you will ever make is safer with them. Until now, LabBox's hidden
checks tested your code. In a real team, **you** write the tests. They run on every change, on your laptop and on
the build server, and they catch the bug before a customer does. Spring Boot gives you excellent tools for it, and
this chapter teaches the one you will use most: testing the web layer.

:::mission
Write tests for `ProductController`. The check runs your tests on the correct controller (they must pass), and
then on broken ones (they must fail).
:::
:::

:::step{type=concept title="What a test is, and what makes one good"}
A **test** is a small piece of code that runs your code and checks the result automatically. In Java, tests are
written with **JUnit**: a method marked `@Test` in a class under `src/test/java`. Maven runs them all in the
`test` phase (chapter 2), and a failing test stops the build.

A good test:

- **passes when the code is right**;
- **fails when the code is wrong**, with a message that says what was expected and what happened;
- runs **fast**, and gives the **same answer every time**.

The second point is the one beginners forget. A test that passes no matter what proves nothing. It only feels
safe. That is why this chapter's check also runs your tests against **deliberately broken controllers**: your
tests must notice each bug. That is the real job of a test.

Car makers have the same idea, built in metal: a crash test dummy is crashed on purpose, again and again, so the
failure shows up in the lab and never on the road. A good test does that for your code.

:::photo{src="/lesson-images/spring/crash-dummy.webp" alt="A THOR crash test dummy with a tan body and visible joints and cables, sitting in a test laboratory" credit="Lin Pan" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Female_Crash_Test_Dummy_-_THOR_5th.jpg"}
A crash test dummy: break it in the lab, so nothing breaks on the road. Your tests are the dummy for your code.
:::

Every test has the same three parts, often written as comments:

```java
// arrange: set up what the test needs
// act:     do the thing being tested
// assert:  check the result
```

:::

:::step{type=concept title="Test slices: start only what you need"}
You could test the whole app, with `@SpringBootTest`: everything starts, every bean, the database, the web
server. That is the most realistic test, and the slowest, and when it fails, the cause could be anywhere.

Spring Boot also offers **test slices**: they start **one layer** only.

:::diagram{name="test-slices"}
A slice starts one layer; the layer below it is replaced by a mock.
:::

- **`@WebMvcTest(SomeController.class)`**: starts that controller, plus Spring MVC (routing, JSON, validation,
  error handling). No services, no repositories, no database. For testing **URLs, status codes and JSON**.
- **`@DataJpaTest`**: starts entities, repositories and an in-memory database (chapter 26).
- **`@SpringBootTest`**: everything, for testing a whole flow end to end.

A web slice starts in a second or two (this chapter's took 1.75 seconds on our lab machine) and checks exactly the
controller's job. But the controller needs a `ProductService`, and the slice does not create one. So you give it a
**fake**.
:::

:::step{type=concept title="Mocks: a fake you control"}
A **mock** is a fake object that looks like a real one (same type, same methods), but whose answers **you decide**
in the test. The library that makes mocks is **Mockito**. It comes with `spring-boot-starter-webmvc-test`, the test
partner of `spring-boot-starter-webmvc`: since Spring Boot 4, a starter has a second one with `-test` at the end for
what its tests need. You find both in this chapter's `pom.xml`, the second one with `<scope>test</scope>`, which
means: only for tests, never in the jar you ship.

```java
@MockitoBean
GreetingService service;
```

**`@MockitoBean`** on a test field creates a Mockito mock of `GreetingService` and puts it into the test's
application context, in place of the real bean. The controller gets the mock through its constructor, as usual.

Then, in each test, you say what the mock should answer:

```java
when(service.greet("Asha")).thenReturn("Hello, Asha");
```

Read it literally: "**when** `greet("Asha")` is called, **then return** `"Hello, Asha"`". For any call you did not
set up, a mock returns an empty value (`null`, `0`, an empty `Optional`, an empty list).

The answer must have the type the method returns. When that is an `Optional`, as with the `find` methods of the
chapters before, wrap the value yourself. `Optional.of(value)` is an `Optional` with a value in it, and
`Optional.empty()` is one with nothing in it. For a class that looks up customers by phone number:

```java
when(customers.byPhone("9820011223")).thenReturn(Optional.of(new Customer("Asha")));   // this one is found
when(customers.byPhone("9000000000")).thenReturn(Optional.empty());                     // this one is not
```

Why a mock and not the real service? Because this test is about the **controller**: does `/greet/Asha` reach the
right method, and come back as the right JSON? With a mock, the test is fast, and it fails only when the
**controller** is wrong. The service gets its own tests.
:::

:::step{type=concept title="MockMvc: requests without a server"}
**`MockMvc`** sends requests to your controllers **without a real server or network**, through the same
DispatcherServlet, handler mapping and Jackson you learned about in chapter 10. In a `@WebMvcTest` you get it from
Spring: a field of type `MockMvc`, marked `@Autowired`. (In your own classes a constructor is the better way, as
chapter 6 said. In tests, a field is the custom: JUnit creates the test object, not Spring.)

```java
mvc.perform(get("/greet/Asha"))                       // act: send GET /greet/Asha
        .andExpect(status().isOk())                    // assert: status 200
        .andExpect(jsonPath("$.text").value("Hello, Asha"));   // assert: the JSON field "text"
```

- **`perform(get(...))`** sends the request (`post`, `put`, `delete`... work the same).
- **`andExpect(status().isOk())`** checks the status; also `isNotFound()`, `isCreated()`, `isBadRequest()`...
- **`jsonPath("$.text")`** reads a value from the JSON response: `$` is the whole body, `.text` its `text` field.
  `$[0].name` would be the `name` of the first element of an array.

`get(...)`, `status()`, `jsonPath(...)` and `when(...)` look like methods of your own class, but they are `static`
methods of other classes. Normally you would write `MockMvcRequestBuilders.get("/greet/Asha")`. A line that starts
with **`import static`** at the top of the file lets you leave out the class name. The next step shows all these
lines; you will need the same ones.
:::

:::step{type=example title="Worked example: a complete controller test"}
Here is a small greeting controller. `GET /greet/Asha` answers `{"text": "Hello, Asha"}`, and `?times=2` says it
twice:

```java
@RestController
public class GreetingController {

    private final GreetingService service;

    public GreetingController(GreetingService service) {
        this.service = service;
    }

    @GetMapping("/greet/{name}")
    public Map<String, String> greet(@PathVariable String name, @RequestParam(defaultValue = "1") int times) {
        return Map.of("text", service.greet(name).repeat(times));
    }
}
```

And here is a full test class for it, with every import:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(GreetingController.class)
class GreetingControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    GreetingService service;

    @Test
    void greetsByName() throws Exception {
        when(service.greet("Asha")).thenReturn("Hello, Asha");          // arrange

        mvc.perform(get("/greet/Asha"))                                  // act
                .andExpect(status().isOk())                              // assert
                .andExpect(jsonPath("$.text").value("Hello, Asha"));
    }

    @Test
    void timesMustBeANumber() throws Exception {
        mvc.perform(get("/greet/Asha").param("times", "many"))
                .andExpect(status().isBadRequest());
    }
}
```

`.param("times", "many")` adds `?times=many` to the request. `many` is not a number, so Spring must answer 400
(chapter 11). The second test sets up no mock, because the request never gets as far as the service. We ran this
class on our lab machine: both tests passed.

Each `@Test` method is independent. You cannot count on the order in which JUnit runs them, so each one sets up what
it needs. The method names read like sentences ("greets by name", "times must be a number"): when one fails, the
name already tells you what broke. `throws Exception` is there because `perform` can throw; any exception fails the
test.

:::trace{title="What happens when greetsByName runs"}
| step | what runs | result |
|---|---|---|
| start | the web slice starts GreetingController with the mock | about 2 seconds |
| arrange | when(service.greet("Asha")).thenReturn(...) | the mock is told its answer |
| act | mvc.perform(get("/greet/Asha")) | routing, the controller, the mock, Jackson |
| assert | status().isOk() | 200: passes |
| assert | jsonPath("$.text").value("Hello, Asha") | matches: passes |
:::
:::

:::step{type=predict title="Guess first"}
:::question
In a `@WebMvcTest`, you forget the `@MockitoBean ProductService` field. What happens?
:::
- [ ] The test uses the real `ProductService`
- [x] The test cannot start: the slice makes no `ProductService` for the controller
- [ ] The controller gets `null`, and answers 500
:::explain
A web slice only creates the web layer. Services are not scanned, so the controller's constructor has nothing to
receive, and the context fails to start. A mock fills exactly that gap.
:::
:::

:::step{type=try title="Run the tests" file="25-testing-controllers/src/test/java/com/shop/product/ProductControllerTest.java"}
Your test class, `ProductControllerTest`, is on the right: a `@WebMvcTest` with no tests yet. The controller under
test answers `GET /products/{id}` with the product, or `404` when `service.find(id)` returns an empty `Optional`.

Maven runs every test in `src/test/java`. Until now you built with `-q` (quiet), which hides Maven's own report. Here
that report is what you want to read, so leave `-q` out:

```bash run
cd /workspace/25-testing-controllers && mvn -o test
```

Maven lists its phases, and near the end it counts the tests. On our lab machine:

```text
[INFO] Tests run: 0, Failures: 0, Errors: 0, Skipped: 0
[INFO]
[INFO] ------------------------------------------------------------------------
[INFO] BUILD SUCCESS
```

No tests yet, so nothing could fail. `BUILD SUCCESS` with 0 tests proves nothing, which is why you always look at
**both** lines: how many tests ran, and how many of them failed. **Failures** are tests whose check was not met;
**Errors** are tests that stopped with another exception.

You need no running app for this, and no second terminal: the test starts what it needs, and stops it again.
:::

:::step{type=task task=controller_test title="Your turn: test ProductController" file="25-testing-controllers/src/test/java/com/shop/product/ProductControllerTest.java"}
In `ProductControllerTest.java`, write at least **two** tests, built like the ones for the greeting controller:

1. The service finds product 1. Then `GET /products/1` answers **200**, and the JSON has the product's **name**.
2. The service finds nothing. Then `GET /products/99` answers **404**.

The class needs a `MockMvc` field and a mock of `ProductService`. In each test you decide what the service's method
`find(...)` answers: it takes the id and returns an `Optional<Product>`. A `Product` is made with its id, its name and
its price in paise, for example `new Product(7, "Kachori", 1500)`; choose any product you like. The imports are those
of the worked example, and `java.util.Optional`.

Run your tests until all of them pass:

```bash run
cd /workspace/25-testing-controllers && mvn -o test
```

On our lab machine, the last lines said:

```text
[INFO] Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
[INFO]
[INFO] ------------------------------------------------------------------------
[INFO] BUILD SUCCESS
```

Above them you find Spring's start-up lines, and some `WARNING` lines about a **Java agent**. They come from Mockito,
which loads such a helper while the tests run, to build its fakes. A later version of Java will want that helper named
in the build. Today, nothing is wrong, and your tests are fine.

Now see a failure once, on purpose. In your first test, expect a wrong name, for example `"Samosa"` where the product
is called `"Mango kulfi"`, and run the same command again. On our lab machine, among the output:

```text
[ERROR] Tests run: 2, Failures: 1, Errors: 0, Skipped: 0, Time elapsed: 5.945 s <<< FAILURE! -- in com.shop.product.ProductControllerTest
...
[ERROR] Failures:
[ERROR]   ProductControllerTest.returnsTheProduct:30 JSON path "$.name" expected:<Samosa> but was:<Mango kulfi>
```

The test's name, the line (30, in our version of the file), what was expected and what came back. A little higher,
MockMvc prints the whole request and the whole answer: look for `Status = 200` and
`Body = {"id":1,"name":"Mango kulfi","pricePaise":2000}`. Put the right name back, and press **Check**.

Usual slips:

- `@MockBean` from an older tutorial. Spring Boot 4 has removed it, so the class does not compile. Use `@MockitoBean`.
- No mock at all: `required a bean of type 'com.shop.product.ProductService' that could not be found`.
- `when(...)` for another id than the one in the request. With `find(2)` set up and `/products/1` requested, the mock
  returns an empty `Optional`, and the first test says `Status expected:<200> but was:<404>`.
- A test method without `@Test`, or one that is `private` or not `void`. JUnit leaves it out, and `Tests run` shows
  fewer tests than you wrote. For the last two, Maven also prints a warning that ends with `It will not be executed.`
:::

:::step{type=task task=catches_bug title="Your turn: catch the planted bug" file="25-testing-controllers/src/main/java/com/shop/product/ProductController.java" line="19"}
The check replaces `ProductController` with a broken version (it makes a small, realistic mistake in one of the two
cases) and runs **your** tests again. If your tests check both cases properly, at least one fails there, and this task
passes.

This task may be green already, because the check ran your two tests on the broken version too. Do it once by hand as well:
to see your own test catch a bug is worth two minutes. The controller is on the right. In line 19, change `notFound()` into
`ok()`: now it answers 200 for a product that does not exist, the kind of slip that happens while tidying up code. Run
your tests again:

```text
[ERROR] Failures:
[ERROR]   ProductControllerTest.unknownIdIs404:36 Status expected:<404> but was:<200>
```

That is our lab machine's answer, and yours should look the same, with your own test's name. **Then put `notFound()`
back** and see all tests pass again before you press **Check**.

If no test failed, your tests do not check that case yet, and the check's message says the same. This is exactly how
real teams think about tests: "if someone breaks this, will a test notice?"
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A test checks only `status().isOk()` for `GET /products/1`. The controller starts returning the wrong product. Does the test fail?
:::
- [ ] Yes: the product in the answer is another one
- [ ] Yes: MockMvc compares the whole answer
- [x] No: the test never looks at the body
:::explain
A test proves only what it asserts. Check the parts of the answer that matter: the status *and* the important
fields.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
In a test, a mock has no `when(...)` set up for `service.find(5)`. What does `find(5)` return?
:::
- [ ] It throws an exception
- [x] It returns an empty `Optional`
- [ ] It returns what the real service would return
:::explain
Mockito returns `null`, `0`, `false`, an empty `Optional` or an empty collection, depending on the return type.
That is often useful: "not found" needs no setup at all.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Which annotation starts only controllers, JSON and MockMvc?
:::
- [ ] @SpringBootTest
- [ ] @DataJpaTest
- [x] @WebMvcTest
:::explain
`@WebMvcTest` is the web slice. `@SpringBootTest` starts everything; `@DataJpaTest` starts the data layer.
:::
:::

:::step{type=deep-dive title="Go deeper: the test pyramid, verify, and other ways to write the same test"}
**The test pyramid.** Most teams aim for many fast unit and slice tests, fewer full `@SpringBootTest` tests, and
very few tests through a real browser or a deployed server. Slices give quick, precise failures; full tests catch
wiring mistakes slices cannot see.

**Checking calls.** Mockito can also check that a method *was called*: `verify(service).find(1)`. Use it when the
call itself is the behaviour (for example, "a confirmation email was sent").

**Older code.** You will see `@MockBean` in many projects and tutorials. It came from Spring Boot and did the same job.
Version 3.4 replaced it with `@MockitoBean`, which belongs to Spring Framework itself, and version 4.0 removed it.
`@WebMvcTest` has moved too: in Spring Boot 3 it was in `org.springframework.boot.test.autoconfigure.web.servlet`, now it
is in `org.springframework.boot.webmvc.test.autoconfigure`.

**Two newer ways to write the same test.** `MockMvcTester` does what `MockMvc` does, but the checks are written with
AssertJ, the library of the next chapter, and no `throws Exception` is needed:

```java
assertThat(mvc.get().uri("/greet/Asha")).hasStatusOk()
        .bodyJson().extractingPath("$.text").isEqualTo("Hello, Asha");
```

`RestTestClient`, new in Spring Framework 7, sends the request like a real HTTP client. Add
`@AutoConfigureRestTestClient` to the test class, and the same test can later run against a real, started server:

```java
client.get().uri("/greet/Asha").exchange()
        .expectStatus().isOk()
        .expectBody().jsonPath("$.text").isEqualTo("Hello, Asha");
```

Both ran green next to our greeting test. `MockMvc` itself stays, and it is the one you will meet most often.

**Service tests.** A service often needs no Spring at all: `new ProductService(fakeRepository)` in a plain JUnit
test, no context, no annotations, milliseconds to run.
:::

:::step{type=recap title="What you can do now"}
You can now test the web layer the way professional teams do:

- **JUnit**: `@Test` methods in `src/test/java`; `mvn test` runs them; a failure stops the build.
- A good test passes on right code and **fails on wrong code**: arrange, act, assert.
- **`@WebMvcTest(Controller.class)`** starts only the web layer; **`@MockitoBean`** replaces the service with a
  **mock**; **`when(...).thenReturn(...)`** sets its answers (for an `Optional`: `Optional.of(...)` or
  `Optional.empty()`).
- **`MockMvc`**: `perform(get(...))`, `andExpect(status()...)`, `andExpect(jsonPath("$.field").value(...))`.
- Read a run: how many tests ran, how many failed. Read a failure: test name, line, expected and actual.
- Ask of every test: if someone breaks the code, will it notice? Break it once by hand, and see.

:::photo{src="/lesson-images/spring/spring-25-notes.webp" alt="Sketchnote: Testing controllers. A good test passes on right code and fails on wrong code. Flow: arrange the mock, perform a request, expect the status, check the JSON. Remember: @WebMvcTest starts only the web layer; @MockitoBean replaces the service with a mock; jsonPath reads a field of the answer; a test proves only what it checks." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 26: testing what a mock cannot, the database queries themselves.
:::
