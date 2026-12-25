:::step{type=story title="Less JSON, more Java"}
Chapter 7 worked, but look at what it took: a JSON body built field by field, a path through `choices[0].message.content`
typed as strings, and nothing to stop you misspelling `"mesages"`. The compiler could not help you, because to Java
it was all just text.

OpenAI publishes an official **Java SDK** for its API: Java classes for every request and response, with builders, so
the compiler checks your request and your IDE completes it. Setu makes the same call again, the typed way.

:::mission
Create an OpenAI client pointed at the LabBox gateway, and ask Setu's question with typed request and response
classes.
:::
:::

:::step{type=concept title="A client, parameters, a completion"}
The SDK (`com.openai:openai-java`) has three pieces you will use:

| Piece | Class | What it does |
|---|---|---|
| The client | `OpenAIClient`, built with `OpenAIOkHttpClient.builder()` | Holds the base URL, the key, timeouts and retries; one per application |
| The request | `ChatCompletionCreateParams` | A typed request: `.model(...)`, `.addSystemMessage(...)`, `.addUserMessage(...)` |
| The response | `ChatCompletion` | The JSON of chapter 7 as Java objects: a list of choices, in each a message, in it the content |

The call itself reads like the API's address: `client.chat().completions().create(params)` sends a POST to
`/chat/completions`. Underneath it is exactly chapter 7's request; you can see the same JSON in `lab requests`.

Three details to know before you write the call:

1. **Optional.** A response comes from another computer, so any field in it can be missing. Version 5 of the SDK, which this
   course uses, says so in its types: a getter returns an `Optional`, a box that holds one value or nothing. `choices()`
   gives an `Optional<List<Choice>>`, not the list.
2. **`...OrThrow()`.** Most getters have a second form for a field that must be there: `choicesOrThrow()` gives the list
   itself, `messageOrThrow()` the message, and a clear exception if it is missing. For the text of a message, stay with
   `content()`: a message may have no text (when the model asks to call a tool instead, chapter 19), and that is no error.
   `orElse("")` gives the text, or an empty text when there is none.
3. **From the environment.** `OpenAIOkHttpClient.fromEnv()` reads `OPENAI_API_KEY` and `OPENAI_BASE_URL` by itself.
   Your task passes them in explicitly, so the check can point the client at a test server.

Much code on the web is still written for version 4, where `choices()` was the list. In version 5,
`completion.choices().get(0)` does not compile: "method get in class java.util.Optional<T> cannot be applied to given types".
When you see that message, use the `...OrThrow()` form.

**Check yourself:** why does a whole application usually share one client? (It holds a connection pool and settings;
creating one per request wastes connections and time.)
:::

:::step{type=history title="SDKs generated from the API"}
For years, Java developers called OpenAI through community libraries, each covering part of the API and each a little
behind the latest models. In **2024** OpenAI began publishing an official Java SDK, generated from the machine-readable
description of its API (an OpenAPI specification), so every new endpoint and field appears in Java at the same time as
in Python and JavaScript.

:::before{title="Hand-written clients"}
Hand-written clients lag the API, differ in naming, and break in different ways when the API changes. Every team
re-learned the same JSON.
:::

:::solved
**Typed and current.** A generated SDK gives typed classes for the whole API, kept up to date automatically. Its
limit is the other side of the same coin: it speaks only OpenAI's API. Switching to another provider means rewriting
the calls, which is the problem LangChain4j solves in the next chapter.
:::
:::

:::step{type=example title="Worked example: a client for another service" file="08-openai-sdk/src/main/java/com/setu/Sdk.java" line="16-19"}
Every builder in the SDK follows the same pattern: start with `builder()`, set what you need, end with `build()`.
Here is a client with a timeout and fewer retries, only to read (it is not in your project):

```java
OpenAIClient client = OpenAIOkHttpClient.builder()
        .baseUrl("https://api.openai.com/v1")
        .apiKey(System.getenv("OPENAI_API_KEY"))
        .timeout(Duration.ofSeconds(30))
        .maxRetries(1)
        .build();
```

For Setu the base URL is the gateway's, which `Setu.java` reads from `OPENAI_BASE_URL`. A base URL is the address of
the API without the endpoint: the SDK adds `/chat/completions` itself.

A request is built the same way. This one is not Setu's either: a small translator, which then prints two facts about the response.

```java
ChatCompletionCreateParams params = ChatCompletionCreateParams.builder()
        .model("ai-chat")
        .addSystemMessage("Translate the user's sentence into Marathi. Answer with the translation only.")
        .addUserMessage("The train is ten minutes late.")
        .build();
ChatCompletion completion = client.chat().completions().create(params);
System.out.println("why it stopped: " + completion.choicesOrThrow().get(0).finishReasonOrThrow());
System.out.println("tokens: " + completion.usage().orElseThrow().totalTokensOrThrow());
```

It prints:

```text
why it stopped: stop
tokens: 47
```

Read the last lines from left to right, with chapter 7's JSON in mind: the list of choices, its first element (number 0), and in
it the finish reason. The `usage` stands beside the choices, so it is asked for on `completion` itself.
:::

:::step{type=task task=sdk_client title="Your turn: the client" file="08-openai-sdk/src/main/java/com/setu/Sdk.java" line="16-19"}
Finish `Sdk.client(baseUrl, apiKey)`: return an `OpenAIClient` whose requests go to the server at `baseUrl`, with the key
`apiKey`. Setu needs no other setting. The first builder above shows the pattern.

