:::step{type=story title="Setu goes on the website"}
So far Setu has lived in `main` methods. Sahyadri Rail's website and its mobile app need something they can call over
the network: a web API that takes a passenger's message and returns Setu's answer, as JSON, with each passenger's
conversation kept apart.

Most Java services are Spring Boot applications, and LangChain4j ships **Spring Boot starters** for exactly this: they
build the `ChatModel` from `application.properties`, and turn an annotated interface into a Spring bean you can inject
anywhere. Everything you learned in chapters 13 to 17 carries over unchanged.

:::mission
Turn `SetuAssistant` into a Spring bean with `@AiService`, and expose it as `POST /chat`.
:::
:::

:::step{type=concept title="Two starters and four properties" file="18-rest-api/src/main/resources/application.properties" line="5-10"}
`pom.xml` has two LangChain4j starters, for Spring Boot 4:

| Starter | What it does |
|---|---|
| `langchain4j-open-ai-spring-boot4-starter` | Builds an `OpenAiChatModel` bean from `langchain4j.open-ai.chat-model.*` properties |
| `langchain4j-spring-boot4-starter` | Finds interfaces annotated `@AiService` and implements them as beans |

(The `-spring-boot4-starter` names are for Spring Boot 4; the same starters without the `4` are for Spring Boot 3.)

The model is configured, not built in code:

```properties
langchain4j.open-ai.chat-model.base-url=${OPENAI_BASE_URL}
langchain4j.open-ai.chat-model.api-key=${OPENAI_API_KEY}
langchain4j.open-ai.chat-model.model-name=ai-chat
langchain4j.open-ai.chat-model.temperature=0.0
```

`${OPENAI_BASE_URL}` is read from the environment when the app starts, so the key still never appears in a file.
Every builder option from chapters 9 and 10 has a property: `timeout`, `max-retries`, `log-requests`, `max-tokens`.
:::

:::step{type=concept title="@AiService: an interface becomes a bean" file="18-rest-api/src/main/java/com/setu/MemoryConfig.java" line="10-17"}
With the starter, you annotate the interface and inject it; `AiServices.builder(...)` disappears. The announcer of chapter 13
as a Spring bean (only to read):

```java
@AiService
public interface Announcer {
    @SystemMessage("You write platform announcements for a railway: one sentence, polite and clear.")
    String announce(String news);
}
```

A **bean** is an object that Spring makes and keeps for the whole application, and hands to every class that asks for one. At
start-up the starter finds the `@AiService` interfaces and builds each one with the beans it finds in the application:
the `ChatModel` (from the properties), a `ChatMemoryProvider` if there is one (here, `MemoryConfig` defines one per
passenger, as in chapter 17), and later tools and content retrievers. This is called **automatic wiring**.
When an application has several models, `@AiService(wiringMode = EXPLICIT, chatModel = "...")` names the beans to use.

A class asks for a bean by taking it in its constructor. `SetuController` already asks for Setu:

```java
public SetuController(SetuAssistant setu) {
    this.setu = setu;
}
```

Today Spring has no `SetuAssistant` to give it, because nothing marks that interface, so the application refuses to start:

```text
APPLICATION FAILED TO START
...
Parameter 0 of constructor in com.setu.SetuController required a bean of type 'com.setu.SetuAssistant' that could not be found.
```
:::

:::step{type=task task=ai_service_bean title="Your turn: make Setu a bean" file="18-rest-api/src/main/java/com/setu/SetuAssistant.java" line="7-13"}
Mark the interface `SetuAssistant`, so that the starter implements it and makes it a bean. Its methods and its other annotations stay as they
are. The import is `dev.langchain4j.service.spring.AiService`.

The usual slip: marking the controller or `MemoryConfig` instead. The annotation belongs on the interface that the starter
should implement.

Press **Check**.
:::

:::step{type=example title="Worked example: a JSON endpoint" file="18-rest-api/src/main/java/com/setu/SetuController.java" line="11-17"}
`SetuController` already has the request and reply shapes as records:

```java
public record ChatRequest(String passenger, String message) {
}

public record ChatReply(String passenger, String answer) {
}
```

A Spring endpoint that takes JSON and returns JSON is a method with two annotations. Here is a different one, only to
read (it is not in your project):

```java
@PostMapping("/feedback")
public Thanks feedback(@RequestBody Feedback feedback) {
    return new Thanks("Thank you, " + feedback.name());
}
```

`@RequestBody` turns the JSON body into the record; the record you return is turned back into JSON. The endpoint
itself is ordinary Java: the AI is just a method call on the injected bean.
:::

:::step{type=task task=chat_endpoint title="Your turn: POST /chat" file="18-rest-api/src/main/java/com/setu/SetuController.java" line="25-27"}
`SetuController` has no endpoint yet. Let it answer `POST /chat`:

| | As JSON | In Java |
|---|---|---|
| comes in | `{"passenger": "meera", "message": "Hi!"}` | a `ChatRequest`, from the body of the request |
| goes out | `{"passenger": "meera", "answer": "..."}` | a `ChatReply`: the same passenger, and Setu's answer to the message |

Setu's method takes the passenger first, because the passenger's name chooses the memory (chapter 17), and then the message. The
feedback endpoint above shows the two annotations.

The usual slip: forgetting `@RequestBody`. Spring then looks for `passenger` in the address instead of the JSON, finds nothing,
and the passenger is `null`. You see a 500 error, and in the program's log "The value of parameter 'passenger'
annotated with @MemoryId in method 'chat' must not be null".

Press **Check**. Then go on to the next step, and talk to your API.
:::

