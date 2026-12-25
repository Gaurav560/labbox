:::step{type=story title="A tour the website can draw"}
The museum's web team has a nice idea: a "Plan my visit" button. A family says how long they have, and the website
draws their route on the floor plan, stop by stop, with a timer for each gallery.

For that, a paragraph like "Start in the Space gallery, then perhaps spend some time with the dinosaurs" is useless.
The website needs **data**: a title, and a list of stops, each with a gallery name and a number of minutes, in JSON,
the same shape every time. Language models write text, but they can be asked to write text in a precise shape, and
Spring AI can turn that text straight into Java objects.

Museums have handed visitors floor plans for well over a hundred years, like this one of the British Museum from a
1915 travel guide. Atlas will hand the website the route to draw on its own plan.

:::photo{src="/lesson-images/spring-ai/museum-floor-plan.webp" alt="An orange printed floor plan of the British Museum's ground floor in 1915, with the round reading room in the middle and named galleries around it" credit="Karl Baedeker" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Map_of_Ground_Floor,_%22British_Museum,%22_London,_1915.jpg"}
The British Museum's ground floor, 1915.
:::

:::mission
Get a tour plan from the model as a Java record, and exhibit suggestions as a list the website can show as buttons.
:::
:::

:::step{type=concept title="Text in, objects out"}
**Structured output** means asking the model to answer in an exact JSON shape, then reading that JSON into your own
types. In Spring AI it is one method, **`.entity(...)`**, at the end of the chain instead of `.content()`. Here the lobby
screen wants a small quiz:

```java
record QuizQuestion(String question, List<String> options, int rightOption) {}

QuizQuestion quiz = chat.prompt()
        .user("Write one quiz question about the Moon, with three options.")
        .call()
        .entity(QuizQuestion.class);
```

Two things happen behind that call:

1. **Before** sending, Spring AI looks at the `QuizQuestion` record, writes its shape as a **JSON schema** (a description
   of the fields and their types), and adds it to your user message with instructions: answer only in JSON, following this
   schema.
2. **After** the answer arrives, it reads the JSON into a `QuizQuestion` with Jackson, exactly as Spring reads a request
   body.

:::diagram{name="ai-structured"}
This chapter's tour request, with the schema that Spring AI adds, and the answer as a Java object.
:::

A **record** is perfect for this: a short, read-only data class whose fields are its components. (The Spring Boot course
uses records for request and response bodies, too.)

**Check yourself:** what does the model actually receive for `.entity(QuizQuestion.class)`? (Your question, plus Spring
AI's instructions and the JSON schema of `QuizQuestion`, in the user message.)
:::

:::step{type=example title="Worked example: the instructions Spring AI adds"}
The museum's website needs a tour. Two records describe it, and they stand ready in this chapter's `TourController`:

```java
public record Stop(String gallery, int minutes) {}
public record TourPlan(String title, List<Stop> stops) {}
```

This is the user message that Spring AI really sent for a `TourPlan`, with the question "Plan a short tour". (You can read
your own message after the first task: `lab requests --last` shows the last request with everything in it.)

````text
Plan a short tour
Your response should be in JSON format.
Do not include any explanations, only provide a RFC8259 compliant JSON response following this format without deviation.
Do not include markdown code blocks in your response.
Remove the ```json markdown from the output.
Here is the JSON Schema instance your output must adhere to:
```{
  "$schema" : "https://json-schema.org/draft/2020-12/schema",
  "type" : "object",
  "properties" : {
    "stops" : {
      "type" : "array",
      "items" : {
        "type" : "object",
        "properties" : {
          "gallery" : {
            "type" : "string"
          },
          "minutes" : {
            "type" : "integer",
            "format" : "int32"
          }
        },
        "required" : [ "gallery", "minutes" ],
        "additionalProperties" : false
      }
    },
    "title" : {
      "type" : "string"
    }
  },
  "required" : [ "stops", "title" ],
  "additionalProperties" : false
}```
````

1. Your question comes first, unchanged.
2. Then instructions: JSON only, no explanations, no markdown fences.
3. Then the schema, generated from the record: `stops` is an array of objects with a `gallery` (string) and `minutes`
   (integer), both required.

Field names in the record become field names in the JSON, so name them for the model to understand: `minutes` says more
than `m`.
:::

:::step{type=task task=tour_plan title="Your turn: plan a tour" file="05-structured/src/main/java/com/atlas/TourController.java" line="40"}
In `05-structured`, make `GET /tour?minutes=...` ask the model for a museum tour that takes that many minutes, and return
the answer as a `TourPlan`.

- Write the request as a prompt template with the placeholder `{minutes}`, as you did for `{age}` in chapter 2. One visit is
  one call to the model.
- Say that the minutes are the total: "Plan a museum tour that takes {minutes} minutes in total." works well.
- The method already returns a `TourPlan`. The quiz example above shows how a record comes out of the chain. Spring writes
  it as JSON for the website.

The usual slips:

- A method that returns a `String` and calls `.content()`. The JSON then arrives as one long string, and the website has to
  read it again.
- The template without its `.param(...)`. Nothing stops you here: when no value is given at all, Spring AI does not look for
  placeholders, and the model reads the text `{minutes}` as it stands.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/05-structured && mvn -q -o spring-boot:run
```

Then ask for a tour of one hour in Terminal 2:

```bash run
curl -sS "localhost:8080/tour?minutes=60" | jq .
```

Press **Check**.
:::

:::step{type=try title="The right shape, and nothing in it"}
We asked for a tour of 60 minutes five times. Two of the five answers:

```text
{"title":"60-Minute Science Museum Tour","stops":[{"gallery":"Explore any exhibits that interest you","minutes":60}]}
{"title":"60-Minute Deccan Science Museum Tour","stops":[{"gallery":"Explore an exhibit of your choice","minutes":20},{"gallery":"Try hands-on science activities","minutes":20},{"gallery":"Revisit an exhibit that interests you","minutes":20}]}
```

Look at the shape first: real JSON, exactly in the form of your record, and the minutes add up to 60. Then read it as a
visitor would. "Explore an exhibit of your choice" is no tour. The model does not know which galleries this museum has. The
system prompt forbids it to invent them, so it fills the shape with words that say nothing.

The older model of this course filled it in another way: with a "Dinosaur Gallery" and a "Robotics Zone", which the museum
does not have. That was worse, because it looked right.

Both show the same rule: **structured output controls the shape of an answer, not its truth.**

**A field can carry an instruction.** The name `gallery` says little. A description says more, and it goes on the field
itself, with an annotation that comes with Jackson:

```java
import com.fasterxml.jackson.annotation.JsonPropertyDescription;

public record Stop(
        @JsonPropertyDescription("the name of one of the museum's galleries, or unknown if you were not told it")
        String gallery,
        int minutes) {}
```

Spring AI writes this text into the schema, as `"description"`, right beside the type of the field. We asked five times more,
and all five answers had this one stop:

```text
{"title":"60-Minute Museum Tour","stops":[{"gallery":"unknown","minutes":60}]}
```

It is still no tour. But the website would have shown "Explore an exhibit of your choice" as if it were a gallery, and
`unknown` is a word that Java can test for. Describe a field whenever its name does not say everything: the unit of a number,
the form of a date, or what to write when there is no answer.

The truth itself has to come from you. The next step brings it.
:::

:::step{type=example title="Give the model the facts" file="05-structured/src/main/java/com/atlas/TourController.java" line="32"}
The simplest way to give a model facts is to write them into the system prompt. Open `TourController.java`, find the last
rule in the constructor ("Never invent facts about the museum ..."), and add these six lines below it, inside the text
block:

```text
            The museum's galleries and their exhibits:
            Space Gallery: planetarium dome, Chandrayaan-3 lander, Mangalyaan orbiter
            Motion Gallery: Foucault pendulum, whispering dishes
            Life Gallery: DNA double helix, Rajasaurus skull
            Light Gallery: camera obscura, prism room
            Energy Gallery: bicycle generator, solar tree
```

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/05-structured && mvn -q -o spring-boot:run
```

and ask for the same tour again in Terminal 2:

```bash run
curl -sS "localhost:8080/tour?minutes=60" | jq .
```

Now the answer is a tour. Ours, three times out of three:

```text
{
  "title": "60-Minute Museum Tour",
  "stops": [
    {
      "gallery": "Space Gallery",
      "minutes": 12
    },
    {
      "gallery": "Motion Gallery",
      "minutes": 12
    },
    {
      "gallery": "Life Gallery",
      "minutes": 12
    },
    {
      "gallery": "Light Gallery",
      "minutes": 12
    },
    {
      "gallery": "Energy Gallery",
      "minutes": 12
    }
  ]
}
```

The same code, the same schema, and now real galleries. (With 20 minutes our tour had four stops of 5 minutes, and with 90
minutes the stops took 17 to 20 minutes each.)

This works because the list is short: six lines that travel with every request. The museum also has a long card about every
exhibit, and all of them together would be far too much text for every single question. Chapters 11 to 14 solve that: they
find the few cards that fit a question, and send only those.
:::

:::step{type=concept title="When the shape is a list"}
Sometimes the website needs only a list of names. The obvious code asks for a list directly:

```java
List<String> planets = chat.prompt()
        .user("Name the four planets closest to the Sun.")
        .call()
        .entity(new ParameterizedTypeReference<List<String>>() {});
```

(`ParameterizedTypeReference`, from the package `org.springframework.core`, is how Java passes a type like `List<String>`,
which `List.class` cannot express.)

Does it work? That depends on the model. The first version of this chapter was written this way, and with the older model
one of three calls failed, with this in the app's log:

```text
tools.jackson.databind.exc.MismatchedInputException: Cannot deserialize value of type `java.util.ArrayList<java.lang.String>` from Object value (token `JsonToken.START_OBJECT`)
```

`START_OBJECT`: the model had answered with a JSON **object** (something like `{"planets": [...]}`), not with a bare list.
One failure in three is worse than failing every time, because a quick test can pass. Today's model does better: we called
the same code 20 times, and it worked 20 times.

There are still two good reasons to ask for an object yourself:

1. **The model behind your code changes**, as it did here. An object with a named list is the shape that all of them write
   well.
2. **The strict way refuses a bare list.** OpenAI can guarantee the shape (the "Go deeper" step shows the switch), but only
   for an object. Our try with a list ended with this message:

```text
400: The model provider said: Invalid schema for response_format 'json_schema': schema must be a JSON Schema of 'type: "object"', got 'type: "array"'.
```

So wrap the list in a record of your own, and take it out again at the end:

```java
record Planets(List<String> names) {}

List<String> planets = chat.prompt()
        .user("Name the four planets closest to the Sun.")
        .call()
        .entity(Planets.class)   // a Planets object
        .names();                // its list
```

Your method still returns a plain list. Only the model sees the object around it.
:::

:::step{type=task task=exhibit_list title="Your turn: suggest three exhibits" file="05-structured/src/main/java/com/atlas/TourController.java" line="47"}
The website shows a visitor's suggestions as buttons. Finish `GET /suggest?interest=...`: it asks the model for **three**
exhibits that fit the visitor's interest, only their names, and returns the names as a list.

- The interest is a placeholder of the template, like the minutes of the tour.
- The record `Suggestions` stands ready at the top of the class. It wraps the list, as `Planets` does above.
- The method returns the list itself, a `List<String>`, not the record around it. It gives back every name that came, also
  when the model knows fewer than three.

The usual slip: `.entity(List.class)`. Java cannot say "a list of strings" with `List.class`, and it asks the model for a
bare list again.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/05-structured && mvn -q -o spring-boot:run
```

and ask for suggestions in Terminal 2:

```bash run
for i in space "light and colour" dinosaurs; do curl -sS -G localhost:8080/suggest --data-urlencode "interest=$i" | jq -c .; done
```

Press **Check**.
:::

:::step{type=try title="Asked for three, got one"}
Our three answers, with the museum's galleries in the system prompt:

```text
["planetarium dome","Chandrayaan-3 lander","Mangalyaan orbiter"]
["camera obscura","prism room"]
["Rajasaurus skull"]
```

Every name is a real exhibit. But we asked for three each time, and only the space visitor got three. For dinosaurs the
museum has one exhibit, and the rule "never invent" was stronger than the number. (Before the galleries were in the
prompt, the same request gave an empty list, `[]`, five times out of five.)

This is the behaviour you want from a guide, and the website has to be ready for it: with three buttons, with one, and with
none. **A number in a prompt is a wish, not a promise.** If a page can show only three names, cut the list in Java.
:::

:::step{type=predict title="Guess first"}
:::question
The model answers a `.entity(TourPlan.class)` request with a polite sentence before the JSON: "Here is your tour: {...}".
What happens?
:::
- [x] Reading fails with an exception: this is not pure JSON
- [ ] Spring AI skips the sentence and reads the JSON behind it
- [ ] The sentence becomes the title, and the stops stay empty
:::explain
The converter expects JSON and nothing else. We tried it on Spring AI's converter directly: it removes ```json fences,
but "Here is your tour: {...}" fails with `StreamReadException: Unrecognized token 'Here'`. That is why the
instructions insist on "no explanations", and why production code catches the exception (or uses the provider's
native JSON mode, below) instead of trusting every answer.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `.entity(TourPlan.class)` add to the request?
:::
- [ ] Nothing: it only changes how the finished answer is read in Java
- [x] Instructions and a JSON schema made from the TourPlan record
- [ ] The source code of the TourPlan record, for the model to read
:::explain
The model can only follow a shape it is told about, so Spring AI writes the schema into the prompt for you, then reads
the answer with Jackson.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Before Atlas had the list of galleries, its tour said "Explore an exhibit of your choice". What does that show?
:::
- [ ] The schema was too simple: a better one brings the real galleries
- [ ] The temperature was too high: at 0 the model knows the galleries
- [x] A schema fixes the shape, and the facts have to come from you
:::explain
No setting gives a model knowledge it does not have. Shape comes from the schema; truth comes from data you provide: here
in the system prompt, later from tools (chapter 7) and from the exhibit cards (chapter 14).
:::
:::

:::step{type=deep-dive title="Go deeper: native JSON mode, validation and retries"}
**Provider-native structured output.** OpenAI, Anthropic, Google and Mistral can enforce a JSON schema on their own
side, so an answer that breaks the shape cannot even be produced. In Spring AI it is one switch:

```java
.entity(TourPlan.class, spec -> spec.useProviderStructuredOutput())
```

The schema then travels as a field of its own instead of prompt text: stricter, and fewer tokens. We measured both for the
60-minute tour: 421 tokens in with the schema in the prompt, 234 with the switch. It is off by default, because not every
model supports it, so try it with yours before relying on it. It works with this course's model, and Check accepts it too.

**Self-correction.** `spec -> spec.validateSchema()` checks every answer against the schema and, when it does not match,
asks again with the exact error added to the prompt. By default it asks up to three more times, so one request of yours can
cost four model calls. Both switches combine: `spec.useProviderStructuredOutput().validateSchema()`.

**Validate anyway.** A valid shape can still hold nonsense: a tour of 60 minutes whose stops add up to 90, or a gallery
that does not exist. Check the values in Java (Bean Validation annotations on the record, or plain `if`s) before
showing them.

**Catch what cannot be read.** One day an answer is no valid JSON, and `.entity(...)` throws. The two exceptions of this
chapter, `StreamReadException` and `MismatchedInputException`, have the same parent, `JacksonException` (package
`tools.jackson.core`). So one `catch` is enough, and the website gets a plan that it can show:

```java
try {
    return chat.prompt().user("Plan a museum tour.").call().entity(TourPlan.class);
} catch (JacksonException e) {
    log.warn("The answer was no TourPlan: {}", e.getOriginalMessage());
    return new TourPlan("No tour just now", List.of());
}
```

You can cause it yourself: a token limit (chapter 3) that is too small cuts the JSON in the middle. With `maxTokens(25)` our
log said `Unexpected end-of-input: was expecting closing quote for a string value`.

**Enums and nested records** work too: `enum Level { EASY, MEDIUM, HARD }` in a record gives the model a fixed list of
allowed values in the schema.
:::

:::step{type=recap}
You can now:

- turn a model's answer into a record with `.entity(MyRecord.class)`;
- explain what Spring AI adds to the prompt (instructions and a JSON schema) and how it reads the answer (Jackson);
- ask for a list safely, by wrapping it in a record;
- describe a field, so that the model knows what to write in it;
- tell shape from truth: structured output gives you the first, and the facts you provide give you the second.

That ends the first part of the course. Next, chapter 6: conversations, so Atlas remembers what a visitor said a minute
ago.

:::photo{src="/lesson-images/spring-ai/springai-05-notes.webp" alt="Sketchnote, Answers as data (structured output with .entity()): Spring AI puts a JSON schema of your record into the prompt, and reads the model's JSON back into that record. The flow: record TourPlan, JSON schema in the prompt, Model writes JSON, Jackson, TourPlan object. What we found: a bare list failed 1 time out of 3: wrap it in a record; a sentence before the JSON breaks reading; shape is not truth: the galleries were invented; check the values in Java too." ai="true"}
One page of notes for this chapter. (The failed list and the invented galleries on it are what the older model did.)
:::
:::
