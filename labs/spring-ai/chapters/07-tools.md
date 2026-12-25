:::step{type=story title="I'm sorry, I don't know"}
Atlas has good manners now. Ask it the price of a ticket, whether the museum is open on Monday, or whether there are
seats left for the planetarium, and it says honestly that it does not know. That is far better than inventing an answer. It
is also useless: those are exactly the questions visitors ask most.

The answers exist. The opening hours are a rule anyone can write in Java, and the planetarium's free seats are in the
museum's booking system. What Atlas needs is a way to **ask your code** in the middle of answering. That is **tool
calling**: you describe a few Java methods to the model, the model decides when it needs one, Spring AI runs it, and
the result goes back to the model, which then answers with real facts.

A library desk works the same way: when a question needs a fact the librarian does not carry in their head, they
reach for the right book or catalogue drawer, look it up, and answer from it.

:::photo{src="/lesson-images/spring-ai/reference-desk.webp" alt="A black and white photo of a busy library reading room desk, with readers in hats and coats being helped by staff among catalogue drawers and books" credit="Pix Magazine photographer" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Library_desk,_Reading_Room,_Mitchell_Building.jpg"}
A library reading room desk.
:::

:::mission
Give Atlas two tools, the opening hours and the planetarium's shows, so it answers those questions from your code
instead of saying "I don't know".
:::
:::

:::step{type=concept title="How tool calling works"}
The model never runs your code, and never sees it. What it sees is a short **description** of each tool: its name,
what it does, and its parameters. Here is the real description Spring AI sent for Atlas's opening-hours tool (shortened: in
the gateway's log the full one also has a `$schema` line, `"additionalProperties": false` and `"strict": false`):

```json
{
  "function": {
    "name": "openingHours",
    "description": "The museum's opening hours on one date. The museum is closed on Mondays.",
    "parameters": {
      "type": "object",
      "properties": {
        "date": { "type": "string", "description": "the date, as YYYY-MM-DD" }
      },
      "required": [ "date" ]
    }
  },
  "type": "function"
}
```

Then a conversation in several steps happens, all inside one call to your endpoint:

1. Your app sends the question **and** the tool descriptions.
2. The model decides it needs a fact. Instead of answering, it replies with a **tool call**: "please run
   `openingHours` with `date = 2026-12-28`".
3. Spring AI runs your Java method with that argument, and sends the result back as a **tool message**.
4. The model reads the result and either asks for another tool, or writes the final answer.

:::diagram{name="ai-tool-calling"}
A question about "this Saturday": the model asks for tools, your Java code runs them, and only then comes the answer.
:::

Your code decides **what is possible** (only the tools you offer, only what they return); the model decides **when** to
use them. That split is what makes tools safe enough for real systems.

**Check yourself:** who executes `openingHours`, the model or your application? (Your application. The model only asks
for it by name, with arguments.)
:::

:::step{type=example title="Worked example: a tool is a method with @Tool" file="07-tools/src/main/java/com/atlas/MuseumTools.java" line="30"}
Open `MuseumTools.java`. It is a normal Spring component, with two tools already written:

```java
@Tool(description = "Today's date, as YYYY-MM-DD, and its day of the week.")
public String today() {
    LocalDate now = LocalDate.now(PUNE);
    return now + " (" + now.getDayOfWeek() + ")";
}

@Tool(description = "The date of the next given day of the week, counting today. Use it for 'this Saturday' or 'next Monday'.")
public String nextDay(@ToolParam(description = "a day of the week in capitals, like SATURDAY") String dayOfWeek) {
    LocalDate date = LocalDate.now(PUNE).with(TemporalAdjusters.nextOrSame(DayOfWeek.valueOf(dayOfWeek.trim().toUpperCase())));
    return date + " (" + date.getDayOfWeek() + ")";
}
```

1. **`@Tool`** marks the method as a tool. Its **description** is what the model reads to decide when to use it: write
   it for the model, as clearly as for a colleague.
2. The method's name becomes the tool's name; its parameters become the tool's parameters. **`@ToolParam(description =
   "...")`** on a parameter tells the model what to put there. The model always sends text or numbers that fit this
   description, so the Java method turns them into a real date itself.
3. The return value goes back to the model, as text (Spring AI writes records and lists as JSON).

To offer tools, pass the object to the prompt:

```java
chat.prompt()
    .user(q)
    .tools(museumTools)      // every @Tool method on this object
    .call()
    .content();
