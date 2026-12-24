:::step{type=story title="The same question, a different answer"}
The railway's announcement team tried Setu and loved it: ask for a monsoon slogan and you get a fresh one every time.
The ticket office tried it too and was worried: ask Setu twice to describe a journey, and the two answers
were worded differently, and once it rambled for a whole paragraph.

Both teams had met a setting. The first one you know: in chapter 6 you built softmax with a temperature, and a chat API
gives you that same knob. The announcement team wants it high, the ticket office wants it at zero. The second is the length
of an answer, and the ticket office wants it short. This chapter sets both from LangChain4j, once for a model, or just for
one request.

:::mission
Build a steady model for the ticket office, and cap the length of one answer with a request-level parameter.
:::
:::

:::step{type=concept title="The usual knobs of a chat model"}
| Parameter | What it controls | Typical values |
|---|---|---|
| `temperature` | How random the choice of each token is (chapter 6) | 0 for facts and data; 0.7 to 1 for writing; up to 2 |
| `topP` | Sample only from the likeliest tokens that together make up this share of the probability | 1.0 (off); 0.9 trims the long tail |
| `topK` | Sample only from this many of the likeliest tokens | e.g. 40; OpenAI's models do not have it |
| `maxOutputTokens` | The most tokens the answer may have; the model stops there | 100 to 500 for chat answers |
| `stopSequences` | Text that ends the answer as soon as the model writes it | e.g. `"\n\n"` for one paragraph; gpt-6-luna does not take them, here the LabBox gateway cuts the answer for you |
| `frequencyPenalty`, `presencePenalty` | Discourage repeating the same words or topics | 0 to 1; gpt-6-luna does not take them |
| `reasoningEffort` | How long the model thinks before it answers | `none` in this course; you try the others at the end of the chapter |

Not every model has every knob, and the ranges differ from company to company. Read the provider's page before you rely on one.

Two things to know before you turn them:

1. **Change one at a time.** OpenAI's documentation advises changing temperature or `topP`, not both: they do similar
   jobs, and together they are hard to reason about.
2. **Temperature 0 is steady, not perfect.** At 0 the model takes the likeliest token each time. When one token is far ahead
   of the others, you get the same answer again and again. When two are almost equally likely, a tiny difference in the
   server's arithmetic can swap them, and the rest of the answer goes another way. And a wrong answer stays wrong.

`maxOutputTokens` is a hard stop, not a request to be brief: the model does not plan to finish within it, so a long
answer is simply cut. To get short answers, **ask** for them in the system message; use the limit as a safety net
against runaway costs.
:::

:::step{type=example title="Worked example: defaults on the model, overrides per request" file="10-parameters/src/main/java/com/setu/Tuned.java" line="18-32"}
LangChain4j lets you set parameters in two places:

```java
// on the model: the defaults for every request (only to read)
ChatModel model = OpenAiChatModel.builder()
        .baseUrl(baseUrl).apiKey(apiKey).modelName("ai-chat")
        .temperature(0.7)
        .maxTokens(300)
        .build();

// on one request: overrides the defaults, for this call only
ChatRequest request = ChatRequest.builder()
        .messages(SystemMessage.from(SYSTEM), UserMessage.from(question))
        .temperature(0.0)
        .build();
ChatResponse response = model.chat(request);
```

The builder of `OpenAiChatModel` sets the default for everything that uses the model; a `ChatRequest` changes only one
call. The ticket office's timetable questions and the announcement team's slogans can share one model, each request
with its own settings.

Look closely at the limit: it has two names. On the builder of `OpenAiChatModel` it is `maxTokens`, OpenAI's old word for it. On a
`ChatRequest`, which works for every provider, it is `maxOutputTokens`. (The stop texts have two names as well: `stop` on
the builder, `stopSequences` on a request.) LangChain4j sends both limits to the server as `max_tokens`. OpenAI's newer
models want another field, `max_completion_tokens`; the LabBox gateway renames it for you. In your own project, with
gpt-6-luna and a key from OpenAI, call `.maxCompletionTokens(300)` on the builder instead.
:::

:::step{type=task task=steady_model title="Your turn: a steady model" file="10-parameters/src/main/java/com/setu/Tuned.java" line="18-26"}
`Tuned.steadyModel(baseUrl, apiKey)` builds a model without a temperature, so OpenAI's default applies, which is 1.0. Turn it
into the ticket office's model: **temperature 0 for every request this model sends**. The address, the key and the model
name stay as they are.

The usual slip: the number written as `0`. The builder wants a `Double`, and Java does not turn an `int` into one by
itself: "incompatible types: int cannot be converted to java.lang.Double". Write the zero with its decimal point.

Press **Check**.
:::

:::step{type=task task=short_answer title="Your turn: a limit for one answer" file="10-parameters/src/main/java/com/setu/Tuned.java" line="28-32"}
Finish `Tuned.ask(model, question, maxTokens)`. Today it sends the messages without any limit. It must

