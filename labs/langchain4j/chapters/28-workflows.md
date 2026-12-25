:::step{type=story title="The right desk, and a second look"}
Chapter 27's writer answered every message the same way, whatever the topic. Sahyadri Rail really has desks with
different knowledge: the refund desk knows the refund rules, the timetable desk knows the trains, and everything
else gets a polite holding reply. And the operations team has one more request: before any reply goes out,
someone should check it is short, kind, and promises nothing the railway cannot keep.

Both are workflows. **Routing** is a condition: read the topic, run one desk. **Checking** is a loop: score the
reply, improve it if needed, score again, stop when it is good or after a few tries. LangChain4j has a builder for
each, and a third for agents that can work at the same time, **in parallel**.

:::mission
Route each message to one of three desk agents with a conditional workflow, then add a review loop that improves a
reply until it scores 0.8.
:::
:::

:::step{type=history title="Workflows, then and now"}
:::before{title="Flowcharts on paper"}
Businesses have drawn workflows for a long time: "if the claim is over 10,000, send it to a manager". For decades
these lived on paper and in the heads of the people who ran them.
:::

**BPMN** (Business Process Model and Notation, **2004**) gave workflows a standard drawing that software could run,
and tools like **Apache Airflow** (created at Airbnb in **2014**) ran data workflows as code: steps, conditions,
loops and parallel branches. The patterns of this chapter are the same patterns, with model calls as the steps.

One pattern is new. In **March 2023** Aman Madaan and colleagues published **Self-Refine**: a model writes an answer,
criticises it, and rewrites it, several times. Quality improved on many tasks without any extra training. That is
the review loop you will build, with one change: a separate scorer agent, and code deciding when to stop.

:::solved
**Known shapes, model steps.** Sequence, condition, loop and parallel are well understood. Using them around model
calls keeps an AI application predictable: you know which steps can run, how often, and so what it can cost.
:::

:::timeline
- **2004** BPMN, a standard for business workflows.
- **2014** Apache Airflow at Airbnb.
- **2023** Self-Refine: generate, critique, refine.
- **2025** Agentic workflows in LangChain4j.
:::

Before workflow software, programmers drew flowcharts by hand with plastic templates like this IBM one: a diamond for a decision, a rectangle for a step, arrows for the order. The conditions and loops in this chapter are the same shapes, with agents in the boxes.

:::photo{src="/lesson-images/langchain4j/ibm-flowchart-template.webp" alt="An IBM flowcharting template, a green plastic stencil with cut-out shapes such as diamonds and rectangles, next to its paper holder listing the symbols" credit="Bubba73 (Jud McCranie)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AIBM_flowchart_template.jpg"}
An IBM flowcharting template and its holder.
:::
:::

:::step{type=concept title="Four workflow shapes"}
| Builder | Runs | Setu uses it to |
|---|---|---|
| `sequenceBuilder()` | Sub-agents one after another (chapter 27) | classify, then answer, then review |
| `conditionalBuilder()` | Each sub-agent whose condition is true | send a message to one desk |
| `loopBuilder()` | Sub-agents again and again, until an exit condition or a maximum | improve a reply until it is good |
| `parallelBuilder()` | Sub-agents at the same time, each on its own thread | (example below) |

For LangChain4j every one of them is an agent itself, so they nest: this chapter's help desk is a sequence whose second step is a
condition and whose third step is a loop.

:::diagram{name="l4j-workflow"}
Four runs, one box for each step. A reply that scores below 0.8 takes two calls more: an edit, and a new score.
:::

Conditions and exit tests are plain Java lambdas (small functions, written `scope -> ...`) that read the scope. So **code**
makes every decision about which step runs next.
:::

:::step{type=example title="Worked example: two checks at once" file="28-workflows/src/main/java/com/setu/Flows.java" line="13-15"}
When two agents do not depend on each other, a parallel workflow runs them at the same time. Here a complaint is summarised
for the duty manager while its urgency is rated (only to read; it is not in your project):

