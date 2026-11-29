:::step{type=story title="Who checks the checks?"}
Hivelog has grown to sixteen chapters of rules: ids that must be numbers, 404s that must be honest, keepers who may
add but not delete, frames that stop at ten. Every rule was tried by hand with curl, once, on the day it was written.

Next month someone will tidy `routes/hives.js` and, without noticing, turn a 404 into a 200. Or loosen the schema while
fixing something else. Trying sixteen chapters of curl commands after every change is impossible, so nobody will, and
the bug will reach the keepers' phones.

**Automated tests** are small programs that call Hivelog and check the answers, in a second, every time you type
`npm test`. They are how a team changes code without fear. Car makers do the same with crash tests: deliberately,
repeatably, measuring the same things every time, long before a real driver ever sits in the car.

:::photo{src="/lesson-images/express/crash-test.webp" alt="A silver car after a crash test, crash test dummies inside with deployed airbags, a sign reading Crashed at 40 km/h" credit="Transport For NSW (https://www.transport.nsw.gov.au/)" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ACrash-test-with-airbag-and-safty-belt.jpg"}
A crash test at 40 km/h, comparing dummies with and without belts and airbags.
:::

:::mission
Write tests for reading hives and for who may change them, strong enough that they fail when a bug is planted.
:::
:::

:::step{type=concept title="node:test, assert and supertest" file="17-testing/test/hives.test.js" line="1-12"}
Node has a test runner built in, `node:test`. Open `test/hives.test.js`; one test is already there:

```js
require("./helpers"); // first: it points the app at the test database
const { test } = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");
const app = require("../app");

test("GET /health counts the hives", async () => {
  const res = await request(app).get("/health");
  assert.equal(res.status, 200);
  assert.deepEqual(res.body, { status: "ok", hives: 7 });
});
```

Piece by piece:

| Piece | Does |
|---|---|
| `test(name, fn)` | one test; it passes if `fn` finishes, fails if it throws (or its promise rejects) |
| `assert.equal(a, b)` | throws unless `a === b` |
| `assert.deepEqual(a, b)` | throws unless the two objects or arrays have the same contents |
| `request(app).get("/health")` | supertest: sends a request to the app **without a port**, and gives back the response |

`res.status`, `res.body` (parsed JSON) and `res.headers` are what you check. Supertest is why `app.js` and `server.js`
were split in chapter 1: the tests use the app, nothing listens on a port, and Hivelog does not even need to be running.

`npm test` runs `node --test --test-concurrency=1`, which finds every `*.test.js` file and runs them one after another.
The output, in a terminal:

```text
✔ GET /health counts the hives (46.805492ms)
ℹ tests 1
ℹ pass 1
ℹ fail 0
```

You will also see the logger's lines (`GET /health 200 ...`) between the results: the app is really answering.
:::

:::step{type=concept title="A database for the tests" file="17-testing/test/helpers.js" line="1-32"}
Tests that create a hive must not touch your data, and must find the same records on every run. Open
`test/helpers.js`:

1. Its first line sets `process.env.PGDATABASE` to `hivelog_test`. It must run **before** `require("../app")`, because
   the pool reads the variable when `db.js` is loaded. That is why every test file requires `./helpers` first.
2. `before(...)` runs once before the file's tests: it creates `hivelog_test` if needed and loads `test/data.sql`, the
   same schema and records as the lab's setup. Every file starts from 7 hives.
3. `after(...)` closes the pool when the file's tests end. Without it, the open connections would keep the test process
   waiting for ten seconds.
4. `authAs("keeper")` and `authAs("admin")` give an `Authorization` header with a real signed token, as if Ravi or Asha
   had logged in.

`--test-concurrency=1` matters too: by default Node runs test **files** in parallel, and two files resetting one
database at the same moment would trip over each other.

**Check yourself:** a test creates hive MR-05. Will the next `npm test` fail with a 409? (No: `before` reloads the
records, so MR-05 is gone when the next run starts.)
:::

:::step{type=predict title="Guess first"}
:::question
Your only test of a single hive is "GET /hives/3 answers 200". Someone changes the 404 for a missing hive into a 200
with `null`. Does your test fail?
:::
- [ ] Yes
- [x] No: hive 3 exists, so that test never reaches the changed lines
- [ ] It does not run
:::explain
A test only guards what it exercises. Bugs hide in the less travelled paths (errors, edges, the cases nobody demos), so
those need their own tests.
:::
:::

:::step{type=task task=test_routes title="Your turn: tests for reading hives" file="17-testing/test/hives.test.js" line="14-17"}
Add three tests to `test/hives.test.js`:

- `GET /hives/3` answers 200, with the name `MR-03` and the status `weak`;
- `GET /hives/99` answers 404 with `{"error":"hive not found"}`;
- `GET /hives?status=weak` answers exactly `MR-03` and `TL-02`, in that order.

Step by step:

1. Delete the TODO and copy the shape of the health test three times, with new names and requests.
2. For the list: `assert.deepEqual(res.body.map((h) => h.name), ["MR-03", "TL-02"]);` checks the names and their
   order in one line.
3. Run `npm test`. All four should pass.
4. Now prove your tests work: change the 404 in `routes/hives.js` into `return res.json(null);`, run `npm test`, and
   read the failure, then put it back:

```text
✖ GET /hives/:id answers 404 for a hive that does not exist (3.535596ms)
  AssertionError [ERR_ASSERTION]: Expected values to be strictly equal:

  200 !== 404

      at TestContext.<anonymous> (/workspace/17-testing/test/hives.test.js:23:10)
```

The failure names the test, the two values (got 200, expected 404) and the line of the `assert`. That is what makes a
red test quick to act on.

Check runs your file against a correct Hivelog (it must pass) and against two copies with a bug planted: a missing hive
answering 200, and the status filter ignored. Your tests must fail on both.

The usual slip: **a test of the happy path only**, such as GET /hives/3 alone: Check says your tests still pass when a
missing hive answers 200.

Press **Check**.
:::

:::step{type=history title="Tests that run themselves"}
:::before{title="Testing by hand, before each release"}
For decades, testing meant people following written scripts before a release: click here, type this, compare the
screen with the document. It was slow, so it was rare, and bugs piled up between releases.
:::

Kent Beck's **SUnit** (for Smalltalk, 1994) and **JUnit** (with Erich Gamma, 1997) made automated tests ordinary: tests
are code, they run in seconds, and they run all the time. JavaScript followed: **Mocha** (2011) and **supertest**
(2012), both by TJ Holowaychuk, who also wrote Express, and **Jest** (Facebook, 2014). In 2022 Node 18 added its own
test runner, `node:test`, and in 2023 Node 20 made it stable, so a Node project can test with nothing to install but
supertest.

:::solved
**Change without fear.** A suite of fast tests turns "I hope nothing broke" into "every test passes", in under a second,
on every change. Build servers run them on every push (chapter 20), so a broken change is caught before it ships.
:::
:::

:::step{type=task task=test_errors title="Your turn: tests for the rules" file="17-testing/test/auth.test.js" line="13-16"}
Add three tests to `test/auth.test.js`, which already tests that a POST without a token is 401:

- `POST /hives` as a keeper (`authAs("keeper")`) answers 201; name the hive `MR-05`;
- the same with `frames: 12` answers 400;
- `DELETE /hives/1` as a keeper answers 403.

Step by step:

1. `.set(authAs("keeper"))` adds the header to a supertest request:
   `await request(app).post("/hives").set(authAs("keeper")).send({ name: "MR-05", apiaryId: 1 })`.
   `.send(object)` sends it as a JSON body with the right `Content-Type`.
2. Write the three tests, each with its own clear name and `assert.equal(res.status, ...)`.
3. `npm test`: every test in both files should pass.

Check plants two bugs this time: `requireRole` letting everyone through (a keeper may delete), and the schema accepting
more than 10 frames. Each must make at least one of your tests fail.

The usual slip: **forgetting `.set(authAs("keeper"))`** in the 201 test. The POST then gets 401 on a correct Hivelog,
your test fails before any bug is planted, and Check says `Your tests in test/auth.test.js fail on a correct Hivelog`.
Run `npm test` first and read the failure: it names the test and the two status codes.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Check plant bugs instead of just running your tests on the correct code?
:::
- [ ] To make the lab harder
- [x] A test that passes on correct code proves little; a test that also fails on broken code proves it guards something
- [ ] Because the correct code has bugs
:::explain
This is called **mutation testing**: change the program a little and see whether the tests notice. An empty test file
passes on any code.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why do the tests use their own database, hivelog_test?
:::
- [x] So they never change your data, and always start from the same known records
- [ ] Postgres requires it
- [ ] It is faster
:::explain
Repeatable tests need a known starting point. A test that depends on whatever is in your database passes today and
fails tomorrow for no visible reason.
:::
:::

:::step{type=deep-dive title="Go deeper: what else to test, and how"}
**The test pyramid.** Many fast **unit tests** of single functions (zod schemas, `csvValue`, `verifyPassword`), fewer
**integration tests** like this chapter's (the app with a real database), and a handful of **end-to-end tests** that
drive a real browser (LabBox's own suite uses Playwright).

**Coverage.** `node --test --experimental-test-coverage` reports which lines your tests ran. Low coverage shows untested
code; high coverage does not prove the asserts are good, which is why mutation testing exists.

**Testing time and randomness.** Code that reads the clock or random numbers is hard to test; pass them in as
parameters, or use `node:test`'s `mock.timers` to move time forward in a test (useful for token expiry).

**Watch mode.** `node --test --watch` reruns the tests on every save, like `npm run dev` for the server.
:::

:::step{type=recap}
You can now:

- write tests with `node:test` and `node:assert/strict`, and call the app with supertest, without a port;
- give tests a database of their own, reset before each file, and run files one at a time;
- test the paths that matter: errors, edges and rules, not only the happy path;
- read a failing test, and judge tests by whether they catch a planted bug.

Next, chapter 18: configuration and logging, ready for a real server.
:::
