:::step{type=story title="From a message to a booking"}
Passengers write to Setu the way people write: "Hi, I need 3 tickets from Pune to Karjat this coming Saturday morning
please". The booking system cannot read that. It needs a departure station, an arrival station, a date and a number of
passengers, as fields. And the complaints team wants every message sorted into one of six queues, not described in a
paragraph.

So far Setu has returned `String`s, written for people. This chapter makes it return **Java objects**: a record your
code can read field by field, and an enum your code can `switch` on. LangChain4j and the model do this together, with
a **JSON schema**.

:::mission
Extract a `TripRequest` record from a passenger's message, and classify messages into a `Topic` enum.
:::
:::

:::step{type=concept title="A record as the return type" file="15-structured/src/main/java/com/setu/TripRequest.java" line="6-11"}
Here is the shape the booking system needs:

```java
public record TripRequest(
        @Description("departure station") String from,
        @Description("arrival station") String to,
        @Description("travel date as YYYY-MM-DD") String date,
        @Description("number of passengers") int passengers) {
}
```

When an AI Service method returns a record, LangChain4j:

1. turns the record into a **JSON schema**, a machine-readable description of the fields and their types (the
   `@Description`s become descriptions the model reads);
2. sends the schema with the request, asking the model to answer with JSON that fits it;
3. parses the JSON answer into a `TripRequest` with a JSON library.

Here is the important part of the request Setu sends for the message above, from the gateway's log:

```json
"response_format": {"type": "json_schema", "json_schema": {"name": "TripRequest", "strict": true,
  "schema": {"type": "object", "properties": {
    "from": {"type": ["string", "null"], "description": "departure station"},
    "to": {"type": ["string", "null"], "description": "arrival station"},
    "date": {"type": ["string", "null"], "description": "travel date as YYYY-MM-DD"},
    "passengers": {"type": ["integer", "null"], "description": "number of passengers"}},
  "required": ["from", "to", "date", "passengers"], "additionalProperties": false}}}
```

and the model's real answer, which LangChain4j turned into the record:

```json
{"from":"Pune","to":"Karjat","date":"2026-11-28","passengers":3}
```

**Check yourself:** what does `"additionalProperties": false` stop? (The model adding fields the record does not
have.)
:::

:::step{type=history title="From asking nicely to a contract"}
:::before{title="Please reply in JSON"}
In 2023 developers asked models for JSON in the prompt ("Reply only with JSON like this...") and hoped. Usually it
worked. Sometimes the model added a friendly sentence before the JSON, forgot a comma, or invented a field, and the
parser threw an exception in production.
:::

In **June 2023** OpenAI added function calling, which made models produce arguments as JSON (chapter 19). In
**November 2023** came **JSON mode**: the answer was guaranteed to be valid JSON, but not guaranteed to have your
fields. In **August 2024** OpenAI released **Structured Outputs**: with `"strict": true`, the model's output is
constrained, token by token, to match the schema exactly. Other providers followed.

:::solved
**A contract, not a request.** With strict JSON schemas the shape is guaranteed by the server. The content is not:
the model can still put a wrong value in a correct field, as you are about to see.
:::

:::timeline
- **2023** Function calling (June) and JSON mode (November).
- **2024** Structured Outputs with strict JSON schemas, in August.
- **2025** LangChain4j turns records, enums and lists into schemas automatically.
:::

The contract is written in **JSON**, the data format Douglas Crockford named and specified in **2001**. It is how almost every web API sends data today, and the shape every structured answer in this chapter takes.

:::photo{src="/lesson-images/langchain4j/douglas-crockford.webp" alt="Douglas Crockford, grey-haired and bearded, in glasses and a dark jacket, smiling" credit="Robert Claypool" license="CC0" source="https://commons.wikimedia.org/wiki/File%3ADouglas_Crockford%2C_February_2013.jpg"}
Douglas Crockford, who named and specified JSON, in 2013.
:::
:::

:::step{type=concept title="Telling LangChain4j the model can follow a schema" file="15-structured/src/main/java/com/setu/Models.java" line="14-23"}
Not every model supports strict schemas, so LangChain4j asks you to say so. `Models.structuredModel` (already written)
adds two lines to the builder:

```java
.supportedCapabilities(RESPONSE_FORMAT_JSON_SCHEMA)
.strictJsonSchema(true)
```

With those, every AI Service method that returns a record, an enum, a list or a `boolean` sends a schema. Without
them, LangChain4j falls back to the 2023 way: it adds instructions to the prompt ("You must answer strictly in the
following JSON format...") and hopes, which works most of the time with good models and fails occasionally.

The return type alone decides. A yes or no question, for example, is a method that returns a `boolean` (only to read):

```java
@UserMessage("Is this message a complaint? {{it}}")
boolean complaint(String message);      // "The 7:15 was late again!" gives true
```

An **enum** works the same way. The schema for `Topic` that Setu sends says the answer must be one of six values:

```json
"properties": {"value": {"type": "string", "enum": ["TIMETABLE", "FARES", "LUGGAGE", "REFUND", "COMPLAINT", "OTHER"]}}
```

The model answered `{"value":"TIMETABLE"}`, and LangChain4j returned `Topic.TIMETABLE`. Classification with an enum
is one of the most useful things a model does in a real system: routing messages, tagging tickets, choosing a team.
:::

:::step{type=task task=extract_trip title="Your turn: extract a TripRequest" file="15-structured/src/main/java/com/setu/Reader.java" line="8-12"}
In `Reader.java`, the method `trip` returns a `String`, so the booking system would get a text. Make it return the four
fields of a `TripRequest`. Only the return type changes; the method's name, its parameter and its prompt stay.

(The prompt begins with a fixed day: "For you, today is always Monday 23 November 2026". Without it the model would count from the
real date of today, and your run would print other dates than this lesson. A real booking system sends the real date.)

The usual slip: keeping `String` and parsing the JSON yourself. It works, until the day the model adds a sentence
before the JSON; with the record as the return type, LangChain4j sends the schema and does the parsing.

Press **Check**.
:::

:::step{type=task task=classify_topic title="Your turn: classify with an enum" file="15-structured/src/main/java/com/setu/Reader.java" line="14-15"}
Add a second method to `Reader`, for the complaints team:

| The method | Yours |
|---|---|
| its name | `topic` |
| it takes | the passenger's message, a `String` |
| it returns | the team that should handle it, a `Topic` |
| the model reads | `Which team should handle this passenger message?`, then one space, then the message |

The method above it and the complaint example show how a message gets into the text.

The usual slip: returning `String` instead of `Topic`. The model then answers in free text ("Customer Support should handle this
complaint about a delayed service and lack of announcements."), and your code has nothing to `switch` on.

Now open `Setu.java`, the program. Remove the `//` in front of its last lines, from `passengers + 1` to the end of the loop:
they need the record and the method you have just made. Then run it:

```bash run
cd /workspace/15-structured && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Fields, not paragraphs, and one wrong date"}
The program reads two bookings and sorts four messages. One real run:

```text
$ mvn -q compile exec:java
TripRequest[from=Pune, to=Karjat, date=2026-11-28, passengers=3]
TripRequest[from=Pune, to=Ratnagiri, date=2027-03-01, passengers=2]
passengers + 1 = 4
COMPLAINT  <- The 7:15 was 40 minutes late again and nobody announced anything!
LUGGAGE  <- Can I carry a bicycle on the Konkan Breeze?
REFUND  <- I cancelled yesterday, where is my money?
TIMETABLE  <- Does the Monsoon Mail stop at Khandala?
```

Two real `TripRequest`s: `trip.passengers() + 1` is arithmetic on an `int`, no parsing in sight. Now check the values.

**The first date is right.** The message said "this coming Saturday", the prompt said that today is Monday 23 November, and
that Saturday is the 28th.

**The second date is wrong.** This was the message: "2 tickets from Pune to Ratnagiri for the day after my exam, please. The
exam is on the last Thursday of February." In February 2027 that Thursday is the 25th, so the passenger wants to travel on
**26 February**. The model answered 1 March. We asked ten times: seven times 1 March, three times 5 March, and
never the right day.

:::diagram{name="l4j-structured"}
The real extraction: the shape is guaranteed, the date is not.
:::

The schema guaranteed a text in the date field; nothing guaranteed the right date. A model predicts likely text, it does not
compute. One easy step, "the coming Saturday", works. Several steps in a row (go to February, find its last Thursday, add a
day) go wrong, and the wrong answer looks exactly as sure as the right one.

The fix is to let Java compute. The model takes out what the passenger wrote, and Java does the calendar:

```java
LocalDate exam = LocalDate.of(2027, 2, 1).with(TemporalAdjusters.lastInMonth(DayOfWeek.THURSDAY));
System.out.println(exam.plusDays(1));      // 2027-02-26
```

Chapter 19 gives Setu tools for exactly this.

**The four messages** went to four sensible teams. But maybe your last line says `OTHER`. We asked "Does the Monsoon Mail stop at
Khandala?" twenty times: `TIMETABLE` 14 times, `OTHER` 6 times. The enum guarantees one of six values, not always the
same one, and the model sees only their names. So tell it what a name means. With the words "TIMETABLE is for times, stops
and running days of trains; OTHER only if no team fits." in the prompt, the answer was `TIMETABLE` twenty times out of twenty.
:::

:::step{type=predict title="Guess first"}
:::question
With a strict JSON schema, can the model return a `TripRequest` with the wrong destination?
:::
- [ ] No: the schema makes sure that the answer is right
- [x] Yes: the schema fixes the shape, not the facts
- [ ] No: LangChain4j compares the values with the message
:::explain
Strict schemas remove parsing failures, not mistakes. Validate important values in Java (is "Karjat" a real station?
is the date in the future?) before acting on them.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is an enum a good return type for classification?
:::
- [ ] An enum needs fewer tokens than a word of text
- [ ] The model has learned the enums of Java by heart
- [x] The answer is always one of your own values
:::explain
The schema lists the allowed values, so the answer is always one your code handles. A free-text answer like "probably
a refund question" would need parsing.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What do `@Description` annotations on record fields do?
:::
- [x] They tell the model what each field means
- [ ] They check the values that the model returns
- [ ] They are notes for programmers, nothing more
:::explain
They become descriptions in the JSON schema, which the model reads: instructions for each field. "travel date as YYYY-MM-DD"
is how the model knew which date format to use.
:::
:::

:::step{type=deep-dive title="Go deeper: structured output in production"}
**Validation.** Add Bean Validation to the record, or check values in a constructor; refuse or ask again when a field
is impossible.

**Nulls.** The schema allowed `null` for each field (`["string", "null"]`). If the message has no date, a good model
returns `null` instead of inventing one, if your prompt says that is allowed.

**Lists and nested records.** A method can return `List<TripRequest>` (several trips in one message) or records inside
records; the schema grows with them.

**Low level.** Without AI Services, build a `JsonSchema` with `JsonObjectSchema.builder()` and pass a
`ResponseFormat` in a `ChatRequest`; useful when the shape is only known at run time.
:::

:::step{type=recap}
You can now:

- return records and enums from AI Service methods, and explain the JSON schema behind them;
- enable strict schemas with `supportedCapabilities(RESPONSE_FORMAT_JSON_SCHEMA)` and `strictJsonSchema(true)`;
- classify messages into an enum your code can switch on;
- explain why a schema guarantees shape, not truth, and where Java should compute instead.

Next, chapter 16: streaming. Answers that appear word by word, like ChatGPT's.

:::photo{src="/lesson-images/langchain4j/l4j-15-notes.webp" alt="Sketchnote, Answers as Java objects (records, enums and a JSON schema): Return a record or an enum, and LangChain4j sends a strict JSON schema. The shape is guaranteed; the values are not. The flow: Message, JSON schema, Model's JSON, TripRequest. What we found: 4 messages, 4 right queues from the enum; this coming Saturday became a Thursday, twice; let Java do the date arithmetic; check important values before acting." ai="true"}
One page of notes for this chapter. (The Saturday that became a Thursday was a mistake of the course's older model, gpt-4o-mini. The
newer model gets that date right, and the exam's date wrong.)
:::
:::