```java
UntypedAgent report = AgenticServices.parallelBuilder()
        .subAgents(summaryAgent, urgencyAgent)          // both read "message" from the scope
        .output(scope -> scope.readState("urgency") + ": " + scope.readState("summary"))
        .build();
Object text = report.invoke(Map.of("message", "The 7:15 was 40 minutes late again and nobody announced anything!"));
```

```text
MEDIUM: The 7:15 service was 40 minutes late again, and no announcements were made.
```

An `UntypedAgent` is a workflow without an interface of its own: you give it a map of values for the scope. `output(...)`
combines what the two agents wrote into one result. LangChain4j runs each agent on its own thread.

Two calls that overlap finish in about the time of the slower one. In three runs of this example the parallel workflow took
1.1 to 1.7 seconds. A sequence of the same two agents took 2.7 to 3.5 seconds. The cost is the same: two calls are two calls.
:::

:::step{type=concept title="Routing with conditions" file="28-workflows/src/main/java/com/setu/TopicClassifier.java" line="10-12"}
`conditionalBuilder()` takes pairs: a condition, and the agent that runs when the condition is true. Here is one that answers
a passenger in the right language (only to read):

```java
UntypedAgent writers = AgenticServices.conditionalBuilder()
        .subAgents(scope -> scope.readState("language", "en").equals("mr"), marathiWriter)
        .subAgents(scope -> !scope.readState("language", "en").equals("mr"), englishWriter)
        .build();
```

`scope.readState("language", "en")` reads the value `language` from the scope. The second argument is the default: the value
you get when nobody has written a language. In a real run with `language` set to `mr`, only the Marathi writer was called.
Without any language, only the English one was.

**Every agent whose condition is true runs.** There is no "else". So check two things when you write conditions:

- They must not overlap. The second quick check shows what happens if they do.
- Together they must cover every case. A message that matches no condition gets no reply at all.

In Setu's desk the value to read is `topic`, which the classifier of chapter 27 writes. It is a `Topic`, an enum, so it can
be compared with `==`. The three desks are in `Experts.java`, each an agent with its own instructions.
:::

:::step{type=task task=conditional_route title="Your turn: route to a desk" file="28-workflows/src/main/java/com/setu/Flows.java" line="17-25"}
`Flows.desks(model)` returns `null`. Make it return a conditional workflow in which exactly one desk answers:

| `topic` in the scope | Who answers |
|---|---|
| `REFUND` | `Experts.RefundDesk` |
| `TIMETABLE` | `Experts.TimetableDesk` |
| `FARES`, `COMPLAINT`, `OTHER`, or nothing at all | `Experts.GeneralDesk` |

Build each desk with the helper method `agent(type, model, outputKey)` at the top of the file. Every desk stores its answer
under the same name, `reply`, because the next step of the help desk reads it there.

Two usual slips:

- **No third desk.** For "Do you sell gift cards?" (topic `OTHER`) no desk runs, and there is no error: the workflow's
  answer is `null`. In the whole help desk the next agent then misses the reply: `Missing argument: reply`.
- **`||` in the third condition.** "Not REFUND **or** not TIMETABLE" is true for every topic, so two desks run.

Press **Check**.
:::

:::step{type=concept title="A loop with a ceiling" file="28-workflows/src/main/java/com/setu/Review.java" line="13-25"}
A loop runs its agents again and again until a condition is true. The station's notice board has room for 200 characters, and
the office writes long notices (only to read):

```java
UntypedAgent shorten = AgenticServices.loopBuilder()
        .subAgents(noticeShortener)                     // reads "notice", writes a shorter "notice"
        .maxIterations(4)
        .exitCondition(scope -> scope.readState("notice", "").length() <= 200)
        .build();
```

A real run with a notice of 318 characters: 250 after the first round, 179 after the second. That fits, so the loop ended
after two calls. With a board of only 100 characters it never got there: the model would not leave out more, and after four
rounds `maxIterations(4)` ended the loop, with 173 characters.

Three things to know:

- **The exit condition is tested after each agent**, not only at the end of a round. With two agents in the loop, the second
  one may never run.
