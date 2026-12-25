:::step{type=story title="A tool that changes things"}
The planetarium team loves the new tools, and asks for one more: "Can Atlas book seats too? Visitors ask it all the
time." It can. But this tool is different from the others. `openingHours` only **reads**; a booking **changes** the
world: seats disappear, a visitor expects a ticket, someone else is turned away.

Now think about what could go wrong. A visitor asks "Could I book two seats for the 16:00 show, or is it too late?", and
the model takes the question for an order. (We tried it six times, and it wanted to book six times.) A visitor types
"Book 6 seats for Sam, Ravi and everyone". A child presses the button six times. The model should be able to **propose** a
booking, but a person should **decide** it. And the model must never decide **whose** booking it is.

Spring AI 2.1 has a feature for exactly this: **tool call confirmation**. This chapter uses it, together with the
**tool context**, which gives a tool facts the model never sees and cannot change.

Banks have worked this way for centuries: nothing moves until the account holder signs. This cheque for 150 pounds was
signed by the novelist Charles Dickens in 1865; the bank paid only because his signature was on it.

:::photo{src="/lesson-images/spring-ai/cheque.webp" alt="An old handwritten cheque on Coutts and Company, London, dated September 1865, for 150 pounds, signed by Charles Dickens" credit="Wellcome Collection" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File:Dickens;Signed_cheque_for_£150,_payable_to_Frederick_Ouvry._Wellcome_L0008370.jpg"}
A cheque signed by Charles Dickens, 1865.
:::

:::mission
Make Atlas's booking tool wait for the visitor's yes, and book for the right visitor, whoever the model names.
:::
:::

:::step{type=concept title="Propose, then decide"}
With tool call confirmation, the tool-calling loop changes for the tools you mark:

1. The model replies with a tool call, as in chapter 7: "run `bookSeats` with 16:00, 2 seats".
2. Before **anything** of that reply runs, Spring AI checks whether the tool needs confirmation. It does, so the loop
   **pauses**: nothing is booked, and the reply comes back to your application with the calls that wait for a decision.
3. Your application shows the calls to a person and collects their decision: **allow** or **deny**.
4. Your application runs the calls with those decisions (a denied call answers the model with your message instead of
   running), and sends the results back to the model, which writes the final answer.

:::diagram{name="ai-tool-confirmation"}
The booking is proposed and paused. The visitor confirms it, and only then it runs.
:::

Marking a tool takes one attribute. Here it is on a tool of another program, which sends a letter:

```java
@Tool(description = "Send a letter to a member of the museum's club.", requiresConfirmation = true)
public String sendLetter(...) { ... }
```

Spring AI keeps nothing while it waits: the pause is an ordinary response, and the resumption is an ordinary request.
Your application keeps the conversation in the meantime, which also means a pause survives a restart if you store it
somewhere durable. (This chapter's controller keeps pauses in a map in memory, which is fine for a lesson.)

**Check yourself:** with `requiresConfirmation = true`, what has happened to the seats when `/book` returns the pending
call? (Nothing. No part of the model's reply has run yet.)
:::

:::step{type=example title="Worked example: pausing and resuming" file="08-tool-safety/src/main/java/com/atlas/BookingController.java" line="71"}
`BookingController.java` already handles both halves; read it once. After the call, it asks whether anything waits:

```java
ChatResponse reply = chat.prompt()
        .messages(conversation)
        .tools(tools)
        .toolContext(context)
        .call()
        .chatResponse();
List<String> awaiting = ToolCallDecisions.awaitingDecision(reply);
```

`awaitingDecision` returns the **keys** (usually the tool call ids) of the calls waiting for a decision, or an empty
list for an ordinary answer. When something waits, the controller stores the conversation and the reply under a new id,
and returns the pending calls, with their arguments, for a screen to show. This is a real answer of the finished app to
"Please book 2 seats for the 16:00 show on 2026-11-28." (you will start the app in the next step):

```text
{
  "answer": null,
  "pendingId": "dd8d12bd-34c1-475a-a82d-35a77210798f",
  "pending": [
    {
      "key": "call_nHKu1muXGxTAYWh5j2kv45t8",
      "tool": "bookSeats",
      "arguments": "{\"date\":\"2026-11-28\",\"time\":\"16:00\",\"seats\":2}"
    }
  ]
}
```

The second half, `POST /book/{id}/confirm?yes=...`, builds one `ToolCallDecision` per call (`allow(key)` or
`deny(key, message)`), and lets Spring AI's `ToolCallingManager` run them:

```java
ToolExecutionResult result = toolCallingManager.executeToolCalls(p.prompt(), p.reply(), new ToolCallDecisions(decisions));
String answer = chat.prompt()
        .messages(result.conversationHistory())
        .call()
        .content();
```

`conversationHistory()` is the whole conversation with the tool results added; sending it on lets the model write the
final answer. After a yes, it was:

```text
{
  "answer": "Your 2 seats are booked for the 16:00 show on 28 November 2026.",
  "pendingId": null,
  "pending": []
}
```

One more thing in this file: the system prompt says "For you, today is always Thursday 26 November 2026." The bookings of this
chapter are for one fixed Saturday, 2026-11-28, so the prompt fixes the day, too. A real app sends the real date, as in chapter
7. (We also took that line out and asked again, in December. The model proposed a booking for a day that was long over, six
times out of six, without a word about it. Whether a date makes sense is one more thing for your code to check.)
:::

:::step{type=task task=confirm_booking title="Your turn: no booking without a yes" file="08-tool-safety/src/main/java/com/atlas/BookingTools.java" line="18"}
In `08-tool-safety`, the tool `bookSeats` runs the moment the model asks for it. A question is enough, and the seats are gone.
Change that: **nothing may be booked before the visitor has decided.**

- The change belongs to the tool, in `BookingTools.java`. It is the attribute that you saw on the letter tool.
- The controller needs no change. It already handles the pause, the yes and the no.

The usual slip: writing the attribute into `@ToolParam`. That annotation describes one parameter and has no such attribute,
so the code does not compile.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/08-tool-safety && mvn -q -o spring-boot:run
```

Then ask for a booking in Terminal 2:

```bash run
curl -sS -G localhost:8080/book --data-urlencode visitor=ria --data-urlencode "q=Please book 2 seats for the 16:00 show on 2026-11-28." | jq .
```

You should get a `pendingId` and a pending `bookSeats` call, and `"answer": null`: nothing is booked yet. Look at the arguments,
too. The model also sends a `visitorName`, although nobody has told it who is asking. The next task is about that.

Now decide as the visitor. Copy the `pendingId` from your output, and put it in the place of `ID`:

```bash
curl -sS -X POST "localhost:8080/book/ID/confirm?yes=true" | jq .
```

Press **Check**: it tests a no and a yes.
:::

:::step{type=example title="A real mistake: the model invents a reason" file="08-tool-safety/src/main/java/com/atlas/BookingController.java" line="101"}
What does the model tell the visitor after a **no**? It reads the message that `deny(key, message)` sends, and nothing else. The
first version of this chapter sent "The visitor said no. Nothing was booked." That sounds clear. This is what the older model
made of it:

```text
I can't book seats for that date. The show is too far in the future. Please choose another date or time.
```

"Too far in the future" is invented. Nobody said that; the model filled the gap with a plausible story. Today's model does not
invent a date problem, but it still tells the wrong story. We gave it the same message ten times, and all ten answers sounded
as if something had gone wrong. For example:

```text
Sorry, the booking didn’t go through, so no seats were booked. Please try again later.
```

The visitor has just changed their mind, and Atlas asks them to try again.

A deny message is an instruction to the model, so it should say what happened **and** what to say. The message became: "The
visitor chose not to book. Nothing was booked. Say only that, kindly, and offer more help." With it, all six tries were fine:

```text
No seats were booked. Can I help with anything else?
```

Try it: ask for a booking again, and answer with `yes=false` this time. The same lesson as in chapter 2: models follow the words
you give them, and fill the gaps that you leave.
:::

:::step{type=concept title="The tool context: facts the model never sees"}
Look at the parameters of the tool once more:

```java
public String bookSeats(String date, String time, int seats,
                        @ToolParam(description = "the visitor's name") String visitorName) { ... }
```

The **model** fills in `visitorName`. But the model does not know who is asking, so it has to put in something. In your last
answer you can see what. In seven tries of ours it was `"Visitor"` four times and an empty name three times, and the seats
would have belonged to nobody. For "Book 1 seat for my friend Sam" it was `"Sam"`: the visitor's words decide whose booking it
is.

Your application does know who is asking: from the login, the screen, the session.

The **tool context** carries such facts from your application to the tool, **without passing through the model**:

```java
chat.prompt()
    .user(q)
    .tools(clubTools)
    .toolContext(Map.of("memberId", login.memberId()))    // set by the app
    .call();

@Tool(description = "The last day of the visitor's yearly pass.")
public String passEnds(ToolContext context) {
    String memberId = (String) context.getContext().get("memberId");    // read by the tool
    return passes.lastDay(memberId);
}
```

(This is the club's program again, not the code of this chapter.) `getContext()` returns an ordinary `Map` with the facts that
the app put in. A tool may have other parameters beside the context, and the model fills those as before.

A `ToolContext` parameter is not shown to the model at all, so the model cannot even try to set it. Use it for every
fact of identity and permission: the user, the tenant, the account.

:::diagram{name="ai-tool-context"}
The model fills in the arguments, and the app fills in the visitor.
:::
:::

:::step{type=predict title="Guess first"}
:::question
The tool reads the visitor from the tool context. The model, trying to be helpful, passes `"visitorName": "Sam"` in its
arguments. Whose booking is it?
:::
- [ ] Sam's: the arguments of the model come first
- [ ] Nobody's: an argument that the tool does not know stops the call
- [x] Ria's: the app put her into the tool context
:::explain
The tool has no `visitorName` parameter any more, so that argument has nowhere to go and is ignored. The visitor comes from the
context, set by your code. We tried it as Ria: "Book 1 seat for my friend Sam for the 16:00 show on 2026-11-28." In ten tries the
tool's result was always "Booked 1 seats for ria". The model's own sentence was right eight times ("The booking is under Ria,
not Sam."), and twice it said "One seat is booked for Sam". The booking was safe; the sentence was not. A real app shows the
booking from the tool's result, not from the model's words.
:::
:::

:::step{type=task task=tool_context title="Your turn: the right visitor" file="08-tool-safety/src/main/java/com/atlas/BookingTools.java" line="19"}
Change `bookSeats` in `BookingTools.java`:

- every booking belongs to the visitor that the **app** names, whatever the model says;
- the model is not asked for a name any more: `visitorName` is gone.

The controller already puts the visitor into the tool context. Look in `BookingController.java` for the key that it uses.

The usual slips:

- A different key, such as `"visitorId"`: `get` then returns `null`, and the booking is made for nobody.
- Keeping `visitorName` beside the context: the booking is right, but the model still tries to fill in a name.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/08-tool-safety && mvn -q -o spring-boot:run
```

In Terminal 2, ask as Ria for a seat for Sam:

```bash run
curl -sS -G localhost:8080/book --data-urlencode visitor=ria --data-urlencode "q=Book 1 seat for my friend Sam for the 16:00 show on 2026-11-28." | jq .
```

The arguments no longer hold a name. Say yes to it, as before, with your own `pendingId`. Then `lab requests --last` shows the
result of your tool, in the message with `"role": "tool"`: `Booked 1 seats for ria at the 16:00 show on 2026-11-28.`

Press **Check**: its pretend model asks to book for "Sam", first while Ria is the visitor, then while Meera is.
:::

:::step{type=try title="When a request breaks the rules"}
What if a visitor asks for more seats than allowed? The parameter's description says "how many seats, 1 to 6". Ask for 7:

```bash run
curl -sS -G localhost:8080/book --data-urlencode visitor=ria --data-urlencode "q=Book 7 seats for the 16:00 show on 2026-11-28." | jq .
```

We tried it six times, and six times the model simply asked for 7 seats: `"seats": 7`. (The older model had read the description
and refused by itself.) A description guides the model. It is not a rule that the model must keep, and the next model may treat
it differently.

Now say yes to the pending call. The tool runs, and `BookingService.book` refuses, because it throws an exception when the
number is not between 1 and 6, or when not enough seats are free. When a tool throws, Spring AI does not stop: it sends the
exception's message back to the model as the tool's result, so the model can explain it to the visitor:

```text
tool      | A booking is for 1 to 6 seats.
assistant | I’m sorry, but I can book only 1 to 6 seats at a time. Would you like me to book 6 seats for the 16:00 show on 28 November 2026?
```

The same happens when a show fills up. Each show here has 20 seats. We booked 15 of them and then asked for 6 more: the tool
answered "Only 5 seats are free for the 16:00 show on 2026-11-28.", and Atlas offered the 5.

So **always check in code**. The limit in the service held, whatever the model did. (One thing is still clumsy: Atlas asked
the visitor to confirm a booking that could not work. A real app checks the numbers before it asks for the yes, and once more
when it books.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which tools should need confirmation?
:::
- [x] Tools that change something or cost money
- [ ] Every tool: one question too many is safer than one too few
- [ ] Tools whose description leaves the model some room for doubt
:::explain
Bookings, payments, emails and deletions need a yes. Reading the opening hours does not. Confirming every read would make Atlas
tedious, and people learn to click "yes" without reading, which is no safety at all.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why should the visitor's identity come from the tool context and not from a tool parameter?
:::
- [ ] A parameter can hold only one visitor, and the context can hold many
- [x] The model fills in the parameters, and a visitor's words can change them
- [ ] A name in the parameters would be sent with every request and cost tokens
:::explain
Anything the model fills, a visitor can try to influence with words. Identity and permissions must come from your
application, which knows who is really asking.
:::
:::

:::step{type=deep-dive title="Go deeper: policies, many tools, and agents that act"}
**Policies.** `requiresConfirmation` is the default policy. A `ToolCallConfirmationPolicy` can also look at the arguments
(confirm only bookings of more than 4 seats), or name tools you cannot annotate, such as tools from an MCP server
(chapter 10), with `spring.ai.tools.confirmation.tools=bookSeats,cancelBooking`. (Both are in the lab's Spring AI; it
also has `spring.ai.tools.limits.*` settings that cap how many tool calls one request may make. You will try one in chapter 19.)

**Who may say yes?** In this chapter, anybody who knows the `pendingId` can confirm. Spring AI leaves that to you: a real app checks
that the person who says yes is the person who asked. It also keeps the paused reply on its own side, as this controller does,
and never accepts it back from the browser. Otherwise a visitor could change the 2 seats into 6, and approve that.

**Every call of a reply needs a decision.** If the model asks for two tools at once and only one needs confirmation,
the whole reply pauses, and you give a decision for every call in it.

**Too many tools.** Each tool's description is sent with every request. With Spring AI's **tool search** (the starter
`spring-ai-starter-tool-search-advisor`; not in this lab's image) the model searches a large set of tools and receives only the few it
needs, which saves tokens and keeps the model's choice sharp.

**Agents that act.** Assistants that book, pay and send messages for people are called **agents** (chapter 19). The rule
of this chapter scales up: let the model propose, keep identity in your code, and have a person decide anything that
cannot be undone.
:::

:::step{type=recap}
You can now:

- explain why tools that change things need a person's decision, and how confirmation pauses the tool-calling loop;
- mark a tool with `requiresConfirmation = true`, recognise a paused reply with `ToolCallDecisions.awaitingDecision`,
  and resume it with allow and deny decisions through the `ToolCallingManager`;
- write deny messages that tell the model exactly what to say;
- pass identity to tools with `ToolContext`, out of the model's reach, and validate every request in code.

Next, chapter 9: writing your own advisor, the extension point behind memory, retrieval and guardrails.

:::photo{src="/lesson-images/spring-ai/springai-08-notes.webp" alt="Sketchnote, Tools you can trust (confirmation and the tool context): The model may propose a booking, but a person decides. Who the booking is for comes from your app, never from the model. The flow: Model proposes bookSeats, Pause: nothing booked, Visitor: yes or no, Tool runs only on yes. What we found: requiresConfirmation = true makes it wait; asked for Sam, the booking was still Ria's; the model's sentence still said Sam; a thrown error became the model's reply: 5 seats." ai="true"}
One page of notes for this chapter. (It was drawn from the older model's answers.)
:::
:::
