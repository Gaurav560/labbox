:::step{type=story title="Yesterday, according to a computer"}
An engineer asks her assistant: "what incidents were opened yesterday?". The model calls Opsdesk's new tool
`incidents_between` with `from` set to `"yesterday"`, because that is what she said. Java's date parser has no idea what
yesterday is. The model gets back an error, and then one of two things happens.

If the error says `Text 'yesterday' could not be parsed at index 0`, the model learns almost nothing. It may try another
word, or apologise and give up, and the engineer opens the incident desk herself.

If the error says "from must be a date written like 2026-12-03. You sent "yesterday". Today is 2026-12-04", the model
has everything it needs: the format, its mistake, and the date to count back from. Its next call is
`from: "2026-12-03"`, and the engineer never sees that anything went wrong.

That is the whole idea of this chapter. An error is a message to a model, and a good one lets it fix the call by itself.

:::mission
Turn `incidents_between`'s bad dates into clear tool errors with the format and today's date; then make `get_incident`
answer an unknown id with the closest real ids.
:::
:::

:::step{type=concept title="Two kinds of failure" file="03-tool-errors/src/main/java/com/opsdesk/Results.java" line="1-24"}
MCP separates two kinds of failure, and the difference decides who can fix it:

| Kind | Sent as | Example | Who reads it |
|---|---|---|---|
| **protocol error** | a JSON-RPC `error` (chapter 1) | an unknown tool, a malformed request | the client program |
| **tool error** | a normal result with `isError: true` and text | a bad date, an unknown incident | the **model** |

A protocol error usually stops at the client: the model may never see it. A tool error goes back to the model like any
result, so the model can read it and try again. The 2025-11-25 specification made this explicit: when a tool's
**input** is wrong (a bad date, a value out of range), the server should answer with a tool error, not a protocol error,
precisely so that the model can correct itself.

Open `Results.java`. It builds the two endings of a call: `Results.ok(text)` and `Results.error(text)`, a
`CallToolResult` with `isError` set. A tool method that returns `CallToolResult` decides for itself which one it is.

Why not just throw an exception? Spring AI does turn an exception into a tool error, but with a catch. In this chapter's
Opsdesk, `incidents_between` still lets `LocalDate.parse` throw, so you can see what a model gets then. Stop the Opsdesk
of chapter 2 with **Ctrl+C** in the first tab, and start this chapter's Opsdesk there:

```bash run
cd /workspace/03-tool-errors && mvn -q -o spring-boot:run
```

(If the old one keeps running, the new one ends with `Port 8080 was already in use`, and your commands still reach the old
one.) In the second tab, send the word the engineer used:

```bash run
cd /workspace/03-tool-errors && bash wire.sh incidents_between '{"from":"yesterday","to":"2026-12-03"}'
```

```text
Text 'yesterday' could not be parsed at index 0
Text 'yesterday' could not be parsed at index 0
```

The message arrives **twice**, and it is Java's message, written for a Java programmer. Spring AI 2.1 repeats the message
of a thrown exception. That was reported as a bug in September 2026 (GitHub issue 6948), and it is still open in December.
Returning `Results.error(...)` gives you one message, in your words.

Check yourself: a tool gets `"payments"` where only `PAYMENTS_API` is allowed. Is that a protocol error or a tool error?
(A tool error: the input is wrong, and the model can fix it. Spring AI's schema check from chapter 2 already answers
this way.)
:::

:::step{type=concept title="What a good error says"}
A model that receives an error can only use what is written in it. Four things make an error fixable:

| Part | Example |
|---|---|
| **which argument** | "from must be ..." |
| **what was sent** | "You sent "yesterday"." |
| **what is expected, with an example** | "a date written like 2026-12-03 (year-month-day)" |
| **the context to correct it** | "Today is 2026-12-04 in Bengaluru." |

The last row is the one people forget. "Yesterday" is a perfectly good word; the model just needs today's date to turn
it into one. Opsdesk's `TODAY` supplies it, in Kaveri Cloud's time zone.

Two things an error must **not** contain: a stack trace, and anything private. The model passes errors on to the person,
and sometimes into logs and other tools.
:::

:::step{type=example title="Worked example: an error that teaches"}
Only to read; it is not in your project. A tool that pages a team, which checks its input and says what is valid:

```java
@McpTool(name = "page_team", title = "Page a team", description = "Sends a page to a team's on-call phone.")
public CallToolResult pageTeam(@McpToolParam(description = "The team: payments, growth or platform") String team) {
    if (!team.equals("payments") && !team.equals("growth") && !team.equals("platform")) {
        return Results.error("There is no team \"" + team + "\". Teams are payments, growth and platform.");
    }
    return Results.ok("Paged the " + team + " team.");
}
```

We added it to a copy of Opsdesk. Captured in this lab, the full results of a wrong call and a right one:

```text
{"content":[{"type":"text","text":"There is no team \"billing\". Teams are payments, growth and platform."}],"isError":true}
{"content":[{"type":"text","text":"Paged the payments team."}],"isError":false}
```

1. Both are normal results; only `isError` differs. The model sees the first and tries again with a real team.
2. The error names what was sent and lists what is valid, in one sentence.
3. Nothing was thrown, so the message arrives once.

Your tool has one more difficulty: the method that reads a date throws by itself when the text is not a date. Then a small
helper is useful, which catches the exception and gives back `null` instead. This one does it for numbers:

```java
private static Integer number(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException e) {
        return null;
    }
}
```

`number("42")` gives 42, and `number("forty-two")` gives `null`. The caller sees the `null` and decides what to answer.
:::

:::step{type=task task=helpful_errors title="Your turn: dates a model can correct" file="03-tool-errors/src/main/java/com/opsdesk/IncidentTools.java" line="78-88"}
`incidents_between` (line 83) lists every incident opened between two days. `LocalDate.parse(text)` reads a date like
2026-12-03 and throws a `DateTimeParseException` for anything else. Make three failures helpful. Each of them comes back
once, as an error in your own words:

1. A `from` that is not a date. The error names the argument, quotes what was sent, shows the format with an example
   (`2026-12-03`), and gives today's date (`TODAY.get()`).
2. A `to` that is not a date. The same four things, and it names `to`, not `from`.
3. A `from` that is later than `to`. The error says so, and shows both dates.

A correct pair of dates must still give the list of incidents. Stop Opsdesk with **Ctrl+C** in the first tab, and start it
again:

```bash run
cd /workspace/03-tool-errors && mvn -q -o spring-boot:run
```

Then try all four cases in the second tab:

```bash run
cd /workspace/03-tool-errors
bash wire.sh incidents_between '{"from":"yesterday","to":"2026-12-03"}'
bash wire.sh incidents_between '{"from":"2026-12-01","to":"03/12/2026"}'
bash wire.sh incidents_between '{"from":"2026-12-03","to":"2026-12-01"}'
bash wire.sh incidents_between '{"from":"2026-12-01","to":"2026-12-03"}'
```

Captured in this lab with the finished code ("Today" is the day we ran it):

```text
from must be a date written like 2026-12-03 (year-month-day). You sent "yesterday". Today is 2026-12-24 in Bengaluru.
to must be a date written like 2026-12-03 (year-month-day). You sent "03/12/2026". Today is 2026-12-24 in Bengaluru.
from (2026-12-03) is after to (2026-12-01). Swap them: from is the first day.
INC-2030 SEV3 resolved: Order SMS delayed by up to 20 minutes (team platform, since 2026-12-01T18:22)
INC-2036 SEV2 resolved: Shop pages slow in the evening rush (team platform, since 2026-12-02T19:48)
INC-2038 SEV1 open: Settlement batch stuck since 02:00 (team payments, since 2026-12-03T02:07)
INC-2041 SEV2 open: Card payments time out for some shops (team payments, since 2026-12-03T09:12)
INC-2043 SEV3 acknowledged: Coupon codes rejected on the mobile app (team growth, since 2026-12-03T10:40)
INC-2044 SEV4 open: Search shows yesterday's prices for some products (team growth, since 2026-12-03T11:05)
```

Press **Check**. It sends a word, a date in another format and a reversed range, and reads each error as a model would. Then it
asks for one single day, with the same date as `from` and `to`: that is a good range.
:::

:::step{type=concept title="Did you mean...?" file="03-tool-errors/src/main/java/com/opsdesk/IncidentTools.java" line="47-66"}
`get_incident` has the other common failure: an id that does not exist. For now it answers `No incident INC-2042.`, as a
normal result, not an error. The model is told that nothing is wrong, and nothing about what to do next.

