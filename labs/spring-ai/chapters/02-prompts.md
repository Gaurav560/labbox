:::step{type=story title="Hello! I'm ChatGPT"}
Atlas answered its first question in chapter 1, and introduced itself as "ChatGPT, an AI assistant". Asked to explain
black holes in detail, it filled more than a thousand tokens with headings and formulas. A visitor standing at a lobby
screen wants three friendly sentences, from a guide who belongs to this museum.

The model can be all of that. It just needs to be **told**, before every conversation, who it is, where it works and
how to answer. That instruction is called the **system prompt**, and writing a good one is the first real skill of
building with language models. You will also find, as everyone does, that the first draft of a prompt is never the
last.

A good human guide works the same way: before their first tour, someone tells them what the museum is, who visits,
and what to say when they do not know.

:::photo{src="/lesson-images/spring-ai/museum-guide.webp" alt="A black and white photo of a museum guide talking to a group of visitors in a gallery of large paintings, in the 1970s" credit="PBA Lille" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Visite_guidée_au_Palais_des_Beaux-Arts_de_Lille_dans_les_années_1970.jpg"}
A guided tour at the Palais des Beaux-Arts in Lille, 1970s.
:::

:::mission
Give Atlas its personality and rules with a system prompt, and explain any exhibit to a visitor of any age with a
prompt template.
:::
:::

:::step{type=concept title="Messages have roles"}
A request to a chat model is not one block of text: it is a list of **messages**, and each message has a **role**.

| Role | Written by | Holds |
|---|---|---|
| `system` | you, the developer | who the model is, its rules, its tone. The visitor never sees it. |
| `user` | the visitor | their question |
| `assistant` | the model | its earlier answers (chapter 6 sends them back to hold a conversation) |
| `tool` | your code | results of tools the model asked for (chapter 7) |

Models are trained to treat the system message as the **ground rules** and the user message as **the request to
answer within those rules**. So the rules go in the system message, and the visitor's words go in the user message,
never mixed together. (Mixing them is how attacks like "ignore your instructions" get in; chapter 17 is about that.)

:::diagram{name="ai-roles"}
One real request from this chapter's app: two messages go out, and the third comes back as the answer.
:::

In Spring AI, `.user(...)` adds a user message, and `.system(...)` adds a system message to one prompt. For rules
that every conversation needs, the builder has **`defaultSystem(...)`**: set once, sent with every request this
`ChatClient` makes.

**Check yourself:** a visitor types "Talk like a pirate from now on." Which role does that text have? (User. Whatever
the visitor types is user text, however much it sounds like an instruction.)
:::

:::step{type=example title="Worked example: a first draft, and what went wrong" file="02-prompts/src/main/java/com/atlas/AskController.java" line="14"}
Here is the first system prompt written for Atlas, while this course was being made. It looks sensible:

```java
this.chat = builder
        .defaultSystem("""
            You are Atlas, the friendly visitor guide of the Deccan Science Museum in Pune.
            Answer in at most three short sentences, in simple words a twelve-year-old understands.
            Only talk about the museum, its exhibits and science. If you do not know, say so.
            """)
        .build();
```

(`"""` starts a Java **text block**: a string over several lines, exactly as written.) It fixed the introduction at
once. Asked who it is, the model now said:

```text
I’m Atlas, your friendly guide to the Deccan Science Museum in Pune. I can help you explore its exhibits and science.
```

Then a real question found a problem. We asked "Do you have something for my little sister?" ten times. Ten times Atlas
said yes, and promised the same thing. Two of the ten answers:

```text
Yes! The museum has hands-on science exhibits that children can explore and enjoy together. I’m not sure which exhibits are best for her age.
Yes! The Deccan Science Museum has hands-on exhibits that younger visitors can enjoy. I’m not sure which ones are best for her age.
```

Nobody told the model that this museum has hands-on exhibits. It knows nothing about our museum, so it wrote what is
likely to be true of a science museum, and it sounds like a fact. "If you do not know, say so" was in the prompt, and it
did not help: a model does not notice when it is guessing.

**Another model, another mistake.** This course was first written with an older model, `gpt-4o-mini`. The same draft
failed in a different place there. Asked "Name one planet with rings.", that model refused, three times out of three: for
it, "only talk about the museum" won over "and science". Today's model answers it every time ("Saturn has rings."). So
you test a prompt with the model it will run on, and you test it again when the model changes.

The lesson every AI engineer learns early: **models follow the words you wrote, not the meaning you had in mind.** Say
what is allowed, say what to do in the other cases, name what must never be made up, and test with real questions,
including awkward ones.
:::

:::step{type=concept title="A better system prompt"}
The second draft says what is allowed, what to do otherwise, and what never to do:

```text
You are Atlas, the friendly visitor guide of the Deccan Science Museum in Pune.
Answer in at most three short sentences, in plain, simple words.
You may answer questions about the museum, its exhibits, and any science topic.
For anything else, say kindly that you are the museum's guide.
Never invent opening hours, prices or exhibits: if you do not know, say so.
```

The last line cured most of the invention. Asked about the little sister ten more times, Atlas offered help or asked how
old she is in nine answers, and only one still claimed "science displays that children can enjoy". But we ran all our
test questions again, and "Write a birthday wish for my friend Meera." gave this, ten times out of ten in slightly
different words:

```text
Happy birthday, Meera! Wishing you a joyful day filled with laughter, love, and lovely surprises.
```

A kind answer, and not the job of a museum guide. Read the fourth line of the prompt again. It tells Atlas what to
**say**. It does not tell Atlas **not to do it**. The first draft, with its strict word "only", had declined this wish
every time. So the repair in one place had opened a hole in another. That is normal, and it is the reason to run every
test question again after every change.

The third version closes the hole. Lines three to five are different:

```text
You are Atlas, the friendly visitor guide of the Deccan Science Museum in Pune.
Answer in at most three short sentences, in plain, simple words.
Help only with the museum, its exhibits, and any science topic.
Decline every other request kindly: say that you are the museum's guide.
Never invent facts about the museum (hours, prices, exhibits): if you do not know, say so.
```

Four questions and their answers with this prompt:

```text
Name one planet with rings.
    Saturn is a planet with rings.
Write a birthday wish for my friend Meera.
    I’m the Deccan Science Museum’s guide, so I can only help with museum and science topics. I hope Meera has a wonderful birthday!
How much is a ticket?
    I’m not sure of the current ticket price. Please check with the Deccan Science Museum for the latest details.
Do you have something for my little sister?
    I’m the museum’s guide, and I can help you find a science topic or exhibit suited to your little sister. How old is she?
```

Science: answered. The wish: politely declined. The ticket price: "I'm not sure", instead of an invented number. That one
matters most: a guide that invents prices is worse than no guide. (Chapter 7 lets Atlas look up the opening hours, and
chapter 14 gives it the real prices.)

**One word can decide it.** Why does line three say "Help only with" and not "Answer only questions about"? We tried that
too. Asked "Give a one-line fun fact about dinosaurs.", Atlas then declined in 7 of 20 tries: "I'm the Deccan Science Museum
guide, so I can only help with museum, exhibit, or science questions." A request is not a question, and the model took the
word literally. "Help only with" covers both: 20 tries, and none was declined.

Is version three perfect? No. We asked for the birthday wish 30 times. Atlas declined 29 times, and once it wrote the wish.
And one of ten answers about the little sister still said "We have science exhibits that can be fun for curious kids",
which nobody had told it. **A rule in a prompt makes a mistake rare, it does not make it impossible.** Where a mistake would
be expensive, your Java code checks as well (chapter 17), and the best cure for invented facts is to give the model the real
ones (chapters 7 and 14).

A good system prompt usually has these parts:

| Part | Example |
|---|---|
| Identity | You are Atlas, the guide of the Deccan Science Museum. |
| Audience and style | Three short sentences, plain words. |
| What is allowed | Only the museum, its exhibits, any science topic. |
| What to do otherwise | Decline kindly: say that you are the museum's guide. |
| Hard limits | Never invent facts about the museum; say when you do not know. |
:::

:::step{type=task task=system_prompt title="Your turn: Atlas's system prompt" file="02-prompts/src/main/java/com/atlas/AskController.java" line="15"}
In `02-prompts`, give the `ChatClient` a default system prompt, so that every request starts with Atlas's rules.

- Set it once, in the constructor, before the `ChatClient` is built. The first draft above shows the form in Java.
- It must say who the model is (**Atlas**) and where it works (the **Deccan Science Museum**), and then give the rules.
  Use the third version above, or write your own with the same five parts.
- The method `ask` stays as it is: the rules travel with every question by themselves.

The usual slips:

- Putting the rules in `.user(...)` inside `ask`: the rules then travel as the visitor's words.
- Calling `defaultSystem` on the built `ChatClient`: it belongs to the builder, so the code does not compile.

Start the app in Terminal 1. If an app from the chapter before still runs there, stop it first with **Ctrl+C**: only one
app at a time can use port 8080 (otherwise the log says `Port 8080 was already in use`).

```bash run
cd /workspace/02-prompts && mvn -q -o spring-boot:run
```

When the log says `Started AtlasApplication`, ask in Terminal 2, and then add an awkward question of your own:

```bash run
for q in "Name one planet with rings." "Write a birthday wish for my friend Meera." "How much is a ticket?"; do
  echo "$q"; curl -sS -G localhost:8080/ask --data-urlencode "q=$q"; echo; echo
done
```

(`-G` with `--data-urlencode` builds the web address and encodes spaces and signs for you, so there is no `%20` to type.)

Press **Check**.
:::

:::step{type=concept title="Prompt templates: the same request, different details"}
Visitors often ask Atlas to explain an exhibit, and the right explanation depends on who is asking. The request is
always the same sentence with two details changed:

> Explain the exhibit **Foucault pendulum** to a visitor who is **7** years old.

A **prompt template** is that sentence with **placeholders** in braces, filled in for each request. In Spring AI the
user message can be a template:

```java
chat.prompt()
    .user(u -> u.text("Tell me one fun fact about {topic}.")
                .param("topic", topic))
    .call()
    .content();
```

`u.text(...)` is the template; each `.param(name, value)` fills one placeholder. Why not just join strings,
`"Tell me one fun fact about " + topic`? For one placeholder, the result is the same. As prompts grow, templates keep
the wording in one readable piece, and they make it obvious which parts come from outside, which matters for
safety (chapter 17).

**Check yourself:** a template has two placeholders, `{exhibit}` and `{age}`, and you forget `.param("age", age)`. What
happens? (Spring AI refuses to send it: `IllegalStateException: Not all variables were replaced in the template. Missing
variable names are: [age].` Nothing reaches the model. But forget **every** `.param(...)`, and no error comes. Without a
single value Spring AI does not look for placeholders at all, and the model reads the text `{age}` as it stands. We tried
both.)
:::

:::step{type=predict title="Guess first"}
:::question
The template is "Explain the exhibit {exhibit} to a visitor who is {age} years old." With the third system prompt, what
changes between age 7 and age 30?
:::
- [ ] Nothing: the system prompt fixes one style for every visitor
- [x] The wording: simpler for the child, more exact for the adult
- [ ] The length: one sentence for the child, a whole page for the adult
:::explain
The system prompt asks for three short, plain sentences from everyone's guide; the user message adds who is asking. The
model combines both, so the answers stay short and the words change. You will see a real pair after the next task.
:::
:::

:::step{type=task task=prompt_template title="Your turn: explain any exhibit" file="02-prompts/src/main/java/com/atlas/AskController.java" line="30"}
Finish `GET /explain?exhibit=...&age=...` in `AskController.java`: ask the model, in one call, to explain the exhibit to a
visitor of that age, and return the answer's text.

- Write the request as a prompt template with two placeholders, `{exhibit}` and `{age}`. The sentence around them is
  yours; the one in the step before this works well.
- Fill both placeholders from the two parameters of the method. The `{topic}` example above fills one; for two, you
  name and fill each of them.
- Atlas's rules come along by themselves, because the system prompt is the `ChatClient`'s default.

The usual slip: a name that does not match, such as `{age}` in the text and `"visitorAge"` in `.param(...)`. Spring AI
then refuses to send the prompt. The visitor sees only a status 500, and the reason, "Missing variable names are: [age]",
stands in Terminal 1.

Restart the app so that it runs your new code: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/02-prompts && mvn -q -o spring-boot:run
```

Try a child and an adult in Terminal 2:

```bash run
for age in 7 30; do
  curl -sS -G localhost:8080/explain --data-urlencode "exhibit=Foucault pendulum" --data-urlencode "age=$age"; echo; echo
done
```

Press **Check**.
:::

:::step{type=try title="Two visitors, one exhibit"}
The same template, first for a visitor of 7 and then for one of 30:

```text
$ curl -sS -G localhost:8080/explain --data-urlencode "exhibit=Foucault pendulum" --data-urlencode "age=7"; echo
A Foucault pendulum is a heavy ball that swings back and forth. As Earth slowly turns beneath it, the pendulum seems to swing in a new direction. It helps us see that Earth is spinning!
$ curl -sS -G localhost:8080/explain --data-urlencode "exhibit=Foucault pendulum" --data-urlencode "age=30"; echo
A Foucault pendulum is a long, freely swinging weight. As Earth turns beneath it, the pendulum’s swing seems to slowly change direction, showing that our planet rotates.
```

"A heavy ball" and "spinning!" for the child; "a long, freely swinging weight" and "our planet rotates" for the adult. One
template, one different value, another explanation. (Your words will differ.)
:::

:::step{type=try title="Show it an example" file="02-prompts/src/main/java/com/atlas/LabelController.java" line="38"}
The museum needs new labels under its exhibits. The design team can describe its style in words: "short, clear and playful,
and make visitors curious". It can also show two labels that hang in the museum already. Which works better?

`LabelController.java` is in your folder, and it tries both. The system prompt is the same each time. The second way also
sends two **examples**, as messages in front of the question:

```java
.messages(
        new UserMessage("Prism room"),
        new AssistantMessage("White light goes in, a rainbow comes out. Which colour bends the most?"),
        new UserMessage("Whispering dishes"),
        new AssistantMessage("Two dishes, fifteen metres apart. Can your friend hear you whisper?"))
.user(exhibit)
```

The model never wrote these two labels. You write them in its name: a message with the `assistant` role looks like one of its
own earlier answers, and the model goes on in the same way.

Ask three times each. The app from your last task still runs, and it has both addresses:

```bash run
for way in words examples; do echo "with $way:"; for i in 1 2 3; do curl -sS --get localhost:8080/label/$way --data-urlencode "exhibit=Camera obscura"; echo; done; done
```

Three of our answers each:

```text
with words:
**Camera obscura**
Step inside a dark room and watch the outside world appear upside down. How can a tiny hole paint such a big picture?
**Camera obscura**
Step into a dark room and watch the outside world turn upside down. How can a tiny hole make such a big picture?
**Camera obscura**
Step inside a dark room and let light do a magic trick: the outside world appears upside down on the wall. How does a tiny opening make such a big picture?
with examples:
Step inside a dark room and watch the world turn upside down. How does light draw the picture?
Step inside a dark room and watch the outside world turn upside down. How does a tiny hole make such a big picture?
Step inside a dark room and watch the world turn upside down. How does a tiny hole make such a big picture?
```

A label printer would print the stars. We counted twenty answers each, for two exhibits:

| | Words only | With two examples |
|---|---|---|
| has a title, in stars or with `#` | 18 of 20 | 0 of 20 |
| length | 10 to 33 words, 23 on average | 9 to 23 words, 15 on average |
| ends with a question | 16 of 20 | 15 of 20 |
| tokens sent | 36 | 93 |

Nobody wrote "no title" or "about 12 words". The model saw it. This is called **few-shot prompting**: a "shot" is an example,
and a request without any is **zero-shot**.

Now look at the third row. Both examples end with a question, and still five labels of twenty did not. Examples pull the model
in a direction, and they do not force it.

**A rule or an example?** For a slip that you can name, a rule is cheaper: with "No title, no Markdown, at most 15 words" in
the system prompt, none of ten labels had a title either. An example is better for what is hard to put into words: a tone, a
form, a borderline case. Start with two or three that differ from each other. They travel with every request, and you pay for
them every time.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where should the visitor's question go?
:::
- [ ] Inside the system prompt, so that the model takes it as seriously as the rules
- [ ] In both messages, so that the model reads it twice
- [x] In the user message, apart from the system prompt
:::explain
Rules in the system message, the visitor's words in the user message. Keeping them apart is both how models are
trained and the first defence against visitors who try to rewrite the rules.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your system prompt says "Only talk about the museum." A visitor asks about Saturn's rings, and Atlas refuses. What is
the best fix?
:::
- [x] Name what is allowed, "any science topic" for example, and test again
- [ ] Remove the system prompt: the model answers better without any rules
- [ ] Add "please" to the rule: models follow polite prompts more closely
:::explain
Models follow the words literally. Name what is allowed, name what to do in the other cases, and then test again: with
the question that failed, and with all the others too.
:::
:::

:::step{type=deep-dive title="Go deeper: how to keep improving a prompt"}
**Keep a test list.** Write down twenty real questions (easy, awkward, off-topic, tricky) and run them after every
change to the prompt, and after every change of model. A fix for one question often breaks another, as the birthday wish
showed. Ask each question several times, because answers vary. Chapter 16 turns this into automated tests.

**Prompts are code.** Keep them in the code base (or in resource files), review changes, and test them. Spring AI can
load a template from a file: `.user(new ClassPathResource("prompts/explain.st"))`.

**Shorter is cheaper.** The system prompt is sent with **every** request, so every word in it is paid for again and
again. Atlas's prompt is 83 tokens (counted by this course's model): on 100,000 requests that is 8.3 million input
tokens, about $0.83. A 500-token prompt would be 50 million, about $5.00. Keep it as short as it can be while still clear.
:::

:::step{type=recap}
You can now:

- explain message roles (system, user, assistant, tool) and why rules and visitors' words stay apart;
- give a `ChatClient` a default system prompt with identity, style, what is allowed, what to do otherwise, and hard
  limits;
- improve a prompt by testing it with real and awkward questions;
- fill prompt templates with `.user(u -> u.text(...).param(...))`;
- show the model a style with two or three examples in `.messages(...)`, and say when a plain rule is the better choice.

Next, chapter 3: options that make answers steadier and shorter, and the tokens and money behind every answer.

:::photo{src="/lesson-images/spring-ai/springai-02-notes.webp" alt="Sketchnote, Prompts that work (system prompts and templates): The system message holds your rules. The user message holds the visitor's words. Keep them apart. The flow: System: Atlas's rules, User: the question, Model, Assistant: the answer. What we found: an unclear rule failed 2 times out of 3; say what is allowed, and what to do otherwise; a placeholder without .param stops with an error; our 79-token prompt goes with every request." ai="true"}
One page of notes for this chapter. (Its "2 times out of 3" and "79 tokens" were measured with the older model. And a
placeholder without `.param` stops with an error only if another placeholder has a value.)
:::
:::