```

(Older code also has `.toolCallbacks(...)` in this place. It is deprecated, and `.tools(...)` does its work too.)

**Why does Atlas need a `today()` tool at all?** A model has no clock. It knows the text it was trained on, and what is sent
to it. Some providers add the date to every request, and this course's model gets it that way: asked for today's date without
any tool, it gave one. But it was not the museum's date. We asked at 3:42 in the morning of 24 December in Pune, and the
answer was 23 December, because the provider's clock runs on UTC. Another model may get no date at all. So the museum's date
comes from the museum's code, on the museum's clock: that is the `PUNE` in `LocalDate.now(PUNE)`.
:::

:::step{type=task task=opening_hours_tool title="Your turn: the opening hours" file="07-tools/src/main/java/com/atlas/MuseumTools.java" line="42"}
Give the model the museum's opening hours. This takes a change in two files of `07-tools`.

**In `MuseumTools.java`**, write a new tool with the name `openingHours` and one parameter, `String date`:

- on a **Monday** it says that the museum is **closed**;
- on every other day it says that the museum is open, **from 10:00 to 18:00**;
- the tool has a description, and so has its parameter: tell the model to send the date as `YYYY-MM-DD`.

Java can read such a date and knows its day of the week:

```java
LocalDate day = LocalDate.parse("2026-12-25");
day.getDayOfWeek();                          // FRIDAY
day.getDayOfWeek() == DayOfWeek.FRIDAY;      // true
```

**In `AskController.java`**, offer the museum's tools to the model. They are in the field `tools`.

The usual slips:

- Comparing the text with a name, as in `date.equals("Monday")`: the model sends a date such as `2026-12-28`, never the name
  of a day.
- Only the first file: the tool exists, but the model is never told about it, and Atlas still says that it does not know.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/07-tools && mvn -q -o spring-boot:run
```

Then ask in Terminal 2:

```bash run
curl -sS -G localhost:8080/ask --data-urlencode "q=Is the museum open next Monday?"; echo
```

Ours: "No. The museum is closed next Monday, December 28." (Your date will be another one: it is your next Monday.) Press
**Check**.
:::

:::step{type=task task=show_times_tool title="Your turn: planetarium shows" file="07-tools/src/main/java/com/atlas/MuseumTools.java" line="44"}
Add a second tool, **`planetariumShows`**, with the same parameter as the first one, a `String date` in the form
`YYYY-MM-DD`. It returns the planetarium's shows on that date, with their start times, titles and free seats.

- The timetable already exists: it is the service in the field `schedule`. Open `ShowSchedule.java` and see what its method
  `showsOn` takes and what it returns.
- A tool may return a list of records. So give back what the schedule gives you, and let Spring AI write it as JSON.
- The model needs a description of this tool, too, and of its parameter: it has to know in which form to send the date.