- send Setu's instructions (`SYSTEM`) and the question, as before,
- let this one answer have at most `maxTokens` tokens,
- return the whole `ChatResponse`, not only its text: the caller wants to read the finish reason too.

The second half of the example above shows how one request gets its own setting. The limit belongs on the request, so that the
next question can have another one.

The usual slip: writing the number 20 into the request because the program below asks for 20. The limit is a parameter of
`ask`; the next caller may want 75.

Now run it. The program writes three slogans at temperature 1.5 and three at 0, then one answer that is cut:

```bash run
cd /workspace/10-parameters && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Hot, cold, and cut short"}
One real run. Your slogans will be others:

```text
$ mvn -q compile exec:java
temperature 1.5, try 1: Sahyadri Rail: Monsoon magic, mile after mile.
temperature 1.5, try 2: Ride the Monsoon. Discover the Sahyadris by Rail.
temperature 1.5, try 3: Sahyadri Rail: Rain-Kissed Journeys Through the Ghats.
temperature 0.0, try 1: Sahyadri Rail: Monsoon magic, mountain journeys.
temperature 0.0, try 2: Sahyadri Rail: Monsoon magic, mountain-bound.
temperature 0.0, try 3: Sahyadri Rail: Monsoon magic, mountain-bound.

max 20 tokens: The journey from Pune to Ratnagiri takes you from the Deccan plateau toward the
finish reason: LENGTH
```

At temperature 1.5, three slogans, three styles: what the announcement team wants. At 0.0, the slogans are nearly the
same, and two of the three are equal word for word. **Nearly**, not always: a slogan has many good words that are
almost equally likely.

What about the ticket office's questions? We asked three questions ten times each, at both temperatures, and counted the
different answers. (For the two questions about the Ghat Express, its times stood in the system message.)

| The question, asked ten times | Different answers at 0.0 | Different answers at 1.5 |
|---|---|---|
| "When does the Ghat Express leave Pune?" | 1 | 1 |
| "Tell me about the Ghat Express." | 2 | 4 |
| "Write a slogan for Sahyadri Rail's monsoon trains, in at most eight words." | 6 | 10 |

The more ways there are to say it, the more the temperature matters, and the less you can count on two equal texts. So a
program must never compare a model's answer with an expected text, letter by letter, not even at temperature 0.

Then the answer limited to 20 tokens. It stops in the middle of a sentence, and the finish reason
says why: `LENGTH`, the limit, not `STOP`, the model's own decision to end. Whenever you see `LENGTH` in production,
your limit is too small for the answers you are getting, or the model is rambling and the system message should ask
for brevity.

Did your settings really travel? The gateway's log shows the last request:

```bash run
lab requests --last
```

In the line under `--- request ---`, near its end, stand `"temperature": 0.0` and `"max_tokens": 20`: the model's
default and the request's own limit, together in one call.
:::

:::step{type=try title="One more knob: time to think" file="10-parameters/src/main/java/com/setu/Effort.java" line="32-46"}
Two trains run towards each other. The Ghat Express leaves Pune at 07:15 at 48 km/h, the Monsoon Mail leaves Ratnagiri, 294 km away, at
08:00 at 60 km/h. When do they meet? You would not answer at once. You would take a pencil.

gpt-6-luna can do that too. It is a **reasoning model**: before the answer it can write a text for itself, its thinking, and then
answer from it. You never see that text. But you wait for it, and you pay for it, because every token of it is billed as an
**output token**. How much the model thinks is a setting, the **reasoning effort**:

```java
OpenAiChatModel.builder()....reasoningEffort("medium")   // none, low, medium, high, xhigh or max
```

On OpenAI's own API, gpt-6-luna uses `medium` when you say nothing. The LabBox gateway sends `none` when you say nothing, so all your
answers so far came without any thinking. `Effort.java` asks the question of the two trains in four ways:

```bash run
cd /workspace/10-parameters && mvn -q compile exec:java -Dexec.mainClass=com.setu.Effort
```

One real run:

```text
> When do the two trains meet?
  effort none    answer 10:14      6 tokens out,   0 of them thinking, 1.4 s, STOP
  effort low     answer 10:23     82 tokens out,  70 of them thinking, 1.7 s, STOP
  effort medium  answer 10:23     98 tokens out,  86 of them thinking, 1.6 s, STOP
> The same question, and the model writes its steps into the answer
  effort none    answer 10:23    115 tokens out,   0 of them thinking, 1.6 s, STOP
> The Ghat Express leaves Pune at 07:15. When does it leave?
  effort none    answer 07:15      6 tokens out,   0 of them thinking, 0.9 s, STOP
  effort medium  answer 07:15     28 tokens out,  16 of them thinking, 1.2 s, STOP
