:::step{type=story title="Calling the model for the first time"}
Part 1 showed you what a language model is. Now Setu calls a real one, gpt-6-luna, running in OpenAI's data
centres. Before any library hides the details, you will do it the way every library does it underneath: one HTTP
request, with a JSON body, and one JSON response.

It is worth doing once by hand. When something goes wrong in a real AI application (a timeout, a wrong model name, a
key that does not work, a strange answer), the cause is almost always visible in this one request and response. Once
you have seen them raw, you can read them in any log.

:::mission
Send Setu's first question to a real language model with Java's own `HttpClient`, and read the answer out of the JSON
that comes back.
:::
:::

:::step{type=concept title="A chat completion is an HTTP POST"}
Most language model services speak the same protocol, the one OpenAI introduced: the **Chat Completions API**. A call
is one `POST` to an address ending in `/chat/completions`:

1. **headers**: `Authorization: Bearer <your key>` (who is paying) and `Content-Type: application/json`;
2. **body**: a JSON object with the `model` to use and a list of `messages`, each with a `role` and its `content`;
3. **response**: a JSON object whose `choices[0].message.content` is the answer, plus `usage`, the tokens it cost.

The three roles you will use all course:

| Role | Who writes it | What it is for |
|---|---|---|
| `system` | You, the developer | Instructions: who the assistant is, how to answer, what not to do |
| `user` | The passenger (through your app) | The question |
| `assistant` | The model | Its previous answers, when you send a conversation back (chapter 17) |

:::diagram{name="l4j-http-call"}
This chapter's call, as the program and the gateway's log show it.
:::

In LabBox, the request goes to the **LabBox gateway** instead of straight to OpenAI. The gateway holds the real
OpenAI key, checks your daily budget, logs the call, and forwards it. Your lab machine has two environment variables:
`OPENAI_BASE_URL` (the gateway's address) and `OPENAI_API_KEY` (a key that only works at the gateway, for you, in this
course). In a company the shape is the same: **a real API key never goes into your code**; it lives in an environment
variable or a secret store.
:::

:::step{type=history title="From completions to chat, and an API that became a standard"}
:::before{title="Each model, its own interface"}
Before 2023, every AI service had its own API: different addresses, different JSON, different ideas of what a
"prompt" was. Even OpenAI's own first API, **Completions**, took one long string of text and returned its
continuation, exactly like your bigram model in chapter 3, which made conversations awkward to build.
:::

On **1 March 2023**, three months after ChatGPT, OpenAI opened the model behind it, gpt-3.5-turbo, as the **Chat
Completions API**: a list of messages with roles in, one message out. It was simple, it matched how people used chat
models, and it spread. Today many providers and local model servers offer an "OpenAI-compatible" endpoint with this
exact shape, including Ollama, which you will meet in chapter 24.

:::solved
**One shape for many models.** Because so many services speak this protocol, code that can send this one request can
talk to a large part of the model world, by changing a base URL and a model name.
:::

:::timeline
- **2020** OpenAI's API opens with Completions: text in, text out.
- **2022** ChatGPT, on 30 November.
- **2023** The Chat Completions API, on 1 March: messages with roles.
- **2024** OpenAI-compatible endpoints are everywhere.
:::
:::

:::step{type=example title="Worked example: the request body" file="07-raw-http/src/main/java/com/setu/Http.java" line="26-33"}
`Http.body(question)` is already written. It builds the JSON with Jackson instead of gluing strings, so a question
containing quotes or line breaks is escaped correctly:

```java
ObjectNode body = JSON.createObjectNode();
body.put("model", "ai-chat");
var messages = body.putArray("messages");
messages.addObject().put("role", "system").put("content", SYSTEM);
messages.addObject().put("role", "user").put("content", question);
return body.toString();
```

1. `"model": "ai-chat"` is an alias, a second name: the LabBox gateway sends this request to gpt-6-luna. With OpenAI
   directly, you would write the model's own name, `"gpt-6-luna"`.
2. The system message comes first: Setu's instructions (`SYSTEM`, at the top of the class).
3. The passenger's question is the user message.

Java can send it without any library: `HttpClient` is part of the JDK since Java 11. Here is a different POST, only to read
(it is not in your project): a passenger's five stars, sent to a feedback server.

```java
HttpRequest request = HttpRequest.newBuilder(URI.create("https://example.com/feedback"))
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString("{\"stars\": 5}"))
        .build();
String reply = CLIENT.send(request, HttpResponse.BodyHandlers.ofString()).body();
```

Read it in three parts:

1. **Describe the request.** A builder takes the address (a `URI`), then each header as a name and a value, then the
   method, here `POST`. `BodyPublishers.ofString` says "the body is this text". `build()` finishes the request; nothing
   has been sent yet.
2. **Send it.** `CLIENT.send(...)` opens the connection, sends the request and waits. `BodyHandlers.ofString()` says "give me
   the body of the answer as a text".
3. **Read the answer.** `send` returns an `HttpResponse`: its `statusCode()` says how it went (200 is good), and its `body()` is the
   text the server sent back.
:::

