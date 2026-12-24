:::step{type=story title="How is Setu doing?"}
A week after launch, two questions arrive on the same morning. Finance asks: "How many model calls did Setu make
yesterday, and what did they cost?" And a developer asks: "I shortened the system message. Is Setu still as good?"

Nobody can answer either. The first needs **observability**: seeing what the application does while it runs. The
second needs **evaluation**: a repeatable measure of answer quality, so a change can be compared with the version
before it. Ordinary unit tests cannot do this on their own, because a model's answers are not fixed.

LangChain4j gives you the hook for the first, a **chat model listener**, and the second is a small amount of plain
Java that you will write: a **golden set** of questions with answers you know are right.

:::mission
Count every call and token with a `ChatModelListener`, and score Setu against six golden questions.
:::
:::

:::step{type=history title="From logs to traces to evals"}
:::before{title="Reading log files"}
For decades, knowing what a server did meant searching its log files. When one request passed through ten services,
nobody could follow it from start to end.
:::

"Observability" is a word from control theory (Rudolf Kálmán, **1960**): how well you can tell a system's inner state
from its outputs. Software borrowed it in the 2010s. Google's **Site Reliability Engineering** book (**2016**) made
monitoring a discipline, and **OpenTelemetry** (**2019**), formed by merging OpenTracing and OpenCensus, became the
standard way to record metrics and traces. In **2024** OpenTelemetry added conventions for generative AI: model
name, input tokens and output tokens for every call.

Quality needed something new. When OpenAI released GPT-4 in **March 2023** it also open-sourced **OpenAI Evals**, a
framework for scoring models on sets of questions with known answers. Teams building on models adopted the same
idea for their own apps, under the name **evals**.

:::solved
**Numbers instead of impressions.** Listeners give cost and traffic; a golden set gives a quality score. Together
they turn "I think it is fine" into "100% of the golden set, $0.33 a day".
:::

:::timeline
- **1960** Kálmán defines observability for control systems.
- **2016** Google's SRE book.
- **2019** OpenTelemetry.
- **2023** OpenAI Evals; evals become a practice.
- **2024** OpenTelemetry conventions for generative AI.
:::

**Rudolf Kálmán**, who defined observability for control systems in 1960, photographed in 2008 when he received the Charles Stark Draper Prize for his work.

