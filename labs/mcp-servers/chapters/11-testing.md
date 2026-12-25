:::step{type=story title="A one-line change"}
A colleague is tidying `IncidentTools.java`. The annotations on `rollback_deploy` look long and different from the
others, so they copy the line from `search_incidents`:

```java
annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
```

It compiles. Opsdesk starts. Every tool answers as before. But the line is a label, and the on-call assistant from chapter 10
decides by that label. We made the change in this lab and started the assistant again: it now offered its model 11 tools
instead of 10, and `rollback_deploy` was one of them. We asked it four times to roll search back, and four times the model
called the tool. Opsdesk still asked its question (chapter 7), and the code of the button said no, because nobody had clicked
(chapter 10). The assistant's last answer:

```text
SEARCH was not rolled back; the engineer declined. It’s still running v151. An engineer must approve and perform the rollback.
```

(No engineer did anything: "declined" is what the button's code had sent.) Production had three locks, the label, the question
and the button. The first one was gone, and no compiler, log line or error said so.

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

:::step{type=concept title="Testing a server the way clients see it" file="11-testing/src/test/java/com/opsdesk/OpsdeskMcpTest.java" line="20-51"}
There are three ways to test an MCP server, and they find different mistakes:

| Way | What it tests | Misses |
|---|---|---|
| unit tests of a tool method (`new IncidentTools(...).searchIncidents(...)`) | the Java logic | names, schemas, annotations, Spring AI's conversion, validation |
| **tests over MCP** with a real client | what a client actually receives | whatever you do not ask about |
| a person with an inspector (the MCP Inspector, `host.sh`, `curl`) | anything they think of trying | everything they forget next time |

The colleague's change is invisible to the first kind: the method is unchanged. The second kind can see it, because it
asks Opsdesk for `tools/list`, like a client, and it asks again on every run.

`OpsdeskMcpTest.java` is set up for that:

- `@SpringBootTest(webEnvironment = RANDOM_PORT)` starts the whole of Opsdesk on a free port, once for the class. It does not
  need port 8080, so an Opsdesk that still runs in another tab does not disturb it.
- `connect()` runs before each test (`@BeforeEach`). It makes an `McpSyncClient`, the MCP client of the Java SDK, which the
  checks of this course use too, and runs `initialize`. `disconnect()` closes it after each test (`@AfterEach`).
- `text(r)` is a small helper: all the text of a tool result, joined.

The first test is written. `assertThat(...)` comes from AssertJ, a library for checks that read like a sentence:

```java
@Test
void searchFindsEveryOpenCheckoutIncident() {
    var r = client.callTool(new McpSchema.CallToolRequest("search_incidents", Map.of("service", "CHECKOUT")));

    assertThat(r.isError()).isFalse();
    assertThat(text(r)).contains("INC-2041", "INC-2043").doesNotContain("INC-2030");
}
```

Three parts, as in every good test: do one thing, check the outcome, check something that must **not** be there (a
resolved incident). Run it:

```bash run
cd /workspace/11-testing && mvn -q -o test
cat target/surefire-reports/*.txt
```

```text
-------------------------------------------------------------------------------
Test set: com.opsdesk.OpsdeskMcpTest
-------------------------------------------------------------------------------
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 7.263 s -- in com.opsdesk.OpsdeskMcpTest
```

A lot scrolls by before that: the `INFO` lines are Opsdesk's own log (it really starts), and the warnings about Mockito and a
Java agent come from a test library and mean nothing here. Maven itself says nothing when all tests pass (`-q` is for
quiet); a failed test brings lines that begin with `[ERROR]`. The report that `cat` prints is the short answer: how many
tests ran, how many failed.

**Asking about a label.** This is how another label of Opsdesk is tested, the one that says `acknowledge_incident` may be
repeated without harm (chapter 4):

```java
@Test
void acknowledgingIsLabelledSafeToRepeat() {
    var tool = client.listTools().tools().stream()
            .filter(t -> t.name().equals("acknowledge_incident")).findFirst().orElseThrow();

    assertThat(tool.annotations().idempotentHint()).as("acknowledge_incident is safe to repeat").isTrue();
}
```

`as(...)` gives the check a sentence of its own. It appears in the message when the check fails, and you will see in a minute
what that is worth.

**Looking behind the answer.** A server can say "nothing was changed" and be wrong. A test in the same project can look into
the store itself: a test method may have parameters, and with `@Autowired` Spring hands it the store that the running
Opsdesk uses. (One more import: `org.springframework.beans.factory.annotation.Autowired`.)

```java
@Test
void aResolvedIncidentStaysResolved(@Autowired IncidentStore incidents) {
    var r = client.callTool(new McpSchema.CallToolRequest("acknowledge_incident",
            Map.of("id", "INC-2030", "engineer", "meera")));

    assertThat(r.isError()).isTrue();
    assertThat(incidents.find("INC-2030").orElseThrow().status()).isEqualTo("RESOLVED");
}
```

The first check reads what Opsdesk says, the second what Opsdesk did. Both must be right.

Check yourself: why does the test client pass `"CHECKOUT"` and not `Service.CHECKOUT`? (It talks to Opsdesk as JSON over
HTTP, like any client: it only knows what the input schema says.)
:::

:::step{type=task task=own_tests title="Your turn: Opsdesk's contract in tests" file="11-testing/src/test/java/com/opsdesk/OpsdeskMcpTest.java" line="53-59"}
Add three tests to `OpsdeskMcpTest`, one for each promise. The `// TODO` lines show where.

| Promise | What your test does | What must hold |
|---|---|---|
| **The labels are honest** | asks for the list of tools | `rollback_deploy` is labelled destructive, and not read-only; `search_incidents` is labelled read-only |
| **No rollback without a yes** | calls `rollback_deploy` for `SEARCH`, with a `reason`; this client has declared no elicitation, so Opsdesk cannot ask anybody | the result is an error, and search still runs `v151` |
| **The runbook folder is a fence** | asks `runbook_file` for the `name` `../pom.xml`, a file that exists just outside the folder | the result is an error, and its text contains nothing of that file (every pom has the text `<project`) |

For the second promise, do not only believe the answer. `DeployStore` knows what runs: `current("search")` gives the version.
Give your label checks a sentence with `as(...)`. And finish every check: `assertThat(r.isError());` with nothing behind it
compiles, runs and checks nothing.

Run them:

```bash run
cd /workspace/11-testing && mvn -q -o test
cat target/surefire-reports/*.txt
```

Captured in this lab with the finished tests:

```text
-------------------------------------------------------------------------------
Test set: com.opsdesk.OpsdeskMcpTest
-------------------------------------------------------------------------------
Tests run: 4, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 5.500 s -- in com.opsdesk.OpsdeskMcpTest
```

Four tests in 5.5 seconds, and most of that is Opsdesk starting. Press **Check**. It runs your tests on the correct Opsdesk,
where all must pass. Then it runs them on a broken one. That Opsdesk says "Nothing was changed" and rolls search back all the
same. And it answers `../pom.xml` with an error, and puts the text of the file into it. Last, it runs them on an Opsdesk
that refuses both, but with a normal result and not with an error, and that labels `search_incidents` as a tool that changes
things. Your tests must notice each of these faults. This takes about a minute.
:::

:::step{type=concept title="A test is only as good as the bug it catches"}
A test that cannot fail is decoration. The way to know your tests are worth something is to break the code on purpose
and watch them fail. Large projects automate this as **mutation testing** (tools such as PIT change your code in small
ways and report every change no test noticed).

That is what Check just did with your second and third test, and with the label of `search_incidents` in your first one. The
labels of `rollback_deploy` come now: we plant the colleague's change.
Captured in this lab, the finished tests run against it, first without `as(...)` descriptions:

```text
[ERROR] com.opsdesk.OpsdeskMcpTest.writeToolsAreLabelledHonestly -- Time elapsed: 0.443 s <<< FAILURE!
org.opentest4j.AssertionFailedError: 

Expecting value to be true but was false
```

Caught, but "true but was false" tells the person on call nothing. The same failure with descriptions:

```text
[ERROR] com.opsdesk.OpsdeskMcpTest.writeToolsAreLabelledHonestly -- Time elapsed: 0.077 s <<< FAILURE!
org.opentest4j.AssertionFailedError: 
[rollback_deploy is labelled destructive] 
Expecting value to be true but was false
	at com.opsdesk.OpsdeskMcpTest.writeToolsAreLabelledHonestly(OpsdeskMcpTest.java:60)
```

Now the failure says which promise was broken, and the last line says where the check stands. That sentence is often all a
tired reviewer reads.

Check yourself: your tests all pass. Is Opsdesk correct? (It keeps every promise your tests check. Other promises can
still break; that is why each new bug found in production should become a new test.)
:::

:::step{type=task task=bug_caught title="Your turn: catch the one-line change" file="11-testing/src/main/java/com/opsdesk/IncidentTools.java" line="165-167"}
Nothing new to write if your label test is right. See it fail first. These lines keep a copy of `IncidentTools.java`, turn
the two labels of `rollback_deploy` around as the colleague did (`sed` replaces text in a file), run your tests, and put the
copy back:

```bash run
cd /workspace/11-testing && cp src/main/java/com/opsdesk/IncidentTools.java /tmp/IncidentTools.java
sed -i '/name = "rollback_deploy"/,/description/ s/readOnlyHint = false, destructiveHint = true/readOnlyHint = true, destructiveHint = false/' src/main/java/com/opsdesk/IncidentTools.java
mvn -q -o test
cp /tmp/IncidentTools.java src/main/java/com/opsdesk/IncidentTools.java
```

Look for `<<< FAILURE!`. It stands in two lines: the first counts the tests, the second has the name of your test, with your
sentence right below. If all tests pass, your label test asks the wrong question. After the last line your
`IncidentTools.java` is the correct one again.

Press **Check**. It does the same with its own copy: your tests on the correct code (they must pass), then with the change
planted (at least one must fail).
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which test would catch the colleague's change?
:::
- [ ] A unit test that calls `rollbackDeploy(...)` directly
- [x] A test that reads the tool's annotations from `tools/list`
- [ ] A test over MCP in which the engineer confirms and search really goes back a version
:::explain
The method did not change, so calling it directly and confirming a rollback both still pass. Only the label changed, and
labels are only visible over MCP, in `tools/list`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your rollback test runs after another test that rolled back search. What goes wrong?
:::
- [x] Search is already on v150, so your check fails although Opsdesk works as it should
- [ ] Nothing: Spring starts a fresh Opsdesk, with fresh stores, for each test method
- [ ] Nothing: JUnit runs the tests in the order in which they stand in the file
:::explain
Spring keeps one running application for all tests of a class (and shares it with other classes that have the same
configuration), so a version rolled back in one test stays rolled back in the next. And JUnit's order is always the same, but
it is not the order in the file. A test that changes state must put it back, or use a service that no other test touches.
:::
:::

:::step{type=deep-dive title="Go deeper: testing MCP servers"}
- **Test the schema too.** Assert on `tool.inputSchema()` (required fields, enum values) and on `outputSchema` for
  structured tools: a renamed record field breaks clients just like a renamed tool.
- **Clients with abilities.** To test elicitation (chapter 7), build the test client with `.capabilities(...)` and an
  `.elicitation(request -> ...)` handler that answers like a person; the checks of chapter 7 do exactly that.
- **stdio.** Test the stdio profile by starting the jar as a process, as chapter 9's check does; a single stray log
  line is a failed test.
- **The MCP Inspector** (chapter 9) is good for looking around, not for noticing what changed since yesterday. Its
  command-line mode ends with an exit code, 5 when a tool answers with an error, so a build can call one tool after a release
  and stop when it fails.
- **Run tests on every change.** Most teams let a build server run `mvn test` before a change may be merged (this is called
  CI, continuous integration), so nobody can forget it.
- **Docs:** MCP Java SDK, "MCP Client"; Spring Boot reference, "Testing Spring Boot Applications"; AssertJ, the method
  `as(...)`.
:::

:::step{type=recap}
You can now:

- test an MCP server over MCP, with the Java SDK's `McpSyncClient` against a real port;
- write down a server's contract as tests: labels, results, refusals and safe paths;
- check what a server did, not only what it says it did;
- tell what unit tests, MCP tests and manual inspection each catch;
- make failures readable with `as(...)`, and prove your tests by planting a bug.

That ends Part 3. Next, Part 4, chapter 12: the 2026-07-28 protocol, with no sessions, and Opsdesk on it.
:::