:::step{type=task task=send_request title="Your turn: send the request" file="07-raw-http/src/main/java/com/setu/Http.java" line="35-39"}
Finish `Http.send(baseUrl, apiKey, question)`: send Setu's question to the model's server, and return what the server
sends back. Send it once: every call costs money, here and in all chapters that follow. The feedback request above shows every
tool you need. This is what your request must carry:

| Part | Value |
|---|---|
| method and address | a `POST` to `baseUrl` followed by `/chat/completions` |
| header `Content-Type` | `application/json` |
| header `Authorization` | the word `Bearer`, one space, then the key in `apiKey` |
| body | the JSON that `body(question)` makes |

Return the whole body of the response as a `String`: it is JSON, and the next task takes the answer out of it. Use the
client `CLIENT` from the top of the class. (Why it is not a plain client is the next step's story.)

The usual slip: the key without the word `Bearer`. The server then finds no key at all, and answers with the status `401` and
the message "Invalid lab key. Use the OPENAI_API_KEY (or ANTHROPIC_API_KEY) your lab machine was given."

Press **Check**.
:::

:::step{type=try title="Careful: the HTTP/2 surprise" file="07-raw-http/src/main/java/com/setu/Http.java" line="18-20"}
Why is `CLIENT` not simply `HttpClient.newHttpClient()`? Because the very first run would fail. This is what the same program
prints with the plain client (the error is shortened):

```text
== Response body
Invalid HTTP request received.
[ERROR] Failed to execute goal org.codehaus.mojo:exec-maven-plugin:3.8.0:java (default-cli) on project setu: An exception occurred while executing the Java class. Unrecognized token 'Invalid': was expecting (JSON String, Number, Array, Object or token 'null', 'true' or 'false')
```

Two lessons in one error. First, the server did not answer with JSON at all, and `answer` tried to read the error
text as JSON: always check the status code before you read the body. Second, the cause: by default Java's `HttpClient` asks to
upgrade a plain `http://` connection to HTTP/2, and the gateway's web server answers that with "Invalid HTTP request
received". That is why `CLIENT` asks for HTTP/1.1:

```java
static final HttpClient CLIENT = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).build();
```

This is the kind of detail a library handles for you, and the kind you can only debug if you have seen the raw call.
:::

:::step{type=concept title="Reading the answer out of the response"}
Here is the shape of what comes back (shortened, with short values):

```json
{
  "id": "chatcmpl-...",
  "model": "ai-chat",
  "choices": [
    {
      "index": 0,
      "message": { "role": "assistant", "content": "Hello! We run three trains..." },
      "finish_reason": "stop"
    }
  ],
  "usage": { "prompt_tokens": 47, "completion_tokens": 30, "total_tokens": 77 }
}
```

(The gateway answers with the alias you asked for, `ai-chat`; OpenAI itself would answer with the exact model version.)
`choices` is a list because you can ask for several alternative answers in one call; normally there is one. The
answer is at `choices[0].message.content`: the first element of `choices`, in it the `message`, in it the `content`.

Jackson, the JSON library, turns the text into a **tree** you can walk down with `path`: a name takes a field, and a number
takes an element of a list. At the end you ask for the value in the type you want. Two other values of the same response,
only to read:

```java
JsonNode root = JSON.readTree(responseJson);
int total = root.path("usage").path("total_tokens").asInt();                    // 77
String why = root.path("choices").path(0).path("finish_reason").asString();     // stop
```

`path` never throws an exception: a missing field gives a "missing node", and `asString()` of a missing node is an empty text. That is
safer than `get` when a server sends something unexpected, but it also means that a wrong name gives you an empty text
and no error.
:::

:::step{type=task task=read_answer title="Your turn: read the answer" file="07-raw-http/src/main/java/com/setu/Http.java" line="41-44"}
Finish `Http.answer(responseJson)`: from the whole JSON response, return only the text the model wrote. It is at
`choices[0].message.content`. For the response above, that is `Hello! We run three trains...`, as a plain `String`: no quotes
around it, and real line breaks where the JSON has `\n`.

The usual slip: forgetting that `choices` is a list. `path("message")` on a list finds nothing, and the answer comes back as
an empty text, with no error.

Now run it. The program asks the model one question and prints the request, the response and the answer:

```bash run
cd /workspace/07-raw-http && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="A real model answers"}
Here is one run. Yours prints the same three parts; the words of the answer, the `id` and the numbers will differ a little.

```text
$ mvn -q compile exec:java
== Request body
{"model":"ai-chat","messages":[{"role":"system","content":"You are Setu, the help desk assistant of Sahyadri Rail, a small hill railway between Pune, Lonavala, Karjat and Ratnagiri. Answer passengers in at most three short sentences."},{"role":"user","content":"Hello! Which trains do you run?"}]}

== Response body
{"id":"chatcmpl-EyNchx2BRF9g7p0WfonCOSN58QLWm","object":"chat.completion","created":1798059195,"model":"ai-chat","choices":[{"index":0,"message":{"role":"assistant","content":"Sahyadri Rail runs trains between Pune, Lonavala, Karjat, and Ratnagiri. Tell me your route, and I can help you find the right train.","refusal":null,"annotations":[]},"finish_reason":"stop"}],"usage":{"prompt_tokens":61,"completion_tokens":40,"total_tokens":101,...},"service_tier":"default","system_fingerprint":null}

== The answer
Sahyadri Rail runs trains between Pune, Lonavala, Karjat, and Ratnagiri. Tell me your route, and I can help you find the right train.
```

That is a complete conversation with gpt-6-luna, nothing hidden (the `...` stands for more details about the tokens). Read the
response from left to right: the answer (`content`), why it stopped (`finish_reason: stop`: it finished its answer), and what
it cost (`usage`: 61 tokens in, 40 out). The system message made it speak for Sahyadri Rail, in short sentences, as told.

But look at what it did with the question. "Which trains do you run?" asks for trains, and the answer names four **stations**:
the four from the system message. It names no train, because it has never seen Sahyadri Rail's timetable. Everything this
model knows about the railway is what your request said. Chapter 11 is about what models do when they do not know, and
how to stop them inventing.

Inside your lab, `lab requests --last` shows the same call from the gateway's side:

```bash run
lab requests --last
```

```text
2026-12-23 20:53:16 UTC  ai-chat -> openai/gpt-6-luna  61 in, 40 out

--- request ---
{"model": "ai-chat", "messages": [{"role": "system", "content": "You are Setu, ..."}, {"role": "user", "content": "Hello! Which trains do you run?"}], "max_tokens": 1024}

--- response ---
{"id": "chatcmpl-EyNchx2BRF9g7p0WfonCOSN58QLWm", "object": "chat.completion", "created": 1798059195, "model": "gpt-6-luna", ...}
```

Two differences are worth noticing. The gateway answered your program with the alias, `"model": "ai-chat"`, but its log shows the
real model, `gpt-6-luna`. And it added `"max_tokens": 1024` to the request, a safety limit on the answer's length that every
LabBox call gets.
:::

:::step{type=predict title="Guess first"}
:::question
You change `"model": "ai-chat"` to `"model": "gpt-99"`. What happens?
:::
- [ ] The gateway takes the model with the closest name
- [ ] The call succeeds, but the answer is an empty text
- [x] The server answers with an error status
:::explain
The server cannot guess. The gateway answers with the status `400` and the message "Unknown model 'gpt-99'. Labs use model
aliases: ai-chat, ...". Your code must check the status code before reading `choices`: a real client turns an error status
into a clear exception. LangChain4j does this for you from chapter 9.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does the API key belong?
:::
- [x] In an environment variable or a secret store
- [ ] In the source code, so that the app works anywhere
- [ ] In the system message, next to the instructions
:::explain
Code is copied, committed and shared; a key in it leaks. LabBox goes one step further: your key only works at the
gateway, so even printing it exposes nothing valuable.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why build the body with Jackson instead of `"{\"content\": \"" + question + "\"}"`?
:::
- [ ] Jackson sends the request faster than a glued string
- [x] A quote in the question would break the glued JSON
- [ ] OpenAI accepts only JSON that was made by a library
:::explain
A passenger typing `my "big" bag` would end the string early, and the server would reject the request. A JSON library
escapes everything correctly. It also keeps the passenger's text inside its own message: with glued strings, somebody
could close the quote and add a system message of their own.
:::
:::

:::step{type=deep-dive title="Go deeper: what a production client adds"}
**Timeouts.** A model can take many seconds for a long answer. Set a connect timeout and a request timeout, and decide
what Setu says when they expire.

**Retries.** Servers answer `429 Too Many Requests` or `5xx` now and then. A good client retries a few times with a
growing wait (exponential backoff), and never retries a request that changed something.

**Status codes.** `401` means a bad key, `404` usually a wrong model name, `400` a malformed body, `429` too many
requests or no budget left. Turning these into clear messages saves hours of debugging.

Every one of these is built into LangChain4j's `OpenAiChatModel` (chapter 9): `timeout(...)`, `maxRetries(...)`, and
exceptions with the server's message.
:::

:::step{type=recap}
You can now:

- explain a chat completion: a POST with a key, a JSON body of messages with roles, and a JSON answer;
- call a real language model with Java's `HttpClient` and read the answer with Jackson;
- say why API keys live outside the code, and what the gateway does;
- read a raw response: model, content, finish reason and usage.

Next, chapter 8: the same call with OpenAI's official Java SDK, which gives you typed classes instead of JSON.

:::photo{src="/lesson-images/langchain4j/l4j-07-notes.webp" alt="Sketchnote, A model call is HTTP (one POST, JSON in, JSON out): Calling a language model is one HTTP POST: a key in a header, the model and messages in the body, the answer in the JSON reply. The flow: JSON body, POST with the key, Gateway, gpt-4o-mini, choices[0] answer. What we found: Java's default client tried HTTP/2 and failed; no Bearer: 401, invalid key; gpt-99: 400, unknown model; check the status before reading the body." ai="true"}
One page of notes for this chapter. (It was drawn when the course still used an older model, gpt-4o-mini. Everything else on it is the same.)
:::
:::