Incident ids are typed by people and copied by models; one digit off is the usual mistake. So the most useful thing an
error can do is offer the nearest real ids, the way a search engine says "did you mean". `closest(id)` (line 54) is
written for you: it compares the numbers in the ids and returns the three nearest.

Library card catalogues did this for a century. Look up a heading that is not used, and a "see" card sends you to the
one that is.

:::photo{src="/lesson-images/mcp-servers/card-catalogue-1961.webp" alt="A large library room with rows of wooden card catalogue cabinets and readers searching the drawers" credit="Fritz Cohen" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Catalogue_National_Library_Jerusalem1961.jpg"}
The catalogue room of the National Library in Jerusalem, 1961. A reader who looked under the wrong heading found a card pointing to the right one. An error with close matches does the same for a model.
:::
:::

:::step{type=task task=close_matches title="Your turn: close matches for an unknown id" file="03-tool-errors/src/main/java/com/opsdesk/IncidentTools.java" line="47-51"}
Let `get_incident` (line 49) tell a real id from an unknown one. So its method can no longer return a `String`: it must
return a result that is either a success or an error.

1. A real id is a success, with the same details as before.
2. An unknown id is an error. It names the id that was sent, shows what an id looks like (`INC-2041`), and lists the
   closest real ids.

`store.find(id)` gives you an `Optional`, the box from chapter 2: `isPresent()` says whether an incident is in it, and
`get()` takes it out.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/03-tool-errors && mvn -q -o spring-boot:run
```

Then, in the second tab:

```bash run
cd /workspace/03-tool-errors
bash wire.sh get_incident '{"id":"INC-2042"}'
bash wire.sh get_incident '{"id":"2038"}'
```

Captured in this lab with the finished code:

```text
No incident INC-2042. Incident ids look like INC-2041. The closest are: INC-2041, INC-2043, INC-2044.
No incident 2038. Incident ids look like INC-2041. The closest are: INC-2038, INC-2036, INC-2041.
```

The second line is the case that matters most: someone typed the number without its prefix, and the right incident is
first in the list. Press **Check**. It asks for INC-2042 and INC-2031, for a bare "2038", and for a real id.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why return a bad date as a tool error (`isError: true`) instead of a JSON-RPC protocol error?
:::
- [ ] A protocol error ends the session, so the client has to say hello again
- [ ] A protocol error has a number but no text, so nobody could read it
- [x] The model gets to read a tool error, so it can correct the date and call again
:::explain
Protocol errors are for the client program and may never reach the model. Input mistakes are the model's to fix, so the
specification asks for them as tool errors.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which error helps a model most when it sends `from: "next friday"`?
:::
- [ ] `java.time.format.DateTimeParseException: Text 'next friday' could not be parsed at index 0`
- [x] `from must be a date like 2026-12-03. You sent "next friday". Today is 2026-12-04.`
- [ ] `The request could not be processed. Check your input and try again, or ask the Opsdesk team for help.`
:::explain
It says which argument is wrong, what was sent, what is expected and what today is, so the model can work out the right
date by itself. The exception repeats the bad text, but it names neither the argument nor the format nor the day.
:::
:::

:::step{type=deep-dive title="Go deeper: errors in production"}
- **Errors are part of the interface.** Models see them as often as results. Read your server's errors the way you read
  its descriptions: are they enough to fix the call?
- **Not everything is the model's fault.** When a database is down, say so plainly ("Opsdesk cannot reach its incident
  database right now; try again in a minute") and do not suggest the model change its arguments.
- **No secrets, no stack traces.** Error text flows into chat transcripts and logs. Never include tokens, connection
  strings or internal hostnames.
- **Spring AI's own checks.** Chapter 2's input and output validation already produce tool
  errors; your errors should match their tone.
- **Spec and docs:** MCP specification 2025-11-25, "Tools: Error Handling" (input validation errors as tool execution
  errors); Spring AI reference, "MCP Annotations".
:::

:::step{type=recap}
You can now:

- tell protocol errors from tool errors, and say who reads each;
- return a tool error from Spring AI with `CallToolResult` and `isError`, and know why throwing is worse here;
- write errors with the argument, the value sent, the expected format and the context to fix it;
- answer an unknown id with close matches, so the model's next call can be right.

Next, chapter 4: tools that change things, and labels that tell clients the truth about them.
:::