:::step{type=try title="Setu, over HTTP"}
**Start the app.** In this terminal:

```bash run
cd /workspace/18-rest-api && mvn -q spring-boot:run
```

Spring prints its banner and some lines about the start. Wait for the last one, after a few seconds:

```text
... com.setu.SetuApplication : Started SetuApplication in 2.161 seconds (process running for 2.406)
```

The program is still running: it waits for requests, so this terminal gives you no new prompt. Leave it like that.

**Talk to it.** Open a **second terminal** (the **+** next to the terminal's tab) and send Meera's first message:

```bash run
curl -sS localhost:8080/chat -H "Content-Type: application/json" -d '{"passenger": "meera", "message": "Hi, I am Meera. Is the Konkan Breeze a good train for a family?"}' | jq .
```

```json
{
  "passenger": "meera",
  "answer": "Hi Meera! The Konkan Breeze can be a good choice for families, especially if you’re looking for a scenic ride along the coast. Check the timetable and available seating before booking, as family-friendly facilities may vary by service."
}
```

(Your words will differ.) Now a question that only makes sense with the first one:

```bash run
curl -sS localhost:8080/chat -H "Content-Type: application/json" -d '{"passenger": "meera", "message": "What did I just ask you about?"}' | jq .
```

```json
{
  "passenger": "meera",
  "answer": "You asked whether the Konkan Breeze is a good train for a family."
}
```

And the same question from Ravi, who has asked nothing so far:

```bash run
curl -sS localhost:8080/chat -H "Content-Type: application/json" -d '{"passenger": "ravi", "message": "What did I just ask you about?"}' | jq .
```

```json
{
  "passenger": "ravi",
  "answer": "You asked what you had just asked me about."
}
```

A web API with a conversation per passenger: Meera's follow-up was answered from her own memory, and Ravi got nothing of
hers. Any website, app or other service can now use Setu with one HTTP call.

Read Meera's first answer once more, though: "a scenic ride along the coast". Setu has never
seen a description of the Konkan Breeze; that is a friendly guess, chapter 11's problem in a nicer voice. Part 4 gives
Setu tools to look things up, and the railway's own documents to answer from.

**If something goes wrong:**

| You see | What it means |
|---|---|
| `curl: (7) Failed to connect to localhost port 8080` | The app is not running. Start it in the first terminal and wait for "Started SetuApplication" |
| `Port 8080 was already in use` | The app still runs in another terminal. Stop it there first |
| an old answer after you changed the code | The app runs the old code until you stop and start it |

**Stop the app** at the end: click into its terminal and press Ctrl+C.
:::

:::step{type=predict title="Guess first"}
:::question
You restart the Spring app. Meera sends "What did I just ask you about?" again. What happens?
:::
- [ ] Setu remembers, because Spring saves its beans
- [x] Setu has forgotten the whole conversation
- [ ] The app refuses, because the passenger is unknown
:::explain
The memories lived inside the running program, and the restart cleared them. For a real service, back them with a persistent
`ChatMemoryStore` (a database or Redis), so conversations survive restarts and work across several instances.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does the API key come from in the Spring app?
:::
- [x] From an environment variable
- [ ] From a line in the Java code
- [ ] From OpenAI, at the first call
:::explain
`application.properties` holds only the placeholder `${OPENAI_API_KEY}`. Spring reads the variable when the app starts. In
production it comes from the environment or a secret manager, never from a committed file.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which beans does @AiService wire automatically?
:::
- [ ] Only the `ChatModel`, and nothing else
- [ ] Every bean in the application, as a tool
- [x] The AI parts it finds in the application
:::explain
A `ChatModel`, and also a `ChatMemoryProvider`, tools or a retriever, if the application defines them. Tools are found only when
you mark them (chapter 19).
:::
:::

:::step{type=deep-dive title="Go deeper: Setu as a production service"}
**Streaming over HTTP.** Return `Flux<String>` from an AI Service method (with the reactive module) or use an
`SseEmitter`, so the website shows chapter 16's word-by-word answers.

**Validation and limits.** Validate `ChatRequest` (message length, a known passenger id) before calling the model; a
length limit is also the first guardrail (chapter 25).

**Rate limits.** One user can cost real money in a loop. Limit requests per passenger, as the LabBox gateway does.

**Observability.** The module `langchain4j-micrometer-metrics` has a ready listener that turns every model call into metrics
(tokens, time) for Spring Boot's Actuator. The starters do not add it by themselves. Chapter 26 shows how such a listener works.
:::

:::step{type=recap}
You can now:

- configure a LangChain4j model in Spring Boot with `langchain4j.open-ai.chat-model.*` properties;
- turn an interface into an injectable bean with `@AiService`, wired with a model and a memory provider;
- expose an AI Service as a JSON endpoint with `@PostMapping` and `@RequestBody`;
- explain what restarts do to in-memory conversations.

That is the end of Part 3. Next, chapter 19: tools. Setu stops guessing and starts asking your Java code for real
timetables, fares and dates.

:::photo{src="/lesson-images/langchain4j/l4j-18-notes.webp" alt="Sketchnote, Setu as a web API (Spring Boot and the LangChain4j starters): The starter builds the model from properties and turns an @AiService interface into a Spring bean you inject anywhere. The flow: POST /chat JSON, SetuController, @AiService bean, JSON reply. What we found: Meera's follow-up came from her own memory; Ravi got nothing of Meera's; no @AiService: the app fails to start; no @RequestBody: a null passenger, error 500." ai="true"}
One page of notes for this chapter.
:::
:::
