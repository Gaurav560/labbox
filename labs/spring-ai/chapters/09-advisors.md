:::step{type=story title="The same change, everywhere at once"}
Two requests arrive on the same morning. Mr. Kulkarni from finance wants a meter: how many model calls Atlas makes each
day, and how many tokens they use, for every endpoint. And the education team wants Atlas to answer in Marathi or Hindi
when a visitor picks a language on the screen.

You could add a few lines to every controller method. Atlas already has `/ask`, `/explain`, `/tour`, `/suggest` and
`/chat`, and it will have more. Copying the same lines into each one is how bugs are born: one endpoint is forgotten, one
counts twice.

You have already used the better way without writing it yourself. The session memory of chapter 6 is an **advisor**: code that
wraps **every** call a `ChatClient` makes. So is the loop that runs the tools of chapter 7, and later in this course the search in
documents and the guardrails are advisors, too. This chapter writes two of your own.

Canal locks work like a chain of advisors: a boat passes through each one in order, and each lock does one job to it
on the way up, and again on the way down. This flight of five locks lifts boats from Loch Ness at Fort Augustus, in
Scotland.

:::photo{src="/lesson-images/spring-ai/canal-locks.webp" alt="A flight of canal locks climbing between grassy banks and white railings, with stone houses and green hills behind" credit="Jim Osley" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Fort_Augustus_,_flight_of_locks,_Caledonian_Canal_-_geograph.org.uk_-_7480800.jpg"}
The flight of locks at Fort Augustus, Caledonian Canal.
:::

:::mission
Write an advisor that meters every model call and its tokens, and one that makes Atlas answer in the visitor's
language.
:::
:::

:::step{type=concept title="A chain around every call"}
When you call `chat.prompt()...call()`, the request does not go straight to the model. It passes through a **chain of
advisors**, in order, and the answer comes back through the same chain, in reverse:

:::diagram{name="ai-advisor-chain"}
This chapter's two advisors around one call, as boxes inside boxes: the request goes in, and the response comes back out the
same way.
:::

Each advisor can:

- **look at or change the request** before passing it on (add a system line, add retrieved documents, add history);
- **look at or change the response** on the way back (count tokens, log, check the answer);
- or **stop the chain** and answer by itself (a guardrail that refuses, a cache that already knows the answer).

The order is decided by `getOrder()`: lower numbers run first on the way in (and last on the way out). Advisors with the same
number run in no fixed order. Both of ours have 0, because it does not matter here which of them comes first. Spring AI's own
tool loop and session memory stand in the same chain, with very low numbers, so they come before ours.

The name comes from Spring itself: since Spring 1.0 (2004), Spring's aspect-oriented programming has used "advice" for code that runs
around a method call, the same idea used for transactions and security in every Spring app. Spring AI applies it to
model calls.

**Check yourself:** which kind of advisor could stop the chain and answer without calling the model? (A guardrail
refusing a question, or a cache returning a saved answer.)
:::

:::step{type=example title="Worked example: a CallAdvisor" file="09-advisors/src/main/java/com/atlas/UsageAdvisor.java" line="30"}
An advisor that wraps the whole call implements **`CallAdvisor`**. Its one important method receives the request and
the rest of the chain:

```java
@Override
public ChatClientResponse adviseCall(ChatClientRequest request, CallAdvisorChain chain) {
    long start = System.nanoTime();                       // before: on the way in
    ChatClientResponse response = chain.nextCall(request); // the rest of the chain, and the model
    long ms = (System.nanoTime() - start) / 1_000_000;    // after: on the way back
    log.info("model call took {} ms", ms);
    return response;
}
```

1. Everything before `chain.nextCall(request)` happens on the way in.
2. `chain.nextCall(request)` passes the request on, and returns the response once everything after this advisor
   (other advisors, then the model) has finished. **Forget it, and the model is never called.**
3. Everything after it happens on the way back, with the response in hand:
   `response.chatResponse().getMetadata().getUsage()` holds the tokens, as in chapter 3.
4. The advisor returns the response, so that the advisor before it, and in the end the controller, gets the answer.

`getName()` gives the advisor a name for logs; `getOrder()` its place in the chain. Register it on the `ChatClient`
with `defaultAdvisors(...)`, and every call has it: the controller in `09-advisors` already does that.
:::

:::step{type=task task=usage_advisor title="Your turn: a token meter" file="09-advisors/src/main/java/com/atlas/UsageAdvisor.java" line="31"}
The meter of `09-advisors` always shows zero, because `UsageAdvisor.adviseCall` only passes the request on. Make it count:

- every answer that comes back adds 1 to `calls`;
- and its **total** tokens, in and out together, go into `tokens`;
- the visitor still gets the answer.

`calls` and `tokens` are of the type `AtomicLong`: a number that many requests can change at the same moment without losing a
count. This is how it works:

```java
AtomicLong visitors = new AtomicLong();
visitors.incrementAndGet();      // 1 more: now 1
visitors.addAndGet(25);          // 25 more: now 26
```

The usual slips:

- Reading the tokens before `chain.nextCall`. There is no response yet, so there are no tokens to read.
- Writing `chain.nextCall(request)` twice, once to count and once in the `return` line. A chain can run only once. The visitor
  gets a status 500, and Terminal 1 shows "No CallAdvisors available to execute". Keep the response in a variable.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/09-advisors && mvn -q -o spring-boot:run
```

Ask a question in Terminal 2, and read the meter:

```bash run
curl -sS -G localhost:8080/ask --data-urlencode "q=Why does the Foucault pendulum turn?"; echo
curl -sS localhost:8080/meter; echo
```

After one question the meter shows 1 call and its tokens, about 140. Press **Check**.
:::

:::step{type=concept title="BaseAdvisor: before and after"}
Many advisors only need to change the request on the way in, or the response on the way out. **`BaseAdvisor`** splits
`adviseCall` into two simpler methods, and calls the chain for you:

```java
public class ReReadingAdvisor implements BaseAdvisor {
    @Override
    public ChatClientRequest before(ChatClientRequest request, AdvisorChain chain) {
        String q = request.prompt().getUserMessage().getText();
        return request.mutate()
                .prompt(request.prompt().augmentUserMessage(q + "\nRead the question again: " + q))
                .build();
    }

    @Override
    public ChatClientResponse after(ChatClientResponse response, AdvisorChain chain) {
        return response;
    }

    @Override
    public int getOrder() { return 0; }
}
```

(This is a shorter form of an example in Spring AI's documentation. Repeating the question can help a model to reason better.)
Two things to know:

- Requests and prompts are **immutable**: they never change, you make a changed copy. `request.mutate()` gives a builder for
  such a copy, and `prompt.augmentUserMessage(...)` or `prompt.augmentSystemMessage(...)` returns a new prompt with one
  message changed.
- An advisor gets per-request information through the **advisor context**: the controller sets it with
  `.advisors(a -> a.param("language", "Marathi"))`, and the advisor reads `request.context().get("language")`.
:::

:::step{type=task task=language_advisor title="Your turn: answer in the visitor's language" file="09-advisors/src/main/java/com/atlas/LanguageAdvisor.java" line="17"}
Finish `LanguageAdvisor.before`. When the request's context has a `language`, Atlas's system message gets one more line at its
**end**: `Answer in Marathi.` for Marathi, `Answer in Hindi.` for Hindi, and so on. Without a language, nothing changes.

- The controller puts the language into the context already. Its key is the constant `LANGUAGE`.
- Atlas's own rules must stay: who it is, three short sentences, never invent facts.

To change a message, you give `augmentSystemMessage` a small function: it receives the current message and returns the new one.
This example puts a line **in front of** the system text, for one special day:

```java
Prompt changed = request.prompt().augmentSystemMessage(system -> system.mutate()
        .text("Today is the museum's birthday.\n" + system.getText())
        .build());
return request.mutate().prompt(changed).build();
```

(`Prompt` comes from the package `org.springframework.ai.chat.prompt`. Its import stands at the top of your file.)

The usual slips:

- Giving it only a text, as in `augmentSystemMessage("Today is the museum's birthday.")`. That compiles too, but it **replaces** the
  whole system message, and Atlas forgets its own rules.
- Building the changed copy and then returning the old `request`. The change is lost, and no error tells you.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/09-advisors && mvn -q -o spring-boot:run
```

Ask in Terminal 2:

```bash run
curl -sS -G localhost:8080/ask --data-urlencode "q=Why does the Foucault pendulum turn?" --data-urlencode lang=Marathi; echo
```

Press **Check**.
:::

:::step{type=try title="One question, three languages"}
Both advisors are in place. Ask the same question in three languages, and read the meter:

```bash run
for lang in English Marathi Hindi; do echo "[$lang]"; curl -sS -G localhost:8080/ask --data-urlencode "q=Why does the Foucault pendulum turn?" --data-urlencode lang=$lang; echo; done
curl -sS localhost:8080/meter; echo
```

Ours, just after a start. Your words will differ, your meter still counts the question from the last step, and its two numbers can
stand in another order:

```text
[English]
A Foucault pendulum seems to turn because Earth rotates beneath it. Its swing keeps nearly the same direction in space, while the floor and people around it move with Earth.
[Marathi]
फूको लंबक वळत असल्यासारखा दिसतो, कारण पृथ्वी त्याच्या खाली फिरत असते. लंबकाची हालचाल मात्र जागेच्या संदर्भात जवळजवळ स्थिर राहते.
[Hindi]
फूको पेंडुलम इसलिए घूमता हुआ दिखता है क्योंकि पृथ्वी उसके नीचे घूमती रहती है। पेंडुलम की झूलने की दिशा लगभग स्थिर रहती है, जबकि पृथ्वी का घूमना उसे अलग-अलग दिशा में दिखाता है।
{"calls":3,"tokens":470}
```

One line, added by one advisor, and Atlas speaks three languages. The meter counted all three calls. Look at the system message
of the last one with `lab requests --last`: it ends with "Answer in Hindi."

Do not trust a language that you cannot read. In another run the Marathi answer called the plane in which the pendulum swings
its "मैदान", and that is a playing field. A model has read far more English than Marathi, so let native speakers test the answers
before visitors get them.
:::

:::step{type=try title="Test it without a model" file="09-advisors/src/test/java/com/atlas/AdvisorsTest.java" line="26"}
Both advisors work today. Will they still work next month, when somebody tidies up the code? You could ask your three
questions again by hand. But every answer costs tokens and a second or two, and its words are new each time. A test needs the
opposite: free, quick, and always the same.

Here is the trick. An advisor does not care **who** answers. `ChatModel` is an interface with one method to fill in, so a few
lines of Java can play the model:

```java
private final ChatModel fakeModel = prompt -> {
    sent.add(prompt);
    return new ChatResponse(
            List.of(new Generation(new AssistantMessage("We open at ten."))),
            ChatResponseMetadata.builder().usage(new DefaultUsage(100, 20)).build());
};
```

This model remembers what it was asked, always says the same, and always claims 100 tokens in and 20 out.
`ChatClient.builder(fakeModel)` builds a normal `ChatClient` around it, and your real advisors stand in its chain.

`AdvisorsTest.java` is already in your folder, with three tests:

- two questions, and the meter shows 2 calls and 240 tokens;
- a language is given, and the rules and the language both reach the model;
- no language is given, and the system message stays as it was.

Stop the app with **Ctrl+C** (the tests do not need it), and run them:

```bash run
cd /workspace/09-advisors && mvn -q -o test && echo "all tests pass"
```

```text
all tests pass
```

Four seconds, and not one token. Now break the meter on purpose. In `UsageAdvisor.java`, count only `usage.getPromptTokens()`
instead of the total, and run the same command again. The important lines:

```text
[ERROR] com.atlas.AdvisorsTest.theMeterCountsCallsAndTokens -- Time elapsed: 0.005 s <<< FAILURE!
org.opentest4j.AssertionFailedError: expected: <240> but was: <200>
```

No visitor would ever have noticed this slip. The finance office would have missed the price of every answer, and output
tokens are the expensive ones. Put `getTotalTokens()` back, and run the tests once more.

**What a fake model can tell you, and what it cannot:**

| Question | How to test it |
|---|---|
| Does my code send the right request, and count and pass on the answer correctly? | a fake model, with every build |
| Does the model then do what the request says? | the real model and a list of questions: chapter 16 |
| Does my code work with a real database? | the database itself, started by the test: *Testcontainers* |

**Check** works with the first kind. It starts your app next to a small fake model, looks at the requests, and never spends a
token.

**Testcontainers** is a library for the third row. It starts a program such as PostgreSQL in a Docker container before the tests,
and throws the container away after them. With the annotation `@ServiceConnection` your app finds the address by itself. Spring
AI's module `spring-ai-spring-boot-testcontainers` does the same for Ollama, Qdrant and others. It needs Docker, so it is for
your own computer and not for this lab machine. You will want it when your vectors live in a database (chapter 12).
:::

:::step{type=predict title="Guess first"}
:::question
Your `UsageAdvisor` forgets to call `chain.nextCall(request)` and returns `null`. What happens to `/ask`?
:::
- [ ] Atlas still answers, and only the meter stays at zero
- [x] The model is never called, and `/ask` fails with an error
- [ ] Spring AI skips the broken advisor and calls the model
:::explain
An advisor is part of the path to the model. Each one must pass the request on, unless it means to stop the chain and
answer itself (then it must return a real response). We tried it: `/ask` answered with a 500 error, the app's terminal showed a
`NullPointerException` that ends with `because "chatClientResponse" is null`, and the gateway saw no model call.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Two advisors have orders 0 and 100. Which sees the request first, and which sees the response first?
:::
- [ ] Order 0 sees the request first, and the response first, too
- [ ] Order 100 sees the request first, and order 0 the response
- [x] Order 0 sees the request first, and order 100 the response
:::explain
The chain is like nested boxes: the outer advisor (lower order) is entered first and left last.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why use an advisor for the language line instead of adding it in each controller method?
:::
- [x] One advisor wraps every call, so no endpoint can be forgotten
- [ ] The line is then sent only once, so it costs fewer tokens in the long run
- [ ] A controller method has no way to change the system message of a request
:::explain
Cross-cutting concerns (metering, logging, language, safety) belong in one place. The same reasoning made Spring's
`@Transactional` and security filters what they are.
:::
:::

:::step{type=deep-dive title="Go deeper: streaming advisors and recursive advisors"}
**Inside or outside the tool loop.** The tool loop of chapter 7 is an advisor with a very low number, so an advisor with order 0
sits inside it and runs again for every round. We put this chapter's meter into the app of chapter 7 and asked about Saturday's
seats: one question, and the meter showed 4 calls and 1,808 tokens. For a meter of model calls that is right. An advisor that
should run once per question needs an order below `ToolCallingAdvisor.DEFAULT_ORDER`.

**Streaming.** `CallAdvisor` wraps `.call()` only, so our meter misses every streamed answer of chapter 4. For those, let
`UsageAdvisor` implement `StreamAdvisor` too, with this second method:

```java
@Override
public Flux<ChatClientResponse> adviseStream(ChatClientRequest request, StreamAdvisorChain chain) {
    return new ChatClientMessageAggregator().aggregateChatClientResponse(chain.nextStream(request), whole -> {
        calls.incrementAndGet();
        tokens.addAndGet(whole.chatResponse().getMetadata().getUsage().getTotalTokens());
    });
}
```

A streamed answer comes in pieces. `ChatClientMessageAggregator` passes each piece on at once, and gives you the whole answer
after the last one. We asked one streamed question with this method in place, and the meter showed 1 call and 137 tokens. (The
imports: `StreamAdvisor` and its chain stand in the same package as `CallAdvisor`, the aggregator in
`org.springframework.ai.chat.client`, and `Flux` in `reactor.core.publisher`. A `BaseAdvisor` needs nothing extra: its `before`
and `after` work for both kinds of call.)

**Recursive advisors.** An advisor may call the rest of the chain more than once: Spring AI's tool-calling loop does
this (model, tool, model again), and so does the structured-output validation advisor of chapter 5 (ask, validate,
ask again with the error). Each round needs a fresh copy of the chain, which `chain.copy(this)` makes. Spring AI calls these
**recursive advisors**; they need care, because every round costs a model call.

**Built-in advisors you have met or will meet:** the session advisors (chapter 6), `SimpleLoggerAdvisor` (logs
every request and response; chapter 18 explains why to keep personal data out of logs), `QuestionAnswerAdvisor` and `RetrievalAugmentationAdvisor` (chapter 14), `SafeGuardAdvisor` (chapter 17), and
the tool-calling advisor that runs every chapter 7 tool.
:::

:::step{type=recap}
You can now:

- explain the advisor chain: requests go in through each advisor by order, responses come back in reverse;
- write a `CallAdvisor` that wraps every call, and pass the request on with `chain.nextCall(request)`;
- write a `BaseAdvisor` that changes the request with `mutate()` and `augmentSystemMessage(...)`;
- pass per-request data to advisors through the advisor context;
- test your advisors with a fake `ChatModel` of a few lines, in seconds and without a token.

Next, chapter 10: the Model Context Protocol, so other AI applications can use Atlas's tools.

:::photo{src="/lesson-images/spring-ai/springai-09-notes.webp" alt="Sketchnote, Advisors (code around every model call): An advisor wraps every call a ChatClient makes. It can change the request on the way in and read the response on the way back. The flow: Request, UsageAdvisor, LanguageAdvisor, Model, Response back out. What we found: one advisor made Atlas answer in Marathi and Hindi; the meter counted 3 calls, 463 tokens; no chain.nextCall: the call fails; add to the system message, never replace it." ai="true"}
One page of notes for this chapter. (Its token count is from the older model.)
:::
:::