- The first agent always runs: nothing is tested before it.
- **`maxIterations` is a cost ceiling.** Without it the loop may run 2,147,483,647 rounds (the largest `int` in Java), or
  until your budget is gone.

Setu's review loop has two agents, both in `Review.java`. One gives the reply a score, the other writes a better reply:

| Agent | Reads | Writes |
|---|---|---|
| `ReplyScorer` | `reply` | `score`, a number from 0.0 to 1.0 |
| `ReplyEditor` | `reply` | `reply`, a better text |

A model that looks at an answer again and improves it: guides to prompting call this **self-check** or reflection. You can also do
it without agents, with a second question to the model: "Does this answer keep these rules?" Either way it costs more calls.
:::

:::step{type=task task=review_loop title="Your turn: the review loop" file="28-workflows/src/main/java/com/setu/Flows.java" line="27-32"}
`Flows.reviewLoop(model)` returns `null`. Make it return a loop of the scorer and then the editor, each storing its result
under the name in the table above. A score of 0.8 is good enough, and three rounds are the most you want to pay for:

| The scores that come back | What must happen |
|---|---|
| 0.8 at once | One call: the loop ends before the editor runs |
| 0.3, then 0.9 | Score, edit, score: three calls |
| 0.2 every time | Three rounds, six calls, then it stops |

The usual slip is to forget the maximum. With a good reply nothing seems wrong. With a reply that the scorer never likes,
the loop has no end.

`Flows.desk(model)`, below it, joins everything: classifier, desks, review loop. `Trace` prints each model call, the start of
the prompt and then the answer, so you can watch the agents work:

```bash run
cd /workspace/28-workflows && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Three paths through one workflow"}
One real run. Your words may differ:

```text
> I cancelled my Ratnagiri ticket 3 days before, how much do I get back?
  [model call] Which team should handle this passenger message? Answer with...
    -> REFUND
  [model call] You handle refunds. More facts, the refund rules: cancelled ...
    -> You’ll receive a full refund of Rs 420, since you cancelled more than 24 hours before departure. It should arrive within 5 working days.
  [model call] Score this reply to a railway passenger from 0.0 to 1.0: 1.0...
    -> 0.5
  [model call] Rewrite this reply to a railway passenger: at most two sente...
    -> You’re eligible for a full refund of Rs 420 because you cancelled more than 24 hours before departure. Refund processing may take up to 5 working days.
  [model call] Score this reply to a railway passenger from 0.0 to 1.0: 1.0...
    -> 0.9
You’re eligible for a full refund of Rs 420 because you cancelled more than 24 hours before departure. Refund processing may take up to 5 working days.

> When does the Monsoon Mail reach Karjat?
  [model call] Which team should handle this passenger message? Answer with...
    -> TIMETABLE
  [model call] You handle timetable questions, using only the facts. Answer...
    -> The Monsoon Mail reaches Karjat at 18:40.
  [model call] Score this reply to a railway passenger from 0.0 to 1.0: 1.0...
    -> 1.0
The Monsoon Mail reaches Karjat at 18:40.

> the review loop alone, on a bad reply:
  [model call] Score this reply to a railway passenger from 0.0 to 1.0: 1.0...
    -> 0.0
  [model call] Rewrite this reply to a railway passenger: at most two sente...
    -> We’re sorry for the inconvenience. We’re checking on your refund and will share any updates as soon as we can.
  [model call] Score this reply to a railway passenger from 0.0 to 1.0: 1.0...
    -> 0.9
