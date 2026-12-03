:::step{type=story title="A one-line change"}
A colleague is tidying `IncidentTools.java`. The annotations on `rollback_deploy` look long and different from the
others, so they copy the line from `search_incidents`:

```java
annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
```

It compiles. Opsdesk starts. Every tool still works; `curl` shows nothing wrong. And the on-call assistant from chapter
15, which keeps only read-only tools, now hands `rollback_deploy` to its model, which can roll back production when an
engineer asks it to. Nobody notices until the day it happens.

Labels, schemas, error messages and refusals are Opsdesk's **contract** with every client. Chapter after chapter, the
checks behind the Check button have been testing that contract for you. In a real team there is no Check button: the
team writes those tests, runs them on every change, and a change that breaks the contract never ships.

:::mission
Write your own tests for Opsdesk's contract, over MCP, with the Java SDK's client; then make sure they catch the
colleague's one-line change.
:::
:::

:::step{type=history title="Load it before anyone crosses"}
When a railway bridge was finished in the nineteenth century, it was not opened on the engineers' calculations alone.
It was **load tested**: several locomotives were driven onto it together, heavier than any train it would carry, while
surveyors measured how far the girders bent. If it held, the line opened.

:::photo{src="/lesson-images/mcp-servers/bridge-load-test-1883.webp" alt="An iron truss railway bridge on stone piers across a river, with several steam locomotives standing on it and people watching from the deck" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Umgeni_River_Bridge_Load_Test.jpg"}
The railway bridge over the Umgeni River, near Durban in South Africa, load tested with four locomotives on 28 November 1883. The test did not prove the calculations; it showed the bridge as built carried the load.
:::

Tests over MCP are the same idea: they do not read your code, they lean on the server exactly as clients will, and see
whether it holds.
:::

:::step{type=concept title="Testing a server the way clients see it" file="16-testing/src/test/java/com/opsdesk/OpsdeskMcpTest.java" line="20-51"}
There are three ways to test an MCP server, and they find different mistakes:

| Way | What it tests | Misses |
|---|---|---|
| unit tests of a tool method (`new IncidentTools(...).searchIncidents(...)`) | the Java logic | names, schemas, annotations, Spring AI's conversion, validation |
| **tests over MCP** with a real client | what a client actually receives | nothing a client can see |
| a person with an inspector (the MCP Inspector, `host.sh`, `curl`) | anything they think of trying | everything they forget next time |

The colleague's change is invisible to the first kind: the method is unchanged. Only the second kind sees it, because it
asks Opsdesk for `tools/list`, like a client.

`OpsdeskMcpTest.java` is set up for that. `@SpringBootTest(webEnvironment = RANDOM_PORT)` starts the whole of Opsdesk on
a free port; `connect()` makes an `McpSyncClient` with the streamable HTTP transport (the same client the checks have
used since chapter 1) and runs `initialize`; `disconnect()` closes it. The first test is written:

```java
@Test
void searchFindsEveryOpenCheckoutIncident() {
    var r = client.callTool(new McpSchema.CallToolRequest("search_incidents", Map.of("service", "CHECKOUT")));

    assertThat(r.isError()).isFalse();
    assertThat(text(r)).contains("INC-2041", "INC-2043").doesNotContain("INC-2030");
}
```

Three parts, as in every good test: do one thing, check the outcome, check something that must **not** be there (a
resolved incident).

Check yourself: why does the test client pass `"CHECKOUT"` and not `Service.CHECKOUT`? (It talks to Opsdesk as JSON over
HTTP, like any client: it only knows what the input schema says.)
:::

:::step{type=task task=own_tests title="Your turn: Opsdesk's contract in tests" file="16-testing/src/test/java/com/opsdesk/OpsdeskMcpTest.java" line="53-59"}
Add three tests to `OpsdeskMcpTest`:

1. **Labels.** From `client.listTools().tools()`, find `rollback_deploy` and `search_incidents`. Assert that
   rollback's `annotations().destructiveHint()` is true and its `readOnlyHint()` false, and that search's `readOnlyHint()`
   is true.
2. **A refused rollback.** This client declares no elicitation, so `rollback_deploy` for `SEARCH` must return `isError`
   and change nothing. Assert both; for "nothing", add a `@Autowired DeployStore deploys` parameter to the test method
   (JUnit and Spring fill it in) and assert `deploys.current("search")` is still `v151`.
3. **A refused path.** `runbook_file` with `../pom.xml` returns `isError`, and its text does not contain `<project`.

Give each assertion a sentence with AssertJ's `as(...)`, like
`assertThat(rollback.annotations().destructiveHint()).as("rollback_deploy is labelled destructive").isTrue()`. You will
see why in a minute.

Run them:

```bash run
cd /workspace/16-testing && mvn -q -o test
```

Silence means success with `-q`. Captured in this lab with the finished tests, from the test report: 4 tests, 0
failures, the whole run (Opsdesk started once, all four tests) 5.5 seconds. Press **Check**. It runs your tests on the
correct Opsdesk.
:::

:::step{type=concept title="A test is only as good as the bug it catches"}
A test that cannot fail is decoration. The way to know your tests are worth something is to break the code on purpose
and watch them fail. Large projects automate this as **mutation testing** (tools such as PIT change your code in small
ways and report every change no test noticed).

Here we plant one change by hand: the colleague's. Captured in this lab, the finished tests run against it, first
without `as(...)` descriptions:

```text
[ERROR] com.opsdesk.OpsdeskMcpTest.writeToolsAreLabelledHonestly -- Time elapsed: 0.035 s <<< FAILURE!
org.opentest4j.AssertionFailedError:

Expecting value to be true but was false
```

Caught, but "true but was false" tells the person on call nothing. The same failure with descriptions:

```text
[rollback_deploy is labelled destructive]
Expecting value to be true but was false
	at com.opsdesk.OpsdeskMcpTest.writeToolsAreLabelledHonestly(OpsdeskMcpTest.java:59)
```

Now the failure says what promise was broken. That sentence is often all a tired reviewer reads.

Check yourself: your tests all pass. Is Opsdesk correct? (It keeps every promise your tests check. Other promises can
still break; that is why each new bug found in production should become a new test.)
:::

:::step{type=task task=bug_caught title="Your turn: catch the one-line change" file="16-testing/src/main/java/com/opsdesk/IncidentTools.java" line="164-166"}
Nothing new to write if your label test is right. The check now does what the story did: it copies a version of
`IncidentTools.java` with the colleague's change over yours, and runs **your** tests again. At least one must fail.

If you want to see it yourself first, make the change in your own `IncidentTools.java` (the `rollback_deploy`
annotations line), run `mvn -q -o test`, read the failure, and put the line back.

Press **Check**. It runs your tests twice: on the correct code (they must pass), then with the change planted (one must
fail).
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which test would catch the colleague's change?
:::
- [ ] A unit test that calls `incidentTools.rollbackDeploy(...)` directly
- [x] A test that reads `rollback_deploy` from `tools/list` and checks its annotations
- [ ] A test that `rollback_deploy` rolls back when confirmed
:::explain
The method did not change, so calling it directly and confirming a rollback both still pass. Only the label changed, and
labels are only visible over MCP, in `tools/list`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your rollback test runs after another test that rolled back search. What goes wrong?
:::
- [ ] Nothing: each test gets a fresh Opsdesk
- [x] The tests share one Spring context, so search is already on v150 and your assertion fails for the wrong reason
- [ ] JUnit runs tests in the order written, so it cannot happen
:::explain
Spring reuses one application context for all tests in a class (and across classes with the same configuration), and
JUnit does not promise an order. Tests that change state must start from a known state, or use services nobody else
touches, as the check does with storefront and search.
:::
:::

:::step{type=deep-dive title="Go deeper: testing MCP servers"}
- **Test the schema too.** Assert on `tool.inputSchema()` (required fields, enum values) and on `outputSchema` for
  structured tools: a renamed record field breaks clients just like a renamed tool.
- **Clients with abilities.** To test elicitation (chapter 12), build the test client with `.capabilities(...)` and an
  `.elicitation(request -> ...)` handler that answers like a person; the checks of chapter 12 do exactly that.
- **stdio.** Test the stdio profile by starting the jar as a process, as chapter 14's check does; a single stray log
  line is a failed test.
- **The MCP Inspector** (`npx @modelcontextprotocol/inspector`) is the official tool for exploring a server by hand. It
  is good for looking around, not for catching regressions: it remembers nothing between runs.
- **Run tests on every change.** In CI, `mvn test` before every merge; chapter 28 adds the server's packaging.
- **Spec and docs:** MCP Java SDK, "Client" and "Testing"; Spring Boot reference, "Testing Spring Boot Applications";
  AssertJ, "Describing assertions".
:::

:::step{type=recap}
You can now:

- test an MCP server over MCP, with the Java SDK's `McpSyncClient` against a real port;
- pin a server's contract: labels, results, refusals and safe paths;
- tell what unit tests, MCP tests and manual inspection each catch;
- make failures readable with `as(...)`, and prove your tests by planting a bug.

That ends Part 3. Next, Part 4, chapter 17: the 2026-07-28 protocol, with no sessions, and Opsdesk on it.
:::
