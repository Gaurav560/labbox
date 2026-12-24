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

Two usual slips:

- forgetting `@RequestBody`. Spring then looks for `passenger` in the address instead of the JSON, finds nothing, and the
  passenger is `null`. You see a 500 error, and in the program's log "The value of parameter 'passenger' annotated with
  @MemoryId in method 'chat' must not be null".
- returning Setu's answer alone, as a `String`. The program runs, but the caller gets plain text and not the JSON of the table.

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

**But nobody checks who is asking.** The passenger is only a word in the request, and your second command was the proof: it said
"meera", and got Meera's conversation. Anyone can type that word. So on a real website the name never comes from the body. The
passenger logs in first, and the controller takes the name from the login (the session, or a signed token). Here it stands in
the body only to keep the example small.

Read Meera's first answer once more, though: "a scenic ride along the coast". Setu has never
seen a description of the Konkan Breeze; that is a friendly guess, chapter 11's problem in a nicer voice. Part 4 gives
Setu tools to look things up, and the railway's own documents to answer from.

**If something goes wrong:**

| You see | What it means |
|---|---|
| `curl: (7) Failed to connect to localhost port 8080` | The app is not running. Start it in the first terminal and wait for "Started SetuApplication" |
| `Port 8080 was already in use` | The app still runs in another terminal. Stop it there first |
| an old answer after you changed the code | The app runs the old code until you stop and start it |
| "Setu cannot answer at the moment" | The model did not answer. The app's own terminal says why, in the line with `ModelErrors`: a used-up daily budget, for example. The next step is about this sentence |

**Stop the app** at the end: click into its terminal and press Ctrl+C.
:::

:::step{type=try title="When the model does not answer" file="18-rest-api/src/main/java/com/setu/ModelErrors.java" line="23-29"}
So far the model has always answered. One day it will not: the network is down, the key has expired, an answer takes too long, or
the provider itself has an outage. On 11 December 2024 all of OpenAI's services failed together, and it took more than four hours
until its API worked again for every model. What does a passenger see on Setu's website on such a day?

**Break it on purpose.** Start the app again, this time with a limit that no answer can keep, 200 milliseconds:

```bash run
cd /workspace/18-rest-api && LANGCHAIN4J_OPENAI_CHATMODEL_TIMEOUT=200ms mvn -q spring-boot:run
```

The long name is the property `langchain4j.open-ai.chat-model.timeout`. Spring Boot reads every property from an environment
variable too: in capital letters, with `_` for each dot, and without the dashes.

When the app has started, ask in the second terminal. With `-w`, curl also prints the status and the time:

```bash run
curl -sS -w '\n%{http_code} after %{time_total} s\n' localhost:8080/chat -H "Content-Type: application/json" -d '{"passenger": "meera", "message": "Is the Konkan Breeze a good train for a family?"}'
```

```text
{"message":"Setu cannot answer at the moment. Please try again in a few minutes."}
503 after 2.492824 s
```

No answer, but an honest sentence, after about two and a half seconds. The first terminal is full of new lines now. These three tell
the story:

```text
... dev.langchain4j.internal.RetryUtils : A retriable exception occurred. Remaining retries: 2 of 2
... dev.langchain4j.internal.RetryUtils : A retriable exception occurred. Remaining retries: 1 of 2
... com.setu.ModelErrors                : The model did not answer: dev.langchain4j.exception.TimeoutException: ...
```

1. LangChain4j **tried three times**: the first call and two retries. It pauses before each retry, about half a second before the
   first and three quarters of a second before the second, so that a server in trouble gets a moment of rest.
2. Then it gave up, and the exception came out of `setu.chat(...)`. Your endpoint does not catch it.
3. So Spring looked for a class marked `@RestControllerAdvice`, and in it for a method whose `@ExceptionHandler` names this
   exception. That is `modelDidNotAnswer` in `ModelErrors`. It writes the reason into the log, for you, and gives the passenger one
   kind sentence with the status 503, "service unavailable": the fault is ours, try again later.

Without that class the website gets this, the same as for a bug in your own code:

```json
{"timestamp":"2026-12-24T02:49:01.695Z","status":500,"error":"Internal Server Error","path":"/chat"}
```

We broke Setu in four ways and measured how long the passenger waits:

| What is broken | Tries | The passenger waits | What comes out of `setu.chat(...)` |
|---|---|---|---|
| the answer takes longer than the limit (200 ms) | 3 | 2 seconds (ten requests: 1.9 to 2.4) | LangChain4j's `TimeoutException` |
| no program listens at the model's address | 3 | 2 seconds | Spring's `ResourceAccessException` |
| the key is wrong | 1 | half a second | LangChain4j's `AuthenticationException` |
| a server takes the question and stays silent | 3 | **3 minutes** | LangChain4j's `TimeoutException` |

A wrong key is not tried again: it would be just as wrong the second time. The second row is the reason why `ModelErrors` names
two exceptions. When no connection comes about, LangChain4j passes on the exception of Spring's own HTTP client.

The last row is the dangerous one. Without a limit of your own, LangChain4j waits 60 seconds for an answer, three times. No
passenger does that. Set your own limits, with two more lines in `application.properties`:

```properties
langchain4j.open-ai.chat-model.timeout=10s
langchain4j.open-ai.chat-model.max-retries=1
```

With them, the silent server costs the passenger 21 seconds instead of 182.

**How long is right?** Well above a normal answer, which takes one to two seconds here. A limit close to it is expensive: when you
stop waiting, the model does not stop writing. The gateway's log shows all three answers of our experiment, complete, with 51 to 53
tokens each. Three answers paid for, and the passenger got none.

Stop the app again with Ctrl+C.
:::

:::step{type=predict title="Guess first"}
:::question
You restart the Spring app. Meera sends "What did I just ask you about?" again. What happens?
:::
- [ ] Setu remembers, because Spring saves its beans
- [x] Setu has forgotten the whole conversation
- [ ] The app refuses, because the passenger is unknown
:::explain
The memories lived inside the running program, and the restart cleared them. A `ChatMemoryStore` that writes them down, as in
chapter 17, keeps them. A real service writes them to a database or to Redis, so that several copies of the app share them.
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

**The name from the login.** With Spring Security in the project, an endpoint can ask for the person who is logged in. The body
then holds only the message:

```java
public record Question(String message) {
}

@PostMapping("/chat")
public ChatReply chat(@RequestBody Question question, java.security.Principal user) {
    return new ChatReply(user.getName(), setu.chat(user.getName(), question.message()));
}
```

**Validation and limits.** Look at the message before you call the model: not empty, and not too long. A length limit is also the
first guardrail (chapter 25).

**Rate limits.** One user can cost real money in a loop. Limit the requests of each logged-in passenger, as the LabBox gateway does.

**A second model as the fallback.** A kind sentence is the smallest fallback. A bigger one asks another model, best from
another provider. `ChatModel` is an interface, so you can write one that holds two others:

```java
public record WithFallback(ChatModel first, ChatModel second) implements ChatModel {
    @Override
    public ChatResponse doChat(ChatRequest request) {
        try {
            return first.chat(request);
        } catch (RuntimeException e) {
            return second.chat(request);
        }
    }
}
```

Give it to the AI Service in place of the one model, and nothing else changes. Test your prompts with both models before you
rely on it.

**Observability.** The module `langchain4j-micrometer-metrics` has a ready listener that turns every model call into metrics
(tokens, time) for Spring Boot's Actuator. The starters do not add it by themselves. Chapter 26 shows how such a listener works.
:::

:::step{type=recap}
You can now:

- configure a LangChain4j model in Spring Boot with `langchain4j.open-ai.chat-model.*` properties;
- turn an interface into an injectable bean with `@AiService`, wired with a model and a memory provider;
- expose an AI Service as a JSON endpoint with `@PostMapping` and `@RequestBody`;
- say why a name in the request is no login, and where the name has to come from;
- set a time limit and a number of retries, and answer with 503 and a kind sentence when the model does not answer;
- explain what restarts do to in-memory conversations.

That is the end of Part 3. Next, chapter 19: tools. Setu stops guessing and starts asking your Java code for real
timetables, fares and dates.

:::photo{src="/lesson-images/langchain4j/l4j-18-notes.webp" alt="Sketchnote, Setu as a web API (Spring Boot and the LangChain4j starters): The starter builds the model from properties and turns an @AiService interface into a Spring bean you inject anywhere. The flow: POST /chat JSON, SetuController, @AiService bean, JSON reply. What we found: Meera's follow-up came from her own memory; Ravi got nothing of Meera's; no @AiService: the app fails to start; no @RequestBody: a null passenger, error 500." ai="true"}
One page of notes for this chapter.
:::
:::