score 0.9: We’re sorry for the inconvenience. We’re checking on your refund and will share any updates as soon as we can.
```

Follow the three paths. The refund message went to the refund desk, which used the 24-hour rule and the fare correctly. The
scorer gave it 0.5, so the editor made the words more careful ("You’ll receive" became "You’re eligible for"), and the
new text passed. The timetable question passed at once. The bad reply ("SO sorry!!!", a free ticket, a call from the manager)
lost its promises in one edit.

Three lessons from the runs in the lab:

1. **Agents multiply calls.** Three jobs took 11 model calls, in five runs of five. Your gateway allows 60 calls a minute, and
   every provider has such a limit. Count the calls of one request before you go live, and set a budget.
2. **A score from a model is a judgement, not a measurement.** The desk wrote exactly the same refund reply many times, and
   the scorer gave it 0.0, 0.4, 0.5 or 0.7. The ceiling keeps the loop safe either way.
3. **A score measures only what its prompt asks for.** In one experiment the editor could read the passenger's message too.
   In five runs of five it then replaced the answer with "Your refund depends on the ticket’s fare and cancellation rules, so
   please check your cancellation receipt for the amount", or words like it. The Rs 420 was gone, and the scorer gave this
   empty reply 1.0: kind, clear, two sentences, no promises. Nothing in its prompt asks whether the reply is **useful**. So
   test the whole desk with golden questions, as in chapter 26, before you trust a loop.
:::

:::step{type=predict title="Guess first"}
:::question
A scorer that never gives more than 0.5 meets Setu's review loop. How many model calls does one review take?
:::
- [ ] Two: one score, then one edit
- [ ] As many as the budget allows
- [x] Six: three scores, three edits
:::explain
Three rounds of two agents, then `maxIterations(3)` ends the loop. In a test with an exit score of 1.1, which nothing can
reach, it was exactly six calls. Notice what runs last: the editor. When the ceiling ends the loop, nobody has scored the text
that goes out.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Two desks' conditions are both true for one message. What happens?
:::
- [ ] Only the desk that you gave first runs
- [x] Both run, and one reply overwrites the other
- [ ] The workflow stops with an error message
:::explain
Agents whose conditions are true run at the same time, and each writes `reply`. The one that finishes last wins. In six runs
with the refund desk and the general desk, both were called and paid for every time. Three times the refund desk's answer was
kept, and three times the general desk's "I don’t know the refund amount". Make the conditions exclusive.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does a parallel workflow save?
:::
- [x] Waiting time, because the calls overlap
- [ ] Money, because two calls are billed as one
- [ ] Tokens, because the agents share one prompt
:::explain
Each call sends its own prompt and is billed as usual. Only the waiting gets shorter.
:::
:::

:::step{type=deep-dive title="Go deeper: workflows in practice"}
**Exit at the end.** `.testExitAtLoopEnd(true)` checks the exit condition only after a whole round. Use it when every agent
of the loop must run before the loop may stop.

**Errors.** Every workflow builder has `.errorHandler(...)`. It decides what happens when an agent fails: run it again, put a
result of your own in its place, or stop. Rate limits (`429`) are worth another try after a pause. A missing scope value is a
bug: repair it.

**Parallel over a list.** `parallelMapperBuilder()` runs one agent for each item of a list in the scope, for example
one summary per complaint in a batch.

**Human in the loop.** `humanInTheLoopBuilder()` adds a step that waits for a person, for example a manager approving
a refund above a limit before the reply goes out.
:::

:::step{type=recap}
You can now:

- choose between sequence, condition, loop and parallel workflows;
- route a message to one agent with `conditionalBuilder()` and exclusive conditions;
- improve an answer with a scored loop, and cap its cost with `maxIterations`;
- count the model calls a workflow makes, and expect its paths to vary.

Next, chapter 29: supervisor agents. A model plans which agents to call, and in which order.

:::photo{src="/lesson-images/langchain4j/l4j-28-notes.webp" alt="Handwritten notes titled Workflows, code decides the path, agents do the steps: a workflow joins agents with code, one after another, by a condition, in a loop or at the same time, and every workflow is itself an agent; classify, a condition picks one desk, score the reply, edit if below 0.8, stop at 0.8 or after 3 rounds; three jobs took 9 to 11 model calls; a scorer that never passes took exactly 6 calls; with no desk for a topic the answer is null; with two true conditions both run and either reply may win" ai="true"}
One page of notes for this chapter. (The three jobs took 9 to 11 calls with an older model; today they take 11.)
:::
:::
