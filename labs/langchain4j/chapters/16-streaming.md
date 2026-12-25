:::step{type=story title="Two seconds of nothing"}
Sahyadri Rail put Setu on a test page and watched real passengers use it. They typed a question, pressed Enter, and
stared at an empty box for two or three seconds. Some pressed Enter again. Some left. The answer was good; the wait
felt broken.

ChatGPT never feels like that, because its answers appear word by word while the model is still writing. Chapter 6
explained why that is possible: a model produces one token at a time. **Streaming** sends each piece to you as soon as
it exists, so the first words appear after about a second, and the passenger reads while the rest arrives.

Text that arrives a piece at a time is older than chat. Teleprinters such as the **Teletype Model 33** (1963) printed each character the moment it came down the line, about ten a second, and early computer users read every answer that way.

:::photo{src="/lesson-images/langchain4j/teletype-model-33.webp" alt="A 1975 Altair 8800 computer with a row of switches and lights, next to a beige Teletype Model 33 with a keyboard and a roll of paper" credit="Tim Colegrove" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AAltair_8800_and_Model_33_ASR_Teletype.jpg"}
An Altair 8800 and a Teletype Model 33, which printed output one character at a time.
:::
:::mission
Stream an answer piece by piece with a `StreamingChatModel`, then make a streaming AI Service that returns a
`TokenStream`.
:::
:::

:::step{type=concept title="A streaming model and its three callbacks"}
For streaming, LangChain4j has a separate interface, `StreamingChatModel`, built like the chat model:

```java
StreamingChatModel model = OpenAiStreamingChatModel.builder()
        .baseUrl(baseUrl).apiKey(apiKey).modelName("ai-chat").build();
```

Its `chat` method returns nothing; instead you give it a **handler** with callbacks, and LangChain4j calls them as
pieces arrive, on another thread:

| Callback | When | Typical job |
|---|---|---|
| `onPartialResponse(String)` | Each new piece of text (often one token) | Show it on screen |
| `onCompleteResponse(ChatResponse)` | Once, when the answer is complete | Save it; read the token usage |
| `onError(Throwable)` | If anything fails | Tell the user, log it |

Because the callbacks happen later, on another thread, your method cannot simply `return` the answer. The standard
Java tool for "a result that arrives later" is `CompletableFuture`: an empty box that somebody fills later. A small example
(only to read):

```java
CompletableFuture<String> later = new CompletableFuture<>();   // the box, still empty
new Thread(() -> later.complete("done")).start();              // another thread fills it
System.out.println(later.get());                               // waits until it is filled, then prints: done
```

`complete(value)` fills the box with a result. `completeExceptionally(error)` fills it with an error, and then `get()` throws an
exception instead of returning. If nobody ever calls one of the two, `get()` waits forever.

A streaming method does the same: it creates the future, returns it at once, and the callbacks fill it when the answer is
complete or when something has failed.

Underneath, the server keeps the HTTP response open and sends lines of **Server-Sent Events**: `data: {...one
piece...}`, again and again, ending with `data: [DONE]`.

:::diagram{name="l4j-streaming"}
The measured run below: the first piece after 1,116 ms, all 39 after 1,576 ms.
:::
:::

:::step{type=example title="Worked example: a handler for printing" file="16-streaming/src/main/java/com/setu/Streams.java" line="26-31"}
For quick experiments, LangChain4j has a one-line handler (only to read; it is not in your project):

```java
import static dev.langchain4j.model.LambdaStreamingResponseHandler.onPartialResponse;

model.chat("Tell me about the Bhor Ghat", onPartialResponse(System.out::print));
```

It prints each piece as it arrives and ignores the end and errors, which is exactly why it is only for experiments.
Your task writes the full handler, an anonymous class implementing `StreamingChatResponseHandler`:

```java
model.chat(question, new StreamingChatResponseHandler() {
    @Override
    public void onPartialResponse(String partialResponse) { ... }
    @Override
    public void onCompleteResponse(ChatResponse completeResponse) { ... }
    @Override
    public void onError(Throwable error) { ... }
});
```
:::

:::step{type=task task=stream_tokens title="Your turn: stream with a handler" file="16-streaming/src/main/java/com/setu/Streams.java" line="26-31"}
Finish `Streams.stream(model, question, onToken)`. It asks the model and returns a `CompletableFuture<ChatResponse>` at once, before
the answer is there. Then your handler does the rest:

| What happens | What your handler does |
|---|---|
| a piece of text arrives | hands it to `onToken` (a `Consumer`: call its method `accept`) |
| the answer is complete | the future gets the whole `ChatResponse` |
| the call fails | the future gets the error, so that nobody waits forever |

The handler's outline is in the example above; the future's two methods are in the concept before it.

The usual slip: leaving `onError` empty, because everything works without it. The first time the server answers with an error,
nobody fills the future, and the program waits forever.

(The program `Setu.java` needs the next task too. Run now, it streams the first answer and then waits for a second one that
never comes. `Ctrl+C` stops it.)

Press **Check**.
:::

:::step{type=concept title="Streaming AI Services: TokenStream" file="16-streaming/src/main/java/com/setu/StreamingAssistant.java" line="7-11"}
An AI Service streams when its method returns `TokenStream`:

```java
public interface StreamingAssistant {
    @SystemMessage(fromResource = "setu-system.txt")
    TokenStream chat(String question);
}
```

Create it with a `StreamingChatModel`: `AiServices.create(StreamingAssistant.class, streamingModel)`. Calling `chat`
does **not** call the model yet; it returns a `TokenStream`, a description of the stream you can attach callbacks to,
in a fluent style:

```java
setu.chat(question)
        .onPartialResponse(...)
        .onCompleteResponse(...)
        .onError(...)
        .start();      // nothing happens until start()
```

Forgetting `start()` is the classic mistake: everything compiles, and nothing ever arrives.
:::

:::step{type=task task=token_stream title="Your turn: a streaming AI Service" file="16-streaming/src/main/java/com/setu/Streams.java" line="33-37"}
Finish `Streams.ask(setu, question, onToken)`. It keeps the same promise with the AI Service: each piece goes to `onToken`, and the
future that you return gets the **text** of the whole answer at the end (a `String` this time), or the error if the call
fails. `onCompleteResponse` gives you a `ChatResponse`; the text is in its `aiMessage()`.

Two usual slips:

- No `start()`, the one the concept warned about. Everything compiles, and the future is never filled.
- Filling the future in `onPartialResponse`. A future takes only one value, so the caller gets the first piece instead of the
  whole answer.

Now run it. The program streams one answer with your handler, each piece in brackets, and a second one through the AI Service:

```bash run
cd /workspace/16-streaming && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Watching the model write"}
One real run. Your pieces and times will differ:

```text
$ mvn -q compile exec:java
[Tr][ains][ slow][ down][ on][ a][ g][hat][ because][ steep][ gradients][ and][ sharp][ curves][ make][ it][ harder][ to][ control][ speed][ and][ maintain][ traction][.][ Lower][ speeds][ also][ reduce][ strain][ on][ the][ brakes][ and][ help][ keep][ the][ train][ safe][.]
39 pieces; first after 1116 ms, all after 1576 ms
Sahyadri Rail runs trains between Pune, Lonavala, Karjat, and Ratnagiri. Which route would you like to travel?
(110 characters)
```

The brackets show each piece exactly as it arrived: mostly one token each (`[ g][hat]` is the word "ghat" split by the
tokenizer, as in chapter 4).

The numbers are the point of this chapter. The **first piece arrived after 1,116 ms**, the whole answer after 1,576 ms. For two
short sentences that is a small win: most of the time passes before the model writes its first word. The longer the answer, the
more streaming helps. We also asked for about 300 words on how a train climbs a ghat, three times:

| Run | First piece | Whole answer |
|---|---|---|
| 1 | 833 ms | 3,658 ms |
| 2 | 903 ms | 3,867 ms |
| 3 | 1,050 ms | 4,174 ms |

Without streaming, the passenger would stare at an empty box for four seconds. With it, they start reading after one. The total
time is the same; the wait you **feel** is a quarter.
:::

:::step{type=predict title="Guess first"}
:::question
Does streaming make the whole answer arrive sooner?
:::
- [ ] Yes: the model writes faster when it streams
- [ ] No: the whole answer takes about twice as long
- [x] No: only the first words arrive sooner
:::explain
The model writes at the same speed either way. Streaming changes when you see the words: time to first token is what
users feel, total time is what the model needs.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Your streaming AI Service compiles and runs, but nothing ever prints. What did you forget?
:::
- [ ] The system message in the interface
- [x] The call of `start()` on the stream
- [ ] A larger limit for the output tokens
:::explain
A TokenStream is only a description until start() is called.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where do you read the token usage of a streamed answer?
:::
- [x] In the response that `onCompleteResponse` gets
- [ ] In each partial response, added up by your code
- [ ] Nowhere: a streamed answer has no token usage
:::explain
The complete response carries the metadata of chapter 12, so streaming costs nothing in observability.
:::
:::

:::step{type=deep-dive title="Go deeper: streaming in a web app"}
**To the browser.** A Spring controller can return the tokens as Server-Sent Events (`SseEmitter`, or a `Flux<String>`
from an AI Service method with the reactive module), and the page appends each piece as it arrives.

**Threads.** Callbacks run on LangChain4j's HTTP threads. Do quick work there (print, send to a socket); hand anything
slow to your own executor.

**Cancelling.** If the passenger closes the page, stop paying for tokens nobody will read. The callback has a second form,
`onPartialResponse(PartialResponse piece, PartialResponseContext context)`, and `context.streamingHandle().cancel()` stops the
stream.

**Errors mid-stream.** A connection can drop after half an answer. Decide what the user sees: the half answer with a
note, or a retry.
:::

:::step{type=recap}
You can now:

- stream an answer with a `StreamingChatModel` and a `StreamingChatResponseHandler`;
- return a result that arrives later with `CompletableFuture`;
- build a streaming AI Service that returns a `TokenStream`, and remember `start()`;
- explain time to first token, and why streaming feels faster without being faster.

Next, chapter 17: memory. Setu remembers what each passenger said earlier in the conversation.

:::photo{src="/lesson-images/langchain4j/l4j-16-notes.webp" alt="Sketchnote, Streaming (show each piece as it arrives): The model writes one token at a time. Streaming hands you each piece at once, so the reader starts before the answer ends. The flow: Question, StreamingChatModel, onPartialResponse, onCompleteResponse. What we measured: first piece after 905 ms, all after 2103 ms; same total time, less waiting; a TokenStream does nothing until start(); token usage arrives in onCompleteResponse." ai="true"}
One page of notes for this chapter. (Its two times are from an older run with gpt-4o-mini; the newer ones stand above.)
:::
:::