The usual slip: adding `/chat/completions` to the base URL. The SDK adds that path itself, so the request
goes to `.../chat/completions/chat/completions`, which does not exist. Hand `baseUrl` to the builder as it is.

Press **Check**.
:::

:::step{type=task task=sdk_ask title="Your turn: ask the question" file="08-openai-sdk/src/main/java/com/setu/Sdk.java" line="21-26"}
Finish `Sdk.ask(client, question)`. It sends one request to the model `ai-chat`: Setu's instructions (`SYSTEM`) as the system
message, then the passenger's question, unchanged, as the user message. What it returns:

| The first choice's message | `ask` returns |
|---|---|
| has a text | that text, as a plain `String` |
| has no text | `""`, an empty text, and no exception |

Only a missing text becomes `""`. An error of the server, such as a wrong key, stays an exception: an empty answer would hide it.

The translator above shows the request. The way to the text is new: from the first choice go to its message, and from the message
to its content.

Two usual slips:

- `.content().get()`. It works for ordinary answers, and throws a `NoSuchElementException` the first time a message has no
  text.
- a line copied from the web, `completion.choices().get(0).message()...`. Most examples there are for version 4 of the SDK, and
  here they do not compile. Version 5 needs the `...OrThrow()` form from the start of this chapter.

Then run it:

```bash run
cd /workspace/08-openai-sdk && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="The same answer, typed"}
Two runs, one after the other. Your words will differ:

```text
$ mvn -q compile exec:java
Sahyadri Rail runs trains between Pune, Lonavala, Karjat, and Ratnagiri. Which route are you interested in?
$ mvn -q compile exec:java
Hello! Sahyadri Rail runs trains between Pune, Lonavala, Karjat, and Ratnagiri. Please tell me your starting point and destination, and I can help narrow down the route.
```

The same question as chapter 7, with not a line of JSON in your code. The two answers differ, because each token is
sampled (chapter 6).

Now look for the name of a train. There is none, although the passenger asked for trains. The model was told about four
stations and not about the timetable, and gpt-6-luna stays with what it was told. That is not something to rely on. When
this chapter was first written, an older model, gpt-4o-mini, answered this same question once with "Popular trains include
the **Sahyadri Express** and the **Hill-View Special**". Sahyadri Rail has no such trains: the older model had invented two
plausible names, politely and with confidence. The new model did not do this in any of our six runs. It still invents other
things: in chapter 11 you will catch it making up a rule, and you will fix it.

Notice also what is still missing. The answer is a plain `String`, the call is OpenAI's own, and to switch Setu to
another provider tomorrow, every line using the SDK would change.
:::

:::step{type=predict title="Guess first"}
:::question
Sahyadri Rail decides to try a model from another company. How much of `Sdk.java` survives?
:::
- [ ] All of it: every model speaks the same API
- [x] Little: its classes belong to OpenAI's SDK
- [ ] Everything but the line with the model name
:::explain
Provider SDKs tie your code to the provider. Another company means another SDK, or an endpoint that imitates OpenAI's. That
helps for simple calls, but features differ. LangChain4j's `ChatModel` interface (chapter 9) keeps your code the same across
20+ providers.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `content()` return an `Optional`?
:::
- [x] A message may have no text, only a tool request
- [ ] The network may fail while the answer is read
- [ ] The answer may be longer than a `String` can be
:::explain
A missing value is part of the API, not an error, so the type says so. Network failures are exceptions.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `OpenAIOkHttpClient.fromEnv()` read?
:::
- [ ] A file with the key in your home folder
- [ ] Nothing: it connects without any key at all
- [x] Environment variables with key and address
:::explain
`OPENAI_API_KEY` and `OPENAI_BASE_URL`, for example. Configuration from the environment keeps keys out of code and lets the
same program talk to OpenAI, a gateway, or a test server.
:::
:::

:::step{type=deep-dive title="Go deeper: what the SDK offers beyond chat"}
**Every endpoint.** Embeddings, images, audio, files, moderation and the newer Responses API all have typed classes.

**Async and streaming.** `client.async()` returns futures; streaming methods give you chunks as the model writes
them (chapter 16 does this with LangChain4j).

**Raw responses.** `client.chat().completions().withRawResponse()` gives the HTTP headers too, including rate-limit
headers, useful for monitoring.

**When to use it.** If you only ever call OpenAI and want every newest feature on day one, the official SDK is a fine
choice. LangChain4j even has an integration built on it, `langchain4j-open-ai-official`. For an application that may
change providers or needs memory, tools, retrieval and agents, a framework saves you writing all of that yourself.
:::

:::step{type=recap}
You can now:

- create an OpenAI client with the official Java SDK, pointed at any compatible base URL;
- send a typed chat completion request and read the answer;
- explain why provider SDKs tie your code to one provider.

Next, chapter 9: LangChain4j. One `ChatModel` interface for every provider, and Setu's first LangChain4j app.

:::photo{src="/lesson-images/langchain4j/l4j-08-notes.webp" alt="Sketchnote, The OpenAI Java SDK (the same call, with typed classes): Java classes for every request and answer, so the compiler checks your call. The request sent is the one from chapter 7. The flow: OpenAIClient, ChatCompletionCreateParams, create(params), content(): Optional. What we found: two runs, two different answers; once it invented two train names; content() is empty when a tool is called; it ties your code to one provider." ai="true"}
One page of notes for this chapter. (The two invented train names came from the course's older model, gpt-4o-mini.)
:::
:::