> The first question again, with a limit of 50 tokens
  effort medium  answer nothing   50 tokens out,  50 of them thinking, 1.4 s, LENGTH
```

The right answer is 10:23. At 08:00 the Ghat Express has done 36 km, so 258 km are left between the trains. They close them at
48 + 60 = 108 km/h, and that takes 2 hours and 23 minutes. We asked ten times in each way:

| How we asked | Right answers | Tokens out |
|---|---|---|
| effort `none`, only the time | 0 of 10, from 10:00 to 11:03 | 6 |
| effort `none`, with the steps in the answer | 8 of 10, and twice 10:25 | 114 to 150 |
| effort `low`, only the time | 10 of 10 | 79 to 99 |
| effort `medium`, only the time | 10 of 10 | 95 to 142 |

Three lessons are in these lines:

- **A model needs room for its steps.** Asked for the time only, and without thinking, it has to write the first digit at once,
  before it has calculated anything. It guessed, ten times, and never said that it was guessing.
- **There are two ways to give it room.** The effort is one. The older one works with every chat model: ask for the steps in the
  answer. Researchers at Google gave it the name **chain of thought** in 2022. Then you can read the steps, and so can your
  passenger.
- **An easy question gets nothing from it.** 07:15 stands in the question. With thinking the answer took almost five times as many
  output tokens, and it was no better.

The last line is a trap that costs money. The limit counts the thinking too. All 50 tokens went into it, the finish reason
is `LENGTH`, and there is no answer: `text()` gives `null`. The 50 tokens are billed all the same. For a model that
thinks, OpenAI advises to leave room for at least 25,000 tokens until you know what your questions need.

And one knob shuts out another: while gpt-6-luna thinks, it takes no temperature. The request fails with "'temperature' does not
support 0.0 with this model". So Setu stays at effort `none` and temperature 0: its facts stand in the prompt, and most
questions need no steps. For the others, measure, as here.
:::

:::step{type=predict title="Guess first"}
:::question
Setu answers timetable questions. Which temperature fits best?
:::
- [x] 0, because facts need the most likely words
- [ ] 1.5, because the answers then sound natural
- [ ] Any: the temperature does not matter for facts
:::explain
For facts, randomness only adds ways to be wrong or inconsistent: at a high temperature the model may take a less likely
word, and in a fact a less likely word is often a wrong one. Natural wording comes from the system message, not from
temperature.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You set `maxOutputTokens(50)` and the model's answer would need 80. What happens?
:::
- [ ] The model plans ahead and writes a shorter answer
- [x] The answer stops after 50 tokens, wherever it is
- [ ] The request fails, and no tokens are paid for
:::explain
The limit is a hard stop, and the finish reason is `LENGTH`. Ask for short answers in the instructions, and treat `LENGTH` as
a signal to investigate.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where do you set a parameter that should apply to every call of a model?
:::
- [ ] In every `ChatRequest`, one after the other
- [ ] In the system message, as an instruction
- [x] In the builder of the model
:::explain
The builder sets defaults; a ChatRequest overrides them for one call.
:::
:::

:::step{type=deep-dive title="Go deeper: more knobs"}
**Seed.** Some providers accept a `seed`, a number that should make sampling repeatable. OpenAI only ever called it best
effort and has marked it as deprecated. We tried it: the slogan question ten times, at temperature 0 with seed 7, still gave
four different slogans.

**Provider-specific parameters.** `OpenAiChatRequestParameters` exposes OpenAI-only options while the rest of your
code stays generic.

**Logging what you sent.** With `.logRequests(true)` on the builder, you can confirm that `temperature` and
`max_tokens` really are in the request, the first thing to check when a knob seems to do nothing.
:::

:::step{type=recap}
You can now:

- choose temperature, `topP`, `maxOutputTokens` and stop sequences for a job;
- set defaults on the model builder and override them per request with `ChatRequest`;
- tell finish reason `STOP` from `LENGTH`, and know what each means;
- decide when a model should think first, with `reasoningEffort` or with its steps in the answer, and what that costs;
- explain why temperature 0 is steadier, but neither always the same text nor a guarantee of truth.

Next, chapter 11: open and closed models, and the problem every AI application must design around: hallucinations.

:::photo{src="/lesson-images/langchain4j/l4j-10-notes.webp" alt="Sketchnote, The knobs (temperature, max tokens, per request): Set defaults on the model builder, and override them for one call with a ChatRequest. Ask for short answers; use a limit as a safety net. The flow: Model builder: defaults, ChatRequest: one call, Gateway log, Finish reason. What we measured: temperature 1.5: three different slogans; temperature 0: the same slogan, days later; 20-token limit: cut off, LENGTH; LENGTH means the limit stopped it." ai="true"}
One page of notes for this chapter. (Its measurements come from the course's older model, gpt-4o-mini, which repeated the
same slogan at temperature 0. The table in this chapter has the newer numbers.)
:::
:::
