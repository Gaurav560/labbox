:::step{type=story title="One question, several steps"}
So far every feature of Atlas was one call to the model, sometimes with a tool or two. Some jobs do not fit in one
call. The museum's front desk, the planetarium desk and the science explainers each answer differently, from
different facts: one prompt for all of them grows long, slow and confused. And the education team wants Atlas to
write labels for children, which must follow strict rules; the first draft rarely does.

People solve such jobs in steps: one person decides who should answer, another writes, a third checks. With language
models you can build the same thing: several calls, each with one clear job, joined by your Java code. These are
**workflows**, and when the model itself decides the steps, **agents**.

In 1907, most telephone calls went first to an operator at a switchboard. The operator asked who you wanted, and plugged you through to the
right line. (The first automatic exchange had opened in 1892, in La Porte, Indiana. It took decades until machines did the job
everywhere.)

:::photo{src="/lesson-images/spring-ai/switchboard.webp" alt="A long row of telephone operators in white blouses seated at a switchboard that runs the length of a large hall" credit="The Salt Lake Herald" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Telephone_switchboard_6_Oct_1907_Salt_Lake_City.jpg"}
Telephone operators at a newly installed switchboard in Salt Lake City, 6 October 1907.
:::

:::mission
Build two workflows: a router that sends each question to the right desk, and a writer and reviewer that improve an
exhibit label until it follows the rules. Then watch an agent that chooses its steps itself.
:::
:::

:::step{type=history title="From chains to agents"}
As soon as language models became useful, people started joining calls together. In **2022**, Harrison Chase released
LangChain, a Python library for chains of model calls, and researchers published ReAct, a pattern where the model
reasons, calls a tool, reads the result, and decides the next step in a loop: the first **agents**.

:::before{title="Agents everywhere"}
By 2023, agent frameworks promised systems that plan and act on their own. Many were hard to predict, hard to debug,
and expensive: an agent that decides its own steps can take twenty calls where three would do, or loop.
:::

In **December 2024**, Anthropic published "Building Effective Agents", drawn from its work with many teams. Its
advice: start with the simplest thing that works; prefer **workflows** (steps fixed in your code) for tasks you
understand, and use **agents** (the model chooses the steps) only where flexibility is worth the cost. It described a
handful of patterns. Spring AI's documentation shows each one in a few lines of Java.

:::solved
**Patterns, not frameworks.** A chain, a router, parallel calls, an orchestrator with workers, an evaluator and an
optimizer: each is a few calls to a `ChatClient` and ordinary Java (loops, maps, records). You already know everything
needed to build them.
:::
:::

:::step{type=concept title="The patterns"}
| Pattern | What happens | Use it when |
|---|---|---|
| **Chain** | the output of one call is the input of the next | a task has clear steps (outline, then write, then shorten) |
| **Routing** | one call classifies the input; a specialised prompt handles it | inputs fall into kinds that need different handling |
| **Parallelisation** | several calls run at once; code combines the results | independent parts, or several opinions to compare |
| **Orchestrator and workers** | one call plans subtasks; worker calls do them | the subtasks are not known in advance |
| **Evaluator and optimizer** | one call writes, another reviews; repeat with the feedback | clear rules to check, and rewriting helps |
| **Agent** | the model calls tools in a loop until it decides it is done | open-ended tasks; you accept less predictability |

Atlas's tool calling in chapter 7 was already a small agent: the model decided by itself to call `today`, then `nextDay`, then
`planetariumShows`, and then to answer. You will now build the two most useful workflows, routing and the evaluator with its optimizer.
At the end of the chapter an agent plans whole visits, and you give it a limit.

:::diagram{name="ai-workflows"}
This chapter's two workflows: a router with its desks, and a writer with its reviewer.
:::
:::

:::step{type=example title="Worked example: sort first, then act" file="19-agents/src/main/java/com/atlas/AgentController.java" line="71"}
The museum has a suggestion box. Every note in it must go to somebody: thanks to the staff room, complaints to the director, and lost things
to the lockers desk. A model can read the notes and sort them. The rest is plain Java:

```java
enum Kind { PRAISE, COMPLAINT, LOST_ITEM }
record Sorted(Kind kind) {}

Kind kind = chat.prompt()
        .system("""
                You sort notes from the museum's suggestion box.
                PRAISE: somebody liked something. COMPLAINT: something was wrong. LOST_ITEM: somebody lost something here.
                """)
        .user("My daughter left her blue water bottle near the pendulum.")
        .call()
        .entity(Sorted.class)
        .kind();
String next = switch (kind) {
    case PRAISE -> "goes on the staff room wall";
    case COMPLAINT -> "goes to the director";
    case LOST_ITEM -> "goes to the lockers desk";
};
```

We tried it with three notes, three times each:

```text
My daughter left her blue water bottle near the pendulum.
   LOST_ITEM: goes to the lockers desk
The guide in the planetarium was wonderful!
   PRAISE: goes on the staff room wall
The lift to the Light Gallery was broken all day.
   COMPLAINT: goes to the director
```

1. The enum is a **closed set**. Structured output (chapter 5) makes the model pick one of its values, so your code knows every answer that can
   come.
2. The prompt says in a few words what belongs to each value. These words decide how well the sorting works, as you will see soon.
3. The model only sorts. **Your code** decides what happens next. It can log the choice, count it, and test it.
:::

:::step{type=task task=route_question title="Your turn: route to the right desk" file="19-agents/src/main/java/com/atlas/AgentController.java" line="71"}
At the museum, what happens next is a second call to the model. The front desk, the planetarium desk and the science explainer each have a
prompt of their own, with their own facts. They stand in `DESKS`, a map from each `Desk` to its prompt. Short prompts with one job are
followed better than a long one with every rule in it.

In `19-agents`, finish `GET /agent/route?q=...`. It returns a `Routed`, the desk and the answer:

- The first call only chooses the desk. Its system prompt is `ROUTER`, and its answer is a `Routing`.
- The second call answers the visitor's question. Its system prompt is the one of the chosen desk.

So every question makes exactly two calls, and both get the question.

The usual slips:

- Asking for the desk and the answer in a single call. Then the front desk's facts never reach the model, and it has to guess the opening
  hours.
- Leaving out the system prompt in the second call. The answer sounds fine, and comes from nobody's desk.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/19-agents && mvn -q -o spring-boot:run
```

Then ask in Terminal 2:

```bash run
curl -sS -G localhost:8080/agent/route --data-urlencode "q=Are you open on Sunday?" | jq .
```

You should see the desk `VISIT`, and the real opening hours.

Press **Check**.
:::

:::step{type=try title="Three desks"}
Three visitors, three kinds of questions:

```bash run
for q in "Are you open on Sunday?" "Why does the pendulum turn?" "Can I get two seats for the 4 o clock show?"; do echo "[$q]"; curl -sS -G localhost:8080/agent/route --data-urlencode "q=$q" | jq .; done
```

Ours (your words will differ):

```text
[Are you open on Sunday?]
{
  "desk": "VISIT",
  "answer": "Yes, we’re open on Sundays from 10:00 to 18:00. Last entry is at 17:00."
}
[Why does the pendulum turn?]
{
  "desk": "EXHIBITS",
  "answer": "Earth spins underneath the pendulum, so its swing slowly changes direction compared with the room. It’s a bit like a swing moving straight while the ground beneath it turns!"
}
[Can I get two seats for the 4 o clock show?]
{
  "desk": "BOOKING",
  "answer": "I can’t book seats myself. Please book two seats for the 16:00 show at atlas.deccanscience.example/book or at the ticket counter."
}
```

Three right desks, and each answers in its own way: the front desk with the real hours, the planetarium desk with the place to book. We asked
each question eight times, and the desk was right every time.

The explainer deserves a closer look. In six of our eight tries it spoke of the Earth that turns under the pendulum. In the other two it
explained why a pendulum swings back and forth, which nobody had asked. The router did its job. But this desk has no card about the
museum's pendulum, so it has to guess which pendulum you mean. Routing decides **who** answers. It does not give them knowledge. In
chapter 20 Atlas gets its cards back.
:::

:::step{type=try title="The wrong desk"}
Now a question that the router gets wrong:

```bash run
curl -sS -G localhost:8080/agent/route --data-urlencode "q=How much is a planetarium show for two adults and a child of 7?" | jq .
```

```text
{
  "desk": "BOOKING",
  "answer": "I don’t have the current ticket prices, so I can’t calculate the total. Please check at atlas.deccanscience.example/book or ask at the ticket counter."
}
```

Four tries, four times `BOOKING`. The front desk knows every price, and nobody asked it. Look at the words in `ROUTER`: "BOOKING: booking seats
for planetarium shows", "VISIT: opening hours, tickets, directions, facilities". This question is about a planetarium show **and** about a price. The
prompt does not say which of the two counts, so the model has to choose.

The repair is a few words. In `ROUTER`, change the VISIT part to:

```text
VISIT: opening hours, directions, facilities, and every question about a price.
```

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/19-agents && mvn -q -o spring-boot:run
```

and ask again. Our answer now:

```text
{
  "desk": "VISIT",
  "answer": "Entry for two adults and one 7-year-old is ₹300, plus ₹80 per person for the planetarium show. If all three attend, the total is ₹540."
}
```

Four tries, four times `VISIT`. Two more things came out of these tries:

- **The sum.** 540 rupees is right. But one of the four answers said 600. A model should not calculate the bill. That is work for a tool
  (chapter 7).
- **A side effect.** "Is there a show about black holes today?" went to `BOOKING` four times out of four before the change, and only twice out of four
  after it. A repair for one question can move another. So a router needs a golden set of its own (chapter 16): thirty questions, each with its
  right desk, asked again after every change.
:::

:::step{type=concept title="Write, review, rewrite"}
The education team's rules for a children's label: at most 40 words, only words a nine-year-old knows, and end with a
question that makes the reader look closer at the exhibit. A model that writes such a text often misses one rule or another. So split
the job. A **writer** call drafts the label. A **reviewer** call checks the draft against the rules. If something is wrong, the writer gets its
draft back with the feedback, and tries again.

This is the pattern of a loop, on a smaller example. The museum wants a short title for an exhibit, at most 20 characters. Here Java is the
reviewer:

```java
String title = ask("Suggest one title for an exhibit about the first Indian satellite. Reply with the title only.");
int tries = 1;
while (title.length() > 20 && tries < 3) {
    title = ask("The title \"" + title + "\" has " + title.length() + " characters. Shorten it to at most 20. Reply with the title only.");
    tries++;
}
```

(`ask` stands for a call to the model.) Our three tries, with their lengths:

```text
34  Aryabhata: India’s First Satellite
26  Aryabhata: First Satellite
21  Aryabhata: First Sat.
```

1. The next prompt holds **the last draft and what is wrong with it**. With only one of the two the model would start again from nothing.
2. The loop has **two ways out**: the title is good, or the tries are used up. A loop around a paid model always needs the second one.
3. Here the second way out was used. 21 characters are still one too many. The loop is over, and your code gets the best it has.
:::

:::step{type=task task=improve_loop title="Your turn: review and rewrite" file="19-agents/src/main/java/com/atlas/AgentController.java" line="83"}
`GET /agent/label?exhibit=...` writes a first draft already, and hands it out unread. The education team wants a label that a reviewer has
approved. If three drafts are not enough for that, it takes the third. So the answer, a `Label`, depends on what the reviewer says:

| The reviewer | `text` | `drafts` | Calls to the model |
|---|---|---|---|
| approves the first draft | the first draft, unchanged | 1 | 2 |
| rejects the first, approves the second | the second draft | 2 | 4 |
| never approves | the third draft | 3 | 6 at most |

The last line is no rare case: in our tries 3 labels out of 12 were never approved.

This time you choose the way. A model remembers nothing between two calls, so everybody has to get all that the job needs, every time:

| Who | System prompt | Has to know |
|---|---|---|
| the reviewer | `REVIEWER` | the `RULES`, and the draft that was written last |
| the writer who rewrites | `WRITER` | the `RULES`, the draft that was written last, and what the reviewer has said about it |

And your code has to know for sure whether a draft was approved. The record `Review` is there for that, so that you never have to search for a
word in a text.

If the compiler says "local variables referenced from a lambda expression must be final or effectively final": a lambda may only use a variable
that never gets a second value. Join the text with `+` instead, as the first draft does.

To watch the two at work, print every draft and every review with `System.out.println`. They appear in Terminal 1.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/19-agents && mvn -q -o spring-boot:run
```

```bash run
curl -sS -G localhost:8080/agent/label --data-urlencode "exhibit=the Foucault pendulum" | jq .
```

Press **Check**.
:::

:::step{type=try title="A label, improved?"}
One of our labels for the Foucault pendulum, with everything that the writer and the reviewer said:

| Draft | The writer | The reviewer |
|---|---|---|
| 1 | This long, swinging weight moves in a steady way. As Earth turns beneath it, the swing seems to slowly change direction. Can you spot how the swing’s path changes over time? | Replace “steady,” “beneath,” and “direction” with simpler words a nine-year-old knows. |
| 2 | This long, swinging weight moves in the same way. As Earth turns under it, the swing seems to slowly change its path. Can you watch the line it follows? | Replace “path” with the simpler word “way”; it may be hard for a nine-year-old to know. |
| 3 | This long, swinging weight moves in the same way. As Earth turns under it, the swing seems to slowly change its way. Can you watch the line it follows? | Replace “same way” and “its way” with clearer, child-friendly words that explain how the swing changes direction. |

Read the first draft and the last one aloud. Which one would you hang on the wall? The reviewer asked for "way", got it, and then complained
about it. Three drafts, six calls, never approved, and the label did not get better.

We asked for twelve labels, for five exhibits. Six were approved at the first draft, three at the second, and three never. The word "band" was fine in
one label for the prism room, and too hard in the next. "Only words a nine-year-old knows" is a matter of taste, and the model has a new opinion every
time.

So sharpen the rule. We replaced that part of `RULES` by "short sentences; the name of the exhibit and one more science word are allowed", and asked for
the same twelve labels again. All twelve were approved at the first draft: 24 calls instead of 42. Before you add more rounds to a loop, look at the
rule that it checks.
:::

:::step{type=try title="What the reviewer does not see"}
One of the rules is not a matter of taste: at most 40 words. Ask for a label that tempts the writer to write more, and count the words
yourself:

```bash run
curl -sS -G localhost:8080/agent/label --data-urlencode "exhibit=the prism room, on a big wall panel with space for 80 words" > /tmp/label.json; jq . /tmp/label.json; jq -r .text /tmp/label.json | wc -w
```

One of ours:

```text
{
  "text": "**The Room of Colors**\n\nWhite light looks simple, but it holds many colors. Glass bends the light and spreads the colors across the room. Move your head or hand. Watch the bands of color shift, mix, or fade.\n\nWhich color moves when you move?",
  "drafts": 3
}
44
```

44 words, after three drafts and three reviews. Yours may have fewer. In our tries with requests like this one, 8 of 27 drafts had more than 40 words, up to
46. The reviewer read every one of them, and complained about "prism", "plain", "stripes" and "fade". The number of words it mentioned **not once**. We
also handed it a label of 68 easy words. It approved it, eight times out of eight.

A model reads tokens (chapter 1), not words, and it does not stop to count. That is the lesson of chapter 7 again: **do not let the model
calculate**. Java counts exactly, at once, and for nothing:

```java
int words = draft.trim().split("\\s+").length;
```

So a good loop has both reviewers. First Java, for everything that can be counted or compared: the number of words, a question mark at the
end, no Markdown such as `**The Room of Colors**`. Then the model, for what needs judgement: is this easy to read, and does it make a child look
closer?
:::

:::step{type=try title="Let the model choose the steps" file="19-agents/src/main/java/com/atlas/PlanController.java" line="27"}
In both workflows your code fixed the order of the steps. Now turn it round. Give the model a goal and some tools, and let it choose. That is
an **agent**.

`PlanController.java` is in your folder. Its planner has four tools: `openingHours`, `shows`, `price` and `explain`. No line of the code says
which one comes first. Each tool prints its name into Terminal 1, so you can watch the agent at work. The app from your last task has this
address too:

```bash run
for q in "What do two adults and a girl of 9 pay, without the planetarium?" "We are two adults and a girl of 9, and we come on Saturday. Which show in the afternoon has seats for us, and what do we pay with it?" "We come on Monday at three. Can we see a show?" "We come on Saturday. My son wants to know why a pendulum turns. And is there a show about black holes?"; do curl -sS -G localhost:8080/agent/plan --data-urlencode "q=$q"; echo; done
```

Read the answers, and then look at Terminal 1:

```text
QUESTION: What do two adults and a girl of 9 pay, without the planetarium?
  step: price(2 adults, 1 children, show: false)
QUESTION: We are two adults and a girl of 9, and we come on Saturday. Which show in the afternoon has seats for us, and what do we pay with it?
  step: shows(Saturday)
  step: price(2 adults, 1 children, show: true)
QUESTION: We come on Monday at three. Can we see a show?
  step: openingHours(Monday)
QUESTION: We come on Saturday. My son wants to know why a pendulum turns. And is there a show about black holes?
  step: openingHours(Saturday)
  step: shows(Saturday)
  step: explain(Why does a pendulum turn?)
```

Four questions, four different ways. On Monday the planner stops after one step, because the museum is closed. For the family it first looks for
a show with free seats, and then asks for the price. (540 rupees, and this time it is right every time: Java does the sum.) When we asked
the same four questions again, it also looked up the opening hours for the family. The way is the model's choice, and it can change.

**A tool can be another agent.** Behind `explain` stands no table, but a second `ChatClient` with rules of its own: the `EXHIBITS` desk of your
router. The planner hands over one question and gets one answer back. This is called a **subagent**. It knows nothing about the rest of the
conversation, so each of the two keeps a short prompt and one job.

**An agent needs a limit, too.** Your label loop ends after three drafts. This loop ends when the model is satisfied. Spring AI stops it only
after 40 calls of the same tool, or 150 calls in all. Try a limit of 2 with the last question, which needs three. Stop the app (**Ctrl+C**), and
start it like this:

```bash run
cd /workspace/19-agents && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--spring.ai.tools.limits.max-total-tool-calls=2
```

```bash run
curl -sS -G localhost:8080/agent/plan --data-urlencode "q=We come on Saturday. My son wants to know why a pendulum turns. And is there a show about black holes?"; echo
```

```text
Total tool call limit (2) exceeded for this turn. No further tool calls are allowed.
```

The loop has ended, but nobody would hang this sentence in a museum. A second setting tells the **model** about the limit, instead of the visitor:

```bash run
cd /workspace/19-agents && mvn -q -o spring-boot:run -Dspring-boot.run.arguments="--spring.ai.tools.limits.max-total-tool-calls=2 --spring.ai.tools.limits.on-limit-exceeded=RETURN_ERROR_RESPONSE"
```

The same question again gave us:

```text
On Saturday, the museum is open 10:00–18:00, with last entry at 17:00. There’s a “Black Holes” show at 16:00 with 12 seats available. I couldn’t retrieve the pendulum explanation because the tool-call limit was reached.
```

It answers what it can, and says what is missing. In a real app both settings stand in `application.properties`, with a limit like 10 for this
planner.

**Workflow or agent?** The last question cost three calls to the model without the limit, one of them for the subagent, and nobody can say
beforehand which steps come next. That makes an agent dearer, and harder to test. If you know the steps, write them down in Java. Use an agent
where you cannot know them.
:::

:::step{type=predict title="Guess first"}
:::question
Why does the label loop stop after 3 drafts even when the reviewer never approves?
:::
- [ ] After three calls Spring AI ends every loop by itself
- [ ] The writer has no new ideas after its third draft
- [x] Without a limit it could run, and cost, forever
:::explain
Every round is two paid calls, and nothing makes a reviewer say yes. A loop around a model needs a hard limit. Return the draft that you
have, and log that it was not approved, so that a person can look at it.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is the difference between a workflow and an agent, in "Building Effective Agents"?
:::
- [x] In a workflow your code fixes the steps, in an agent the model chooses them
- [ ] A workflow is built from several small models, an agent is a single large one that knows more
- [ ] A workflow works without any tools, and an agent is a workflow with at least one tool
:::explain
A workflow is predictable, easy to test, and cheaper. An agent is flexible. Start with a workflow, and let the model choose the steps only where
you need it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The router answers with a desk that is not in your enum, like "TICKETS". What happens?
:::
- [ ] The second call runs with the prompt of the first desk in the map
- [x] It does not fit the enum, so your code gets an exception
- [ ] Java adds the new desk to the enum, with an empty prompt
:::explain
Structured output makes such an answer rare, not impossible. We tried it: "Cannot deserialize value of type `com.atlas.AgentController$Desk` from String "TICKETS": not one of the
values accepted for Enum class: [BOOKING, EXHIBITS, VISIT]". That is good news. Your code notices, and can send the question to a desk of your choice.
A wrong word in free text would go on unnoticed.
:::
:::

:::step{type=deep-dive title="Go deeper: when to build an agent"}
**Before an agent may act.** Reading opening hours is harmless. An agent that books or sends something needs more: few tools, permissions that
are checked inside them (chapter 8's `ToolContext`), and a person who confirms where it matters.

**Agents as graphs.** Between a fixed workflow and a free agent there is a middle way: a **graph**. You draw the steps as boxes and the allowed
ways between them as arrows. Some steps are plain Java, in others the model chooses the next arrow, and a run can pause for a person and go on
later. Spring AI has a first version, `Agent<I, O>` with `ModelGraphAgent`. Its documentation calls it "incubating and planned for Spring AI
3.0", so its code can still change. The `ChatClient` with tools, which you have just used, is the stable way.

**Parallel calls.** Independent steps (for example, the same question to three desks, to compare) can run at once with
Java's virtual threads or `CompletableFuture`; the total time is the slowest call, not the sum.

**Orchestrator and workers.** For "plan a school visit for 40 children who like space and dinosaurs", one call can
plan the parts (the route, the show times, the lunch break), worker calls handle each part (with tools), and a last
call writes the plan.

**Cost and time.** Every step is a model call. Routing doubles the calls for each question, and a review loop with three drafts makes six. Use a small
model for routing and reviewing, measure with chapter 18's meter, and check the quality with a golden set (chapter 16).
:::

:::step{type=recap}
You can now:

- tell workflows from agents, and choose the simpler one first;
- name the patterns from "Building Effective Agents": chain, routing, parallelisation, orchestrator and workers,
  evaluator and optimizer;
- build a router with an enum and specialised prompts, and repair it when it chooses the wrong desk;
- build a write, review and rewrite loop that always ends;
- decide which checks belong to Java, and which to a model;
- let an agent choose its own steps, hand work to a subagent, and give the loop a limit.

Next, chapter 20: everything together. Atlas goes live.

:::photo{src="/lesson-images/spring-ai/springai-19-notes.webp" alt="Sketchnote, Workflows and agents (several model calls, joined by your code): Some jobs need steps: one call decides, another writes, a third checks. Start with fixed steps in your code. The flow: Question, Router: which desk?, That desk's prompt, Answer. What we found: three questions, three right desks; routing picks who answers, not what they know; the reviewer miscounted words, twice; every loop needs a limit: 3 drafts." ai="true"}
One page of notes for this chapter. It was drawn with an older model, whose reviewer counted wrong. Today's reviewer does not count at all, and quarrels
about words.
:::
:::
