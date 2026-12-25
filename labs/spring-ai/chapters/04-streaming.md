:::step{type=story title="Two seconds of nothing"}
The lobby screen is live, and the museum's team watched visitors use it. A boy asked for a long explanation of the
rainbow, and then stared at an empty box. Two seconds passed. He pressed the button again. Then he walked away, a moment
before the answer appeared.

The model writes its answer **one token at a time**, and the first words exist after about one second. But `.call()`
waits until the **last** token before handing anything over. Streaming hands over each piece the moment it exists, so text
starts to appear much earlier and grows as the visitor reads, exactly as in ChatGPT.

Old news tickers printed the news onto paper tape as it arrived over the wire, letter by letter, long before the
whole story was in: the reader started reading at once.

:::photo{src="/lesson-images/spring-ai/ticker-tape.webp" alt="A brass and black stock ticker machine under glass, with a roll of paper tape beside its printing wheel" credit="H. Zimmer" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Edison_Stock_Telegraph_Ticker.jpg"}
A stock ticker: the news, printed as it arrives.
:::

:::mission
Stream Atlas's answers to the screen as they are written, and mark clearly when an answer is complete.
:::
:::

:::step{type=concept title="Waiting for all of it, or showing it as it comes"}
Here is what two answers cost in time. We measured them with this course's model, streamed, three times each:

| The answer | First words after | Last word after |
|---|---|---|
| How a rainbow forms, in about 120 words | 0.8 to 0.9 seconds | 1.8 to 2.9 seconds |
| "Explain black holes in detail" (chapter 1's long answer) | 0.8 to 0.9 seconds | 7.3 to 7.8 seconds |

With streaming the visitor starts to read after less than one second. With `.call()` the visitor sees **nothing** until the
last word is written: two seconds for the rainbow, more than seven for the black holes. The total is about the same. What
changes is how long the screen stays empty, and that is what people feel. The longer the answer, the bigger the gain.

(The times move with the provider's load: on a slower moment the first words of the rainbow took 1.6 seconds.) A
well-known rule of thumb in usability (Jakob Nielsen, 1993) says that about one second is the limit for a person's flow of
thought to stay uninterrupted, and about ten seconds the limit for keeping their attention.

:::diagram{name="ai-streaming"}
One streamed answer on a time line. With call(), the same answer would appear all at once, at the end.
:::

**Check yourself:** does streaming make the model write faster? (No. The same tokens take the same time. Streaming only
lets the visitor read the first ones while the rest are written.)
:::

:::step{type=concept title="Server-sent events and Flux"}
To send an answer in pieces over HTTP, the server keeps the response open and writes each piece when it is ready. The
simplest standard for that is **server-sent events** (SSE): a response of type `text/event-stream`, made of small
blocks of text, each ending with an empty line. Each block starts with `data:` and a space, then the piece:

```text
data: The

data:  sky

data:  is

```

(Two spaces before "sky": one belongs to the format, one is the token's own space before the word.)

Every browser understands it (with an `EventSource` in the page's JavaScript), and so does curl.

On the Java side, a stream of values that arrive over time is a **`Flux`**, from the Reactor library that Spring uses:
think of a `List` whose elements turn up one by one. Spring AI gives you the answer as a `Flux<String>`:

```java
Flux<String> story = chat.prompt()
        .user("Tell me a short story about the Moon.")
        .stream()       // the pieces, as they are written
        .content();     // only their text
```

`.stream()` stands where `.call()` stood. Like `.call()`, it only chooses the way. The request is sent when somebody starts
to read the `Flux`, and in a web application Spring does that for you: with `produces = text/event-stream` on the method,
Spring MVC reads the `Flux` that your controller returns, writes each piece to the client as an SSE `data:` block the
moment it arrives, and closes the response when the `Flux` is complete.
:::

:::step{type=task task=stream_answer title="Your turn: stream the answer" file="04-streaming/src/main/java/com/atlas/StreamController.java" line="32"}
In `04-streaming`, make `GET /stream?q=...` answer the visitor's question as a stream, instead of returning the
placeholder.

- The question from the parameter `q` goes to the model as the user message, in one request: every request costs money.
- The method already promises a `Flux<String>` and an event stream (`produces = TEXT_EVENT_STREAM_VALUE`). So give back
  the pieces exactly as the model sends them.

The usual slip: getting the complete answer with `.call().content()` and wrapping it in `Flux.just(...)`. It compiles, but
the whole answer arrives as one event, after the full wait.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/04-streaming && mvn -q -o spring-boot:run
```

Then watch the answer arrive in Terminal 2:

```bash run
curl -sSN "localhost:8080/stream?q=Why%20is%20the%20sky%20blue%3F"
```

(`-N` tells curl not to wait and collect the response: it prints every piece as it comes.) Press **Check**.
:::

:::step{type=try title="What the pieces look like"}
These are the first pieces of a real streamed answer:

```text
data: The

data:  sky

data:  looks

data:  blue

data:  because

data:  air

data:  scat

data: ters

data:  blue

```

Each piece is one token: mostly a word with its space in front, and sometimes only a part of a word. Look at ` scat` and
`ters`: together they make "scatters". The second one has no space in front of it. So a page adds no spaces of its own. It
joins the pieces exactly as they come, and the visitor sees a sentence grow. (Your own answer will be worded differently.)

Now measure the gain on your own machine:

```bash run
curl -sSN -o /dev/null -w 'first words after %{time_starttransfer}s, all after %{time_total}s\n' "localhost:8080/stream?q=Explain%20in%20about%20120%20words%20how%20a%20rainbow%20forms."
```

(`-o /dev/null` throws the answer away, and `-w` prints the two times when the answer is complete: until the first byte
came, and until the last.) One of our runs:

```text
first words after 0.832399s, all after 1.783412s
```
:::

:::step{type=example title="Worked example: naming the events"}
A page that shows a streamed answer has one more question: **when is it finished?** When the stream closes, sure, but
a closed connection can also mean a network problem. Clear streams say it explicitly with a last event. SSE events can
have a **name**, given on an `event:` line before the data:

```text
event:token
data:  blue

event:done
data: 

```

Spring builds such events with `ServerSentEvent`. The text goes into `builder(...)`, the name into `event(...)`:

```java
ServerSentEvent.builder("Hello").event("greeting").build()
```

And a `Flux` can be turned into another `Flux` piece by piece with **`map`**, and extended with **`concatWith`**.
`Flux.just(...)` makes a small `Flux` from values that you already have:

```java
Flux<String> words = Flux.just("Hello", " world");
Flux<String> shouted = words.map(w -> w.toUpperCase());           // "HELLO", " WORLD"
Flux<String> finished = shouted.concatWith(Flux.just("!"));       // "HELLO", " WORLD", "!"
```

`map` changes each element as it passes; `concatWith` adds more elements after the last one. Both work while the
elements are still arriving: nothing waits for the whole stream.
:::

:::step{type=task task=stream_events title="Your turn: token events and a done event" file="04-streaming/src/main/java/com/atlas/StreamController.java" line="39"}
Finish `GET /stream/events?q=...`. It asks the model the visitor's question, once, and streams the answer as named events:

- every piece of the answer is one event named **`token`**, with the unchanged piece as its data;
- after the last piece comes exactly one event named **`done`**, with an empty text (`""`) as its data.

You have all the parts: the stream of the first task, an event with a name, `map` for "every piece", and `concatWith` for
"after the last one".

The usual slips:

- Leaving out the name: a page that listens for `token` events hears nothing.
- Sending `done` for every piece: it belongs behind the whole stream, not into the step that changes the pieces.
- A `done` event without any data. A browser throws an event away that has no `data:` line, and the page never hears it.
  An empty text is enough.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/04-streaming && mvn -q -o spring-boot:run
```

and look at the end of a stream in Terminal 2:

```bash run
curl -sSN "localhost:8080/stream/events?q=Why%20is%20the%20sky%20blue%3F" | tail -9
```

Press **Check**.
:::

:::step{type=try title="The end of a stream"}
The last lines of a real stream:

```text
$ curl -sSN "localhost:8080/stream/events?q=Why%20is%20the%20sky%20blue%3F" | tail -9
event:token
data:  sky

event:token
data: .

event:done
data: 

```

A page can now handle the two kinds separately. This is the JavaScript for it:

```javascript
const source = new EventSource("/stream/events?q=" + encodeURIComponent(question));
source.addEventListener("token", event => answerBox.textContent += event.data);
source.addEventListener("done", () => source.close());
```

**The last line saves money.** An `EventSource` takes every closed connection for an accident, waits about three seconds,
and connects again. Here that means: it asks the model the same question again. We opened a page without that line in Chrome
and waited 20 seconds. The model had been asked five times, and the box said "Saturn is a planet with rings.Saturn has
rings.Saturn is a planet with rings." and so on. With `source.close()` on `done`, it was asked once.

So the `done` event does two jobs: it tells the page that the answer is complete, and it gives the page the right moment to
hang up.
:::

:::step{type=predict title="Guess first"}
:::question
In `.stream().content().map(...)`, when does `map` run for the first piece?
:::
- [x] As soon as that first piece arrives
- [ ] When the whole answer has arrived, for all pieces together
- [ ] Never: `map` works on lists, and a `Flux` is not a list
:::explain
`Flux` operators work on each element as it flows past. That is what lets the first words reach the visitor while the
model is still writing the rest.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `curl` need `-N` to show a stream piece by piece?
:::
- [ ] Without it, curl refuses answers of the type `text/event-stream`
- [ ] It asks the server to stream instead of sending one whole answer
- [x] Without it, curl collects the output and prints it in larger chunks
:::explain
The server streams either way; `-N` turns off curl's own buffering so you see each piece arrive.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Streaming and `.call()` need about the same time for a long answer. What does streaming improve?
:::
- [ ] The total time: the model writes faster when its pieces are read at once
- [x] The empty wait: the visitor sees the first words much earlier
- [ ] The price: pieces of an answer are billed as fewer output tokens
:::explain
Same tokens, same price, similar total time. Streaming shortens the empty wait, from the whole answer to the first
token, and that is what makes an assistant feel quick.
:::
:::

:::step{type=deep-dive title="Go deeper: what streaming changes in your code"}
**Usage arrives at the end.** When streaming, the token counts come with the last chunk, if the request asks for them
(`stream_options.include_usage` in OpenAI's format). The LabBox gateway always asks. So its log, which you see with
`lab requests`, showed 99 tokens in and 41 out for one of our streamed answers. Use `.stream().chatResponse()` instead of
`.content()` to see every chunk's metadata.

**Errors arrive late too.** With `.call()`, a failure is an exception before anything is sent. With streaming, the
response may already have started when something fails; a `done` or `error` event lets the page tell "complete" from
"broken". `Flux` has `onErrorResume` for sending a friendly error event.

**Threads.** Spring MVC hands a returned `Flux` to an asynchronous response, so a waiting stream does not hold a
request thread. Applications that stream to thousands of people at once often use Spring WebFlux, which is built entirely
on `Flux` and on `Mono`, its little brother for at most one value. With Java's virtual threads
(`spring.threads.virtual.enabled=true`), plain blocking code scales well too.

**WebSockets?** SSE sends in one direction, server to browser, over plain HTTP, through proxies and with automatic
reconnection. WebSockets are two-way, for chats where both sides send all the time. For streaming answers, SSE is the
usual choice: OpenAI's own API streams its answers this way.
:::

:::step{type=recap}
You can now:

- explain why streaming makes an assistant feel fast: the first token instead of the last;
- stream an answer with `.stream().content()` and return the `Flux<String>` as `text/event-stream`;
- read server-sent events (`data:`, `event:`) and build named ones with `ServerSentEvent`;
- transform and extend a stream with `map` and `concatWith`, and mark the end with a `done` event.

Next, chapter 5: answers as data, so Atlas can plan a tour that the website shows as a real list of stops.

:::photo{src="/lesson-images/spring-ai/springai-04-notes.webp" alt="Sketchnote, Streaming answers (stream(), Flux and server-sent events): The model writes one token at a time. Streaming sends each piece as soon as it exists, so the screen is not empty while the rest is written. The flow: Question, .stream().content(), Flux of pieces, data: blocks, Words appear. What we measured: first words after about 1 second; the whole answer after about 2 seconds; same tokens, same price: only the wait changes; a done event says the answer is complete." ai="true"}
One page of notes for this chapter.
:::
:::
