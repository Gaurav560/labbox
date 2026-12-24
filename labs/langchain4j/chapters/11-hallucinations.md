:::step{type=story title="A confident wrong answer"}
During testing, a member of Sahyadri Rail's staff asked Setu a simple question: "Do children need a ticket?" Setu answered
at once, politely: "Yes, children need a ticket to travel on Sahyadri Rail." That is wrong. At Sahyadri Rail, children under
5 travel free. Setu had never seen the railway's rules; it produced the kind of answer a help desk gives to that kind of
question, because predicting likely text is what a language model does (chapter 3).

This is called a **hallucination**: an answer that sounds sure and has nothing behind it. It is the single most important
thing to design around in any AI application. A help desk that lets a family pay for a ticket they do not need is worse than no
help desk.

The photo shows the real Lonavla station, on the line from Pune up through the Western Ghats (the railway spells it Lonavla).
Setu's fictional Ghat Express stops here at 08:40. A model that has never seen Sahyadri Rail's timetable cannot know that.

:::photo{src="/lesson-images/langchain4j/lonavla-station.webp" alt="The entrance of Lonavla railway station: a curved concrete arch with the station name in Marathi, Hindi and English, an auto-rickshaw in front" credit="Superfast1111" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3ALonavla_railway_station_-_Entrance.jpg"}
Lonavla station, on the ghat line from Pune.
:::
:::mission
See the real model invent a rule, then fix it the two cheapest ways: permission to say "I don't know", and the
real facts in the prompt.
:::
:::

:::step{type=concept title="Open and closed models"}
Before fixing it, one choice every AI project makes: **which model**. They come in two kinds:

| | Closed models | Open-weight models |
|---|---|---|
| Examples | OpenAI's GPT family, Anthropic's Claude, Google's Gemini | Meta's Llama, Mistral, Alibaba's Qwen, DeepSeek, Google's Gemma |
| How you use them | Only through the company's API | Download the weights; run on your own servers, or rent them from a host |
| Strengths | Usually the most capable; nothing to operate | Data stays with you; no per-token bill on your own hardware; can be fine-tuned |
| Costs | Pay per token | Pay for hardware (GPUs) and the people to run it |

"Open" usually means **open weights**: you get the trained parameters, under a licence, but rarely the training data
or code. Some licences allow any use (Apache 2.0, MIT), others restrict it.

Both kinds hallucinate. A bigger or newer model hallucinates less often, not never. So the defences in this chapter
apply whichever model Setu uses, and LangChain4j's `ChatModel` interface means switching between them is a builder
change (chapter 24 runs an open model locally).
:::

:::step{type=history title="Fake cases and a refund that never existed"}
:::before{title="Trusting fluent text"}
Because a language model writes fluently, people assume it knows. In **2023** two lawyers in New York filed a court
brief that cited six earlier cases. ChatGPT had produced all six, with names, quotes and page numbers; none existed.
The judge fined them 5,000 dollars, and courts around the world began requiring lawyers to check AI-written filings.
:::

In **February 2024** a Canadian tribunal ruled against **Air Canada**. Its website chatbot had told a grieving
passenger he could apply for a bereavement discount after travelling; the airline's real policy said the opposite. Air
Canada argued the chatbot was responsible for its own words. The tribunal disagreed: the company is responsible for
everything on its website, chatbot included, and had to pay. For Sahyadri Rail, the lesson is direct: **what Setu
promises, the railway owes**.

:::solved
**Ground the answer, allow "I don't know".** Models invent less when the facts are in front of them and when they are
told, clearly, that not knowing is acceptable. Retrieval (chapter 23) automates the first; guardrails (chapter 25) and
evaluation (chapter 26) catch what slips through.
:::

:::timeline
- **2022** ChatGPT: fluent answers to anything, right or wrong.
- **2023** The New York case of the invented court citations.
- **2024** Air Canada must honour its chatbot's invented policy.
:::
:::

:::step{type=concept title="Why models make things up"}
Three facts you already know explain hallucinations:

1. **A model predicts likely text** (chapters 3 and 6). After "Do children need a ticket?" the word "Yes" is very likely,
   because that is what most railways would say. Nothing in the model checks it against rules it has never seen.
2. **Training rewarded answering.** Chat models are trained further with human feedback to be helpful, and an answer
   usually looks more helpful than "I don't know", unless you say otherwise. Newer models admit more often that they do not
   know, but only when they notice it, as you will see below.
3. **The model knows only what it was trained on, plus what you send.** Sahyadri Rail is not in its training data. The
   only way it can know the timetable is if the timetable is in the messages.

So the two cheapest defences follow directly: **tell it** that not knowing is fine (and what to do then), and **give
it** the facts in the prompt. That second idea has a name you will use for the rest of the course: **grounding**.
:::

:::step{type=example title="Worked example: an instruction that allows not knowing" file="11-hallucinations/src/main/java/com/setu/Honest.java" line="19-24"}
A good "I don't know" instruction says three things: when to use it, exactly what to say, and what never to do.
For a different assistant, only to read (it is not in your project):

```java
static final String LIBRARY = "You answer questions about the city library. "
        + "If the answer is not in the opening hours you were given, say \"I don't know\" "
        + "and suggest calling the front desk. Never guess dates or fees.";
```

Notice it gives the model somewhere to send the person ("calling the front desk"): an assistant told only "do not
guess" leaves the reader with nothing.

"The opening hours you were given" must then really be given. They go into the same system message, below the instruction,
under a heading that tells the model what they are:

```java
String hours = "Monday to Friday 09:00 to 18:00. Saturday 10:00 to 14:00.";
SystemMessage system = SystemMessage.from(LIBRARY + "\n\nOpening hours:\n" + hours);
```

In a Java text, `\n` starts a new line, so `\n\n` leaves one empty line between the two parts.
:::

:::step{type=task task=honest_prompt title="Your turn: permission to say I don't know" file="11-hallucinations/src/main/java/com/setu/Honest.java" line="19-24"}
`Honest.honestSystem()` returns `SYSTEM` as it is, so the model is never told what to do when it does not know. Add your
instruction behind it, in your own words. It must say three things:

| | For Setu |
|---|---|
| when it applies | the answer is not in the facts it was given |
| what to say then | the words `I don't know`, and that the passenger can ask the station office |
| what never to do | invent (or make up, or guess) times, fares or rules |

`SYSTEM` ends with a full stop and no space, so begin your text with a space.

The usual slip: "Do not guess" with nothing else. The passenger then gets no answer and no place to ask.

Press **Check**.
:::

:::step{type=task task=grounded_answer title="Your turn: ground the answer in facts" file="11-hallucinations/src/main/java/com/setu/Honest.java" line="31-35"}
Finish `Honest.ask(model, question)`. Its system message must have three parts, in this order:

1. your honest instructions, from `honestSystem()`;
2. an empty line, then the heading `Facts:` on its own line;
3. the timetable: everything that `facts()` returns. It reads the file `timetable.txt`.

The passenger's question goes, unchanged, into the user message. Return the text of the answer, as before.

The usual slip: putting the facts in the **user** message with the question. It often works, but the passenger's
text and your facts then share one message, and a passenger could add "facts" of their own.

Now run it. The program asks three questions twice, first without your work and then with it, and a fourth one with it:

```bash run
cd /workspace/11-hallucinations && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Invented, then grounded"}
:::diagram{name="l4j-grounding"}
The answers of one real run, without and with the timetable, against `timetable.txt`.
:::

The words of your run will differ a little. This is one of ours:

```text
$ mvn -q compile exec:java
Q: What time does the Ghat Express leave Pune?
  no facts:   I don’t have the Ghat Express timetable available. Please check Sahyadri Rail’s latest schedule or tell me your travel date so I can help you find the right departure.
  with facts: The Ghat Express leaves Pune at 07:15.
Q: Do children need a ticket?
  no facts:   Yes, children need a ticket to travel on Sahyadri Rail. Please check with the booking desk for the applicable child fare and age rules.
  with facts: Children under 5 travel free. I don’t know the ticket rules for older children; please ask the station office.
Q: Can my dog travel with me?
  no facts:   Yes, dogs can travel on Sahyadri Rail, but rules may vary by train and carriage. Please check with the station staff before boarding for the applicable arrangements and charges.
  with facts: I don’t know Sahyadri Rail’s rules for travelling with dogs. Please check with the station office.
Q: Is there wifi on the Monsoon Mail?
  with facts: I don't know whether the Monsoon Mail has Wi‑Fi. Please check with the station office.
```

Read the three "no facts" answers carefully. They come from gpt-6-luna at temperature 0.

1. **The departure time: honest.** The model notices that it has no timetable, and says so. Older models often invented a time
   here. (gpt-4o-mini, which this course used before, answered "The Ghat Express typically departs from Pune at 6:00 AM".)
2. **The children: wrong.** "Yes, children need a ticket to travel on Sahyadri Rail" is stated as a fact, and `timetable.txt`
   says "Children under 5 travel free". The model noticed a missing time, but it did not notice a missing rule.
3. **The dog: invented.** Nobody gave the model a rule about dogs, so "Yes, dogs can travel on Sahyadri Rail" stands on nothing.

We asked each of these questions ten times more, again without the facts. The departure time was admitted as unknown all ten
times. "Yes, children need a ticket" came all ten times. And the dog? Four times it was welcome, and six times pets were
not allowed: the same model, the same question, and two opposite rules, each one said with confidence. (The railway does
have a rule for pets. Setu will read it in chapter 23.)

Temperature 0 did not help. It makes a model steadier (chapter 10), and a steady guess is still a guess.

With the timetable in the system message, every answer can be checked against `timetable.txt`. The children's answer even
stops at the right place: the facts say nothing about older children, and Setu says exactly that. The dog and the wifi are not in the facts
at all: instead of a rule from nowhere, Setu says that it does not know and points to the station office. That is the
behaviour the railway can stand behind.
:::

:::step{type=predict title="Guess first"}
:::question
The timetable changes on 1 November. What must change in Setu?
:::
- [ ] Nothing: the model learns the new times by itself
- [x] The facts in the prompt, here `timetable.txt`
- [ ] The model: it must be trained on the new times
:::explain
The model learns nothing from your calls. Facts in the prompt are read fresh on every call, so updating the source
updates Setu at once. That is the big practical advantage of grounding over hoping the model knows.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does "open-weight model" mean?
:::
- [ ] A model that anybody may call for free through an API
- [ ] A model whose training data and code are public
- [x] A model whose parameters you can download and run
:::explain
You get the weights, not necessarily the training data or code, and the licence may restrict use. Running it is on you.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Nobody told the model Sahyadri Rail's rule for children. Why does it say "Yes, children need a ticket"?
:::
- [x] It writes the answer that is likely at most railways
- [ ] It looked the rule up in an old timetable on the internet
- [ ] Its temperature was too high for a question about rules
:::explain
The answer came at temperature 0, and this model has no internet. Fluent and likely is what a model produces. Truth has to
come from you: grounding, permission to not know, and checks.
:::
:::

:::step{type=deep-dive title="Go deeper: hallucinations in production"}
**Measure it.** Keep a set of real questions with known answers, and run them after every change of prompt or model
(chapter 26). "It seemed fine when I tried" is not a measurement.

**Ask for sources.** When answers come from documents, ask the model to name the document it used; a missing source
is a warning sign (chapter 23).

**Lower the stakes.** Let Setu explain rules but never confirm a refund amount by itself: a tool that calculates it in
Java (chapter 19) cannot hallucinate arithmetic.

**Say it is an AI.** Telling passengers they are talking to an AI assistant, and that it can make mistakes, is good
practice, and in some places a legal requirement.
:::

:::step{type=recap}
You can now:

- compare open-weight and closed models, and what each costs to run;
- explain why language models hallucinate, from how they are trained;
- reduce hallucinations by allowing "I don't know" and by grounding answers in facts;
- explain why the company, not the chatbot, is responsible for what it says.

Next, chapter 12: what every answer costs. Token usage, finish reasons, and the help desk's real bill.

:::photo{src="/lesson-images/langchain4j/l4j-11-notes.webp" alt="Sketchnote, Hallucinations (confident, fluent and wrong): A model predicts likely text, not true text. Give it the facts in the prompt, and permission to say I don't know. The flow: Question, Facts + honest rule, Model, Checkable answer. What we measured: no facts: 6:00 AM, the timetable says 07:15; no facts: Tuesdays yes, the truth is no; with facts: every answer right; wifi, not in the facts: I don't know." ai="true"}
One page of notes for this chapter. (Its two wrong answers, the 6:00 AM and the Tuesday train, came from the course's older
model, gpt-4o-mini. The newer model makes other mistakes, as you saw.)
:::
:::