The usual slip: handing the `String` straight to `showsOn`. It wants a `LocalDate`, so that does not compile.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/07-tools && mvn -q -o spring-boot:run
```

and ask in Terminal 2:

```bash run
curl -sS -G localhost:8080/ask --data-urlencode "q=Are there free seats for the planetarium shows this Saturday?"; echo
```

Press **Check**.
:::

:::step{type=try title="Four model calls for one answer"}
Atlas's answer in our run:

```text
Yes. This Saturday, December 26, there are 4 free seats at 11:00 and 11 free seats at 16:00. The 14:00 show has no free seats.
```

And this is how it came about. The messages stand in the gateway's log (`lab requests --last` shows them, all in one long
line; here they are one below the other):

```text
user      | Are there free seats for the planetarium shows this Saturday?
assistant | tool call: today {}
tool      | "2026-12-24 (THURSDAY)"
assistant | tool call: nextDay {"dayOfWeek":"SATURDAY"}
tool      | "2026-12-26 (SATURDAY)"
assistant | tool call: planetariumShows {"date":"2026-12-26"}
tool      | [{"time":"11:00","title":"Journey to the Moon","freeSeats":4},{"time":"14:00","title":"The Life of Stars","freeSeats":0},{"time":"16:00","title":"Black Holes","freeSeats":11}]
```

Three tools ran, one after the other, and each result led to the next step. Nobody programmed this order: the model chose
it, from your descriptions. In one of our next three runs it took a shorter way and skipped `today`.

Look at the price of it:

```bash run
lab requests
```

The last lines belong to your one question, one line for each call: four, or three if the model skipped `today`. The number of
tokens in (the column `in`) grows from line to line, and it starts low again where a new question begins. In our run the model was
called four times, with 358, 393, 435 and 526 tokens in, because every call carries all the messages before it. Together that was
$0.00022 and five seconds. A question that needs no tool took one call, $0.00005 and 1.4 seconds.

The descriptions cost something too. "How much is a ticket?" was 99 tokens in chapter 2, and it is 352 now: the four tools
travel with every request, used or not. Tools make answers right, and a little slower and dearer.
:::

:::step{type=example title="A real mistake: the bill for a school group" file="07-tools/src/main/java/com/atlas/MuseumTools.java" line="36"}
Why does `nextDay` exist? A model could work out "this Saturday" by itself, once `today` has told it the date. The first
version of this chapter relied on that, and the older model took the wrong day: it asked for the shows of a Thursday, and
Atlas offered seats that did not exist. So the date arithmetic moved into Java. Today's model does better. We took `nextDay`
away for a test and asked ten times, and the date was right ten times.

So can this model calculate now? Ask it for something that a museum has to calculate every day:

```bash run
for i in 1 2 3 4 5; do curl -sS -G localhost:8080/ask --data-urlencode "q=An adult pays 200 rupees with the planetarium show, a student 140. We are 37 adults and 468 students. What do we pay together?"; echo; done
```

We asked forty times. In 23 answers Atlas did not want to calculate. The other 17 gave a total: nine were right, and eight were
wrong. (No wrong total among your five? Run the loop again.) This was the most instructive answer:

```text
The total is ₹73,120: 37 adults pay ₹7,400, and 468 students pay ₹65,520.
```

Both parts are right. Add them yourself: 7,400 + 65,520 = **72,920**. A language model does not add. It writes the digits that
look likely, and they often are the right ones. That makes this mistake so dangerous: it looks like a calculation, and it is
200 rupees off.

The rule worth remembering: **do not make the model calculate; give it a tool that calculates.** Try it. Add this tool to
`MuseumTools`, below the others (it is an extra, Check does not ask for it):

```java
@Tool(description = "The total price in rupees for a group of adults and students, with the planetarium show.")
public int groupPrice(@ToolParam(description = "number of adults") int adults,
                      @ToolParam(description = "number of students") int students) {
    return adults * 200 + students * 140;
}
```

Restart the app and run the loop again. With this tool our ten answers were all the same number, in slightly different words:

```text
Together, you pay ₹72,920, including the planetarium show.
```

The model now does what it is good at: it understands the question, finds the two numbers in it, and picks the tool. Java does
the sum.
:::

:::step{type=predict title="Guess first"}
:::question
A visitor asks "How much is a ticket?". Atlas has the tools `today`, `nextDay`, `openingHours` and `planetariumShows`.
What should happen?
:::
- [ ] The model calls `openingHours`, because that is the closest tool
- [x] The model calls no tool, and says that it does not know the price
- [ ] Spring AI stops with an error, because no tool fits the question
:::explain
The model only calls a tool when its description fits the question. The system prompt says "never invent facts about the
museum (hours, prices, exhibits)", so the honest answer is still that it does not know, until you add a tool for the ticket
prices.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does the model use to decide which tool to call?
:::
- [ ] The Java code of the methods, which Spring AI sends along
- [ ] The order in which the methods stand in the class
- [x] The names and descriptions of the tools and parameters
:::explain
The model only ever sees the descriptions. A vague description ("gets data") leads to wrong or missing calls; a precise
one ("The museum's opening hours on one date. Closed on Mondays.") leads to the right call.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
For a big group, the model adds two correct prices and gets a wrong total. What is the best fix?
:::
- [x] A tool that calculates: the model only passes the numbers on
- [ ] A rule in the system prompt: "Calculate carefully and check your sum"
- [ ] A lower temperature: the model then adds the same way every time
:::explain
Prompts can help a little, but models stay weak at arithmetic, and a low temperature only repeats the same mistake. Code is
exact: move the calculation into a tool, and the model only has to pick the right tool and copy the answer.
:::
:::

:::step{type=deep-dive title="Go deeper: what else tools can do"}
**Tools that change things.** A tool could book seats, not just read them. Then the stakes change: the model might call
it by mistake, or a visitor might trick it into doing so. Chapter 8 covers tools you can trust: confirmation before a
tool acts, and facts the model cannot change.

**Returning directly.** `@Tool(returnDirect = true)` sends the tool's result straight to the caller, without a second
model call. Useful when the result is already the answer (a booking reference, say), and it saves a call.

**Tool context.** `ToolContext` passes information from your app to a tool without the model seeing it (the visitor's
id, for example), so a tool can act for the right person without the model being able to change who that is.

**Many tools.** Every tool description is sent with every request, as input tokens. With dozens of tools, Spring AI's tool
search (`ToolSearchToolCallingAdvisor`, from a starter of its own that is not in this lab's image) sends the model one search tool
first. The model looks for what it needs, and then receives only the tools that were found.

**Who supports it.** Most current models from OpenAI, Anthropic, Google, Mistral and many open models (through Ollama)
support tool calling; Spring AI uses each provider's own format behind the same `@Tool` annotation.
:::

:::step{type=recap}
You can now:

- explain tool calling: the model asks for a tool by name, your app runs it, the result goes back, the model answers;
- write tools as methods with `@Tool` and `@ToolParam`, and offer them with `.tools(...)`;
- read a tool-calling conversation, and diagnose a wrong answer from it;
- move calculations out of the model and into tools.

Next, chapter 8: tools you can trust, when a tool can change things.

:::photo{src="/lesson-images/spring-ai/springai-07-notes.webp" alt="Sketchnote, Tools: ask your code (@Tool methods the model can call): The model never runs your code. It asks for a tool by name, Spring AI runs your Java method, and the result goes back to the model. The flow: Question, Model asks: nextDay, Java: 2026-11-28, Model asks: planetariumShows, Answer with real seats. What we found: the model got a date wrong by itself; a nextDay tool fixed it: let code calculate; one question took 3 model calls; write each description for the model." ai="true"}
One page of notes for this chapter. (The wrong date on it was the older model's mistake.)
:::
:::