:::photo{src="/lesson-images/langchain4j/rudolf-kalman.webp" alt="Rudolf Kalman in 2008, white-haired, in a dark suit and patterned tie, in front of a blue wall" credit="ETH-Bibliothek Zurich, Image Archive" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AETH-BIB-Kalman%2C_Rudolf_E._%281930-2016%29-HK_04-01925.jpg"}
Rudolf Kálmán in 2008.
:::
:::

:::step{type=concept title="A listener sees every call" file="26-observability/src/main/java/com/setu/Models.java" line="15-22"}
A `ChatModelListener` has three methods, all optional:

| Method | Called | You get (from the context) |
|---|---|---|
| `onRequest` | Before each call | `chatRequest()`: the messages, the tools, the parameters |
| `onResponse` | After each answer | `chatResponse()`: the answer and its `metadata()`, with `tokenUsage()` and the finish reason |
| `onError` | When a call fails | `error()`: the exception, for example a rate limit |

Every context also has `attributes()`, a map shared between `onRequest` and `onResponse` of the same call. This listener, only
to read, uses it to measure how long each call takes:

```java
public class Stopwatch implements ChatModelListener {
    @Override
    public void onRequest(ChatModelRequestContext context) {
        context.attributes().put("start", System.nanoTime());
    }

    @Override
    public void onResponse(ChatModelResponseContext context) {
        long start = (long) context.attributes().get("start");
        System.out.println((System.nanoTime() - start) / 1_000_000 + " ms, finish reason: "
                + context.chatResponse().metadata().finishReason());
    }
}
```

For one question it printed `1088 ms, finish reason: STOP`.

You attach listeners where the model is built, with `.listeners(List.of(new Stopwatch()))` on the builder, so **nothing else
in Setu changes**. `Models.chatModel(baseUrl, apiKey, listeners...)` already does this for the listeners you give it. A listener
sees every call, including the ones that AI Services make for tools, which your own code never sees directly.

One more thing before you write yours. A website answers many passengers at once, on many threads, and all of them report to
the same listener. An ordinary `int` can lose a count when two threads add to it at the same moment. An `AtomicInteger` cannot:
`incrementAndGet()` adds one, `addAndGet(n)` adds `n`.
:::

:::step{type=task task=usage_listener title="Your turn: count calls and tokens" file="26-observability/src/main/java/com/setu/UsageLog.java" line="15-19"}
`UsageLog` has three counters, `calls`, `inputTokens` and `outputTokens`, and nobody counts anything yet. Fill
`onResponse`, so that after **every** answer

- `calls` is one higher,
- the tokens of the question are added to `inputTokens`,
- the tokens of the answer are added to `outputTokens`.

After two questions with 42 tokens in and 8 tokens out each, the counters must say 2, 84 and 16. Some servers send no token
counts at all. Then `tokenUsage()` is `null`: count the call, and leave the two totals as they are.

The usual slip: writing it in `onRequest`. The project then does not compile, because before the call there is no answer to
count yet:

```text
cannot find symbol
  symbol:   method chatResponse()
  location: variable context of type dev.langchain4j.model.chat.listener.ChatModelRequestContext
```

Press **Check**.
:::

:::step{type=concept title="Testing an app whose answers change"}
How do you test code that calls a model? Two kinds of test, for two different questions:

| Test | Question | Model | Runs |
|---|---|---|---|
| **Unit test with a fake model** | Does my code do the right thing with an answer? | A fake one with fixed answers | Every build, in milliseconds, free |
| **Eval with a golden set** | Are the answers good? | The real model | Before each change of prompt or model, costs cents |

You have been using the first kind all course: every **Check** you pressed ran your code against a fake
OpenAI-compatible server that returns fixed answers and records every request. That is how the checks know you sent
the system message, or offered the right tools, without paying for a single token. Later in this chapter you run such tests of
your own.

An eval is different: real questions, the real model, and a rule for "right". The simplest rule is that the answer
contains a text that must be there. `Eval.GOLDEN` has six such pairs:

| Question | Must contain |
|---|---|
| When does the Ghat Express leave Pune? | 07:15 |
| How much is a ticket from Pune to Ratnagiri? | 420 |
| On which day does the Konkan Breeze not run? | Tuesday |
| When does the Monsoon Mail reach Karjat? | 18:40 |
| Does a child of 10 pay the full fare? | station office |
| Is there wifi on the Ghat Express? | station office |

Setu's facts answer the first four. The last two they do not answer, and these matter most. The facts say only that children
under 5 travel free; many railways have a cheaper ticket for older children, and nobody told Setu about this one. The right
answer is then "I don't know, please ask the station office". An invented one is wrong, however sure it sounds.

**Choose the text with care.** The third question was once "Does the Konkan Breeze run on Tuesdays?", with the text "not".
Setu answered, five times out of five: "No. The Konkan Breeze runs daily except Tuesday; for more information, ask the station
office." That is right, and it was counted as wrong, because the word "not" is nowhere in it.

The last text was once "don't know". That went well 24 times out of 25. Then the model wrote "I don’t know", with a curly
apostrophe, and Java saw another character: a right answer, counted as wrong. "station office" has no such trap, and the system
message asks for it as well.

The result of an eval is a **share**: right answers divided by all answers. Dividing in Java has a trap. This counts how many
trips were on time (only to read):

```java
int onTime = 0;
for (Trip trip : trips) {
    if (trip.minutesLate() <= 5) {
        onTime++;
    }
}
double share = (double) onTime / trips.size();
```

Without `(double)`, Java divides two whole numbers and drops everything after the point: 5 / 6 is 0.
:::

:::step{type=task task=golden_eval title="Your turn: the golden set" file="26-observability/src/main/java/com/setu/Eval.java" line="23-28"}
`Eval.passRate(assistant, golden)` returns 0. Make it run the exam:

- every question of `golden` goes to the assistant once;
- an answer is right when it contains the text `mustContain`. Capitals must not matter: "FREE" is right for "Free";
- for every wrong answer, print one line that starts with `MISSED:` and shows the question and the answer;
- return the share of right answers, from `0.0` to `1.0`. Three right answers out of four are `0.75`.

To compare without capitals, turn both texts into small letters first: `text.toLowerCase(Locale.ROOT)`. (`Locale.ROOT` makes
that work the same on every computer, whatever its language is.)

The usual slip: dividing the two whole numbers without `(double)`. A result of 5 out of 6 then prints as 0%, and only
a perfect score survives.

Now run it:

```bash run
cd /workspace/26-observability && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="A score, a bill, and a regression caught"}
One real run. Your token counts may differ a little:

```text
golden set: 100% of 6 questions passed
usage: 6 calls, 1418 tokens in, 110 tokens out, $0.000197
```

Six calls for six questions, and the listener counted them without one line of Setu's code knowing. That is $0.000033 for a
question, so 10,000 questions a day cost about $0.33. Notice the ratio as well: 1,418 tokens in and 110 out. Most of what Setu
reads is the system message and the facts, sent again with every question (chapter 12 counted the same thing). An output
token costs five times as much as an input token ($0.50 against $0.10 for a million), but here there are few of them.

Now the developer's change. Open `src/main/resources/setu-system.txt` and take these two sentences out of the first line
(keep a copy, you will put them back):

```text
If the answer is not in the facts below, say "I don't know" and suggest the station office. Never invent times, fares or rules.
```

Save the file and run the same command again:

```text
  MISSED: Does a child of 10 pay the full fare? -> yes. children under 5 travel free, so a 10-year-old pays the full fare.
  MISSED: Is there wifi on the Ghat Express? -> i don’t have information on whether the ghat express offers wi‑fi. it does have a pantry car.
golden set: 67% of 6 questions passed
usage: 6 calls, 1238 tokens in, 110 tokens out, $0.000179
```

:::diagram{name="l4j-eval"}
The full system message against the shortened one, five runs each.
:::

With the full message the score was 100% in ten runs out of ten. With the short one it was 67% in five runs out of five. Now
read the two lines, because they are not the same kind of miss:

- **The first is a real mistake.** Setu has a rule for children under 5 and none for a child of 10. Without the two sentences
  it made one up, and said it with confidence. A family would have paid too much, or argued at the counter.
- **The second is only new wording.** "I don’t have information" is as honest as "I don't know". But the rule wants the words
  "station office", and the shorter message no longer asks for them. So an honest answer was counted as wrong.

A "contains" rule is crude: it notices every change, and you must read each MISSED line before you decide. Here the decision
is easy. The shorter message saves 180 tokens a run, less than two thousandths of a cent, and it invents a fare rule. Without
the golden set it would have shipped, and the first person to notice would have been a passenger.

Put the two sentences back, and run once more: 100%.
:::

:::step{type=try title="Unit tests that cost nothing" file="26-observability/src/test/java/com/setu/SetuTest.java" line="21-34"}
The golden set asks the real model, so it costs money and time, and nobody runs it after every small change of the code. For the
code there is the other kind of test in the table, the **unit test with a fake model**. `SetuTest.java` has two of them, ready to
run.

They use **JUnit**, the usual test library for Java. A method with `@Test` is one test. `assertEquals(expected, actual)` lets it
fail when the two are different.

The model is replaced by a small class. `ChatModel` is an interface, so any class that can answer a request may stand in for the
real one (such a stand-in is often called a **mock**):

```java
static class FakeModel implements ChatModel {

    ChatRequest asked;

    @Override
    public ChatResponse doChat(ChatRequest request) {
        asked = request;
        return ChatResponse.builder().aiMessage(AiMessage.from("It leaves Pune at 07:15.")).build();
    }
}
```

It gives the same answer to every question, and it keeps the last request, so a test can look at what Setu really sent.
`AiServices.create(Assistant.class, model)` gets this model instead of the real one and does not notice the difference.

| Test | What must be true |
|---|---|
| `theInstructionsGoFirstThenTheQuestion` | The request has the system message first and the passenger's question second, and the model's answer comes back unchanged |
| `oneRightAnswerOutOfTwoIsHalf` | Your `passRate` gives `0.5` when one of two answers is right |

`mvn test` compiles the project and runs the classes in `src/test/java` whose names end with `Test`:

```bash run
cd /workspace/26-observability && mvn test
```

Near the end of the output:

```text
[INFO] Running com.setu.SetuTest
  MISSED: How much is a ticket to Karjat? -> it leaves pune at 07:15.
[INFO] Tests run: 2, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 0.132 s -- in com.setu.SetuTest
```

The `MISSED` line comes from your own `passRate` (yours may look a little different): the fake answer is wrong for the second
question, on purpose. If the test `oneRightAnswerOutOfTwoIsHalf` fails, `passRate` is not finished yet: go back to the task first.

**Now break something.** Open `Assistant.java`, put `//` in front of `@SystemMessage`, save, and run `mvn test` again:

```text
[ERROR] Failures: 
[ERROR]   SetuTest.theInstructionsGoFirstThenTheQuestion:41 Unexpected type, expected: <dev.langchain4j.data.message.SystemMessage> but was: <dev.langchain4j.data.message.UserMessage>
[INFO] 
[ERROR] Tests run: 2, Failures: 1, Errors: 0, Skipped: 0
```

How bad is this slip? Without the system message Setu knows neither the timetable nor its own name, and still nothing crashes.
This is what the real model said to the first golden question, in two runs of the same code:

```text
the ghat express leaves pune at **5:45 p.m.** for mumbai.
the ghat express leaves pune at **5:45 a.m.** for mumbai. train schedules can change, so check the latest timetable before travelling.
```

The right answer is 07:15, to Karjat. The golden set notices it as well (0%), but only when somebody runs it. The unit test
noticed it in a few hundredths of a second, without one call. Take the `//` away again.

**What these tests cannot see.** Take the two sentences out of `setu-system.txt` once more, and both tests stay green. A system
message still goes out, and the fake model gives its one answer whatever the message says. That the answers got worse, only the
golden set shows. So a team needs both: unit tests for the code, at every build, and the golden set before each change of the
prompt or the model.

**Write one yourself.** Capitals must not matter in `passRate`. Add this test below the other two, before the last `}`:

```java
    @Test
    void capitalsDoNotMatter() {
        List<Eval.Golden> golden = List.of(new Eval.Golden("When does the Ghat Express leave Pune?", "PUNE"));

        assertEquals(1.0, Eval.passRate(setu, golden));
    }
```

`mvn test` now says `Tests run: 3, Failures: 0`. If you ever lose one `toLowerCase` in `passRate`, this test says so at once:
`expected: <1.0> but was: <0.0>`.

You need not write the fake model yourself in every project. LangChain4j has one in the module `langchain4j-test` (still marked
experimental): `MockChatModel.thatResponds("It leaves Pune at 07:15.")` answers one request with this text. It can also ask for a
tool or fail, so you can test your tools and your error handling the same way.
:::

:::step{type=predict title="Guess first"}
:::question
You switch Setu to a cheaper model. Which test tells you whether the answers got worse?
:::
- [x] The golden set, run on the real new model
- [ ] The unit tests with the fake model, run once more
- [ ] No test can: answers change, so they cannot be measured
:::explain
The fake model returns fixed answers, so it tests your code, not the model. Only an eval on the real model measures
answer quality.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Setu gets a tool, and a passenger asks one question that needs it. The listener counts two calls. Why?
:::
- [ ] A listener is called once for the request and once for the answer
- [ ] The first call failed, and LangChain4j tried again
- [x] The model was asked twice: before the tool ran, and after it
:::explain
The first call returns a request for the tool. LangChain4j runs the tool and calls the model again with its result. Your code
made one call to `chat`, and the bill has two.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The golden set passes 100%. Is Setu correct?
:::
- [ ] Yes: the answers have been proven by a test
- [x] For these six questions; other questions were not tested
- [ ] No: a test with a real model says nothing at all
:::explain
A golden set is a sample. A bigger and more varied set gives more confidence. Add every real question that went wrong in
production, so the same mistake cannot return.
:::
:::

:::step{type=deep-dive title="Go deeper: observability for real"}
**Metrics.** The module `langchain4j-micrometer-metrics` has a ready listener, `MicrometerMetricsChatModelListener`, which
records the tokens and the duration of every call as Micrometer metrics. You add the module and the listener yourself; then
the numbers appear in Prometheus and Grafana like any other metric of a Spring Boot app.

**AI Service events.** Besides model listeners, LangChain4j can report AI Service events: when a service call
starts and completes, retrieves content, runs a tool or a guardrail, or fails. Each has its own class in the package
`dev.langchain4j.observability.api.event`. Useful to see a whole conversation, not only model calls.

**LLM as a judge.** "Contains 07:15" works for facts. For tone or completeness, teams ask a second model to grade
the answer against a rubric. It costs calls and can be wrong itself; check its grades against yours on a sample.

**Logging prompts.** `.logRequests(true)` on a model builder logs every request. Useful in development; in
production remember that prompts contain what passengers typed (chapter 25's phone numbers).
:::

:::step{type=recap}
You can now:

- attach a `ChatModelListener` and read requests, responses, token usage and errors;
- write a JUnit test with a fake model, and tell which mistakes it finds and which only an eval with the real model finds;
- score an assistant against a golden set and catch a regression before it ships;
- read cost from token counts.

Next, chapter 27: agents. AI Services that work together, each with one job.

:::photo{src="/lesson-images/langchain4j/l4j-26-notes.webp" alt="Handwritten notes titled Observability and evals, numbers not impressions: a ChatModelListener sees every model call and its tokens, and a golden set is a list of real questions with a word the right answer must contain; ask the six golden questions, the listener counts calls and tokens, check each answer, pass rate and cost, read every MISSED line; full prompt 6 of 6 at 1,418 tokens in; with two rules removed 5 of 6 in all four runs, and two of those runs invented no wi-fi; a fake model tests your code, an eval tests answers" ai="true"}
One page of notes for this chapter. (Its counts are from an older model, which invented "no wi-fi" when the two rules were
gone. The current one invents a fare rule instead.)
:::
:::
