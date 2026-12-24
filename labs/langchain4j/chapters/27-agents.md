:::step{type=story title="One assistant, too many jobs"}
Setu's help desk now gets complaints, refund requests and timetable questions in one stream, and the operations
team wants each message to reach the right team with a kind first reply. One prompt could try to do all of it:
"Decide the team, then write a reply, then...". Prompts like that grow, become hard to test, and fail in ways
that are hard to find.

The alternative is to split the work. One small AI Service **classifies** the message. Another **writes** the reply,
knowing the team. Each has one job and one prompt you can test alone. LangChain4j's **agentic** module calls each
of them an **agent**, and lets you join agents into **workflows**.

:::mission
Turn a classifier into an agent that stores its answer in a shared scope, then join it with a reply-writer in a
sequence.
:::
:::

:::step{type=history title="From ReAct to agent frameworks"}
:::before{title="One prompt, one answer"}
Until 2022, applications used a language model for one step: a prompt in, a text out. Anything with several steps
was ordinary code around it.
:::

In **October 2022** Shunyu Yao and colleagues published **ReAct**: a model that alternates reasoning and actions
(calling tools), observing each result before the next step. In **2023** projects like **AutoGPT** (March) and
**BabyAGI** (April) let a model plan and run its own steps towards a goal; they were exciting and unreliable, often
looping or wandering off. Frameworks for teams of agents followed, such as Microsoft's **AutoGen** (2023).

In **December 2024** Anthropic's essay *Building effective agents* drew the line most teams now use: **workflows**,
where code decides the order of the steps, and **agents**, where the model decides. Its advice was to prefer the
simplest one that works. LangChain4j's `langchain4j-agentic` module, released in **2025**, offers both. (It is still a beta
module: this lab uses version `1.25.0-beta35`, and names may change.)

:::solved
**Small, testable steps.** Each agent is an AI Service with one job; workflows join them with code you can read.
When something fails you know which step it was.
:::

:::timeline
- **2022** ReAct: reason, act, observe.
- **2023** AutoGPT, BabyAGI, AutoGen.
- **2024** Workflows versus agents (Anthropic).
- **2025** LangChain4j's agentic module.
:::
:::

:::step{type=concept title="An agent is an AI Service with a description and an output key" file="27-agents/src/main/java/com/setu/TopicClassifier.java" line="8-13"}
One word, two meanings. LangChain4j calls **every step** of such a system an agent, also a small one that only sorts messages.
In Anthropic's stricter sense, an agent decides for itself what to do next. By that meaning, today's two small agents make a
**workflow**: your code decides who works when. The first one that decides for itself is chapter 29's supervisor. In the code,
the names and this lesson, "agent" has LangChain4j's wide meaning.

`TopicClassifier` looks like chapter 15's classifier, with one new annotation:

```java
public interface TopicClassifier {
    @UserMessage("Which team should handle this passenger message? Answer with one word. Message: {{message}}")
    @Agent("Decides which team should handle a passenger message")
    Topic classify(@V("message") String message);
}
```

`@Agent` gives the agent a **description**, which other parts of the system (and in chapter 29, another model) read
to know what it does. Its name, if you do not choose one, is the name of the method, `classify`. `@V("message")` names the
argument, so the agent can read it from the scope.

Agents share an **agentic scope**: a map of named values for one run. An agent reads its arguments from the scope by
their `@V` names, and writes its result to the scope under its **output key**:

| Agent | Reads | Writes |
|---|---|---|
| `TopicClassifier` | `message` | `topic` (a `Topic`) |
| `ReplyWriter` | `message`, `topic` | `reply` (a `String`) |

That is how agents pass work to each other without knowing each other: through names in the scope.
:::

:::step{type=example title="Worked example: building the writer agent" file="27-agents/src/main/java/com/setu/Agents.java" line="18-23"}
`Agents.writer(model)` is already written. An agent is built like an AI Service, by `AgenticServices` instead of
`AiServices`:

```java
AgenticServices.agentBuilder(ReplyWriter.class)
        .chatModel(model)
        .outputKey("reply")    // its answer goes into the scope as "reply"
        .build();
```

The result is a normal Java object: `writer.write("My train was late", Topic.COMPLAINT)` works on its own, which
makes each agent easy to test. The output key only matters when agents work together: it is the name under which the others
find this agent's answer.
:::

:::step{type=task task=first_agent title="Your turn: the classifier agent" file="27-agents/src/main/java/com/setu/Agents.java" line="12-16"}
`Agents.classifier(model)` returns `null`. Make it return an agent built from the `TopicClassifier` interface:

- it uses the model it is given;
- it works alone: for "The train was late again!" it returns `Topic.COMPLAINT`;
- in a workflow, the next agent finds its answer. The table above says under which name `ReplyWriter` looks for it.

`writer(model)`, below it in the file, is an agent of the same kind.

The usual slip: leaving out the output key. The agent still works alone, but in the workflow the writer finds no topic, and
the run stops with `Missing argument: topic`.

Press **Check**.
:::

:::step{type=concept title="A sequence: one agent after another" file="27-agents/src/main/java/com/setu/Agents.java" line="25-30"}
The simplest workflow runs agents in order. The lost-property office has one with three agents (only to read; it is not in
your project):

```java
LostItemWorkflow office = AgenticServices.sequenceBuilder(LostItemWorkflow.class)
        .subAgents(describer, finder, letterWriter)      // they run in this order
        .outputKey("letter")                             // what the workflow gives back
        .build();
String letter = office.handle("I left a black umbrella on the Monsoon Mail");
```

`LostItemWorkflow` is an interface with one method, `handle(@V("message") String message)`. A call puts `message` into a new
scope. Then the agents run one after another, and each finds what the ones before it wrote:

| Agent | Reads | Writes |
|---|---|---|
| `describer` | `message` | `item`: what was lost |
| `finder` | `item` | `match`: the closest thing on the shelf |
| `letterWriter` | `message`, `match` | `letter` |

At the end the workflow takes `letter` out of the scope and returns it. Setu's desk works the same way, with two agents:

:::diagram{name="l4j-sequence"}
The refund message: what the scope holds after each step, and what each step cost.
:::

The order is **code**, not a model's decision: the describer always runs first. That is what makes this a workflow.
:::

:::step{type=task task=sequence_workflow title="Your turn: the help desk workflow" file="27-agents/src/main/java/com/setu/Agents.java" line="25-30"}
`Agents.desk(model)` returns `null`. Make one `DeskWorkflow` out of your two agents, as a LangChain4j sequence: a passenger's
message goes in, and the writer's reply comes out.

- The classifier runs first, then the writer, both with the model that `desk` was given. LangChain4j runs them, as in the
  lost-property office; your own code calls neither of them.
- One call of `handle(...)` makes exactly two calls to the model.
- `handle(...)` returns the text that the writer wrote.

Two usual slips:

- **The writer first.** It runs before anyone has written a topic, and the run stops with the same `Missing argument:
  topic`.
- **No output key on the workflow.** Both agents run, and both calls are paid for, but `handle(...)` returns `null`: nobody
  said which value of the scope is the answer.

Now run it:

```bash run
cd /workspace/27-agents && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Two agents at the help desk" file="27-agents/src/main/java/com/setu/ReplyWriter.java" line="11-15"}
One real run. Your words will differ:

```text
classifier alone: REFUND

> I cancelled yesterday, where is my money?
I’m sorry for the worry. The REFUND team will handle your cancellation refund.

> The 7:15 was 40 minutes late again and nobody announced anything!
I’m sorry the 7:15 was delayed and you weren’t kept informed. Our Complaints team will look into this and follow up with you.
```

The classifier alone answered `REFUND`, already a Java enum (chapter 15's structured output). In the workflow, each
message took two model calls: the writer received the topic from the scope and named the right team. The gateway's log shows
what the split costs:

| Message | Classifier | Writer |
|---|---|---|
| refund | 55 tokens in, 5 out | 269 in, 20 out |
| late train | 62 in, 6 out | 277 in, 34 out |

The classifier's calls are small: a short prompt and one word. The writer's are larger, because they carry Setu's system
message with all its facts.

**Was the split worth it?** We gave the same two messages to a single prompt that asks for both at once, the team and the reply,
as a record (chapter 15). Three times each:

| | Calls | Refund message | Late train | Time |
|---|---|---|---|---|
| two agents | 2 | 324 tokens in, 25 out | 339 in, 39 out | 2.6 seconds |
| one prompt | 1 | 317 in, 33 out | 324 in, 37 out | 1.3 seconds |

The same teams, about as many tokens, and half the time. For a desk as small as this one, the single prompt is the better choice:
that is what "prefer the simplest one that works" means. The split begins to pay when a part gets a life of its own: when you
test the classifier alone on a hundred old messages, when only the hard step gets the stronger model, or when the topic decides
what happens next. That last one is chapter 28.

Now read the replies like a passenger. "The REFUND team", in capitals, is the enum's name leaking into the text, because the
prompt passes `{{topic}}` as it is. In the lab it happened in every refund reply. Splitting makes such a detail easy to fix,
because you know which agent wrote it. In `ReplyWriter.java`, add one sentence to the end of the prompt:

```text
Write the name of the team in small letters.
```

Run it again. In three runs of the lab all six replies then said "the refund team" or "our complaint team". The classifier
did not change, so nothing about it had to be tested again.
:::

:::step{type=predict title="Guess first"}
:::question
You remove the output key from the classifier. What happens when the workflow runs?
:::
- [ ] The writer reads the message itself and guesses the topic
- [x] The writer finds no `topic` in the scope, and the run stops
- [ ] Nothing changes: the writer runs after the classifier anyway
:::explain
Agents only meet through the scope. A value that nobody writes is a value that nobody can read. The error says so: `Missing
argument: topic`.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In this chapter's workflow, who decides that the classifier runs before the writer?
:::
- [ ] The model, which reads both descriptions
- [ ] The classifier, which calls the writer when it is done
- [x] Your code: the order of `subAgents(...)`
:::explain
In a workflow the steps are fixed by code. Chapter 29 shows the other kind, where a model decides.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What is the description in `@Agent("...")` for?
:::
- [x] It tells other parts of the system what this agent does
- [ ] It is sent to the agent's own model as a system message
- [ ] It is a comment for programmers and has no use at run time
:::explain
In a workflow it documents the agent. In chapter 29 a supervisor model reads it to choose which agent to call. The agent's own
instructions are in `@SystemMessage` and `@UserMessage`.
:::
:::

:::step{type=deep-dive title="Go deeper: agents and their scope"}
**Reading the scope.** `invokeWithAgenticScope(...)` on an untyped agent (`UntypedAgent`, which takes a `Map` of
arguments) returns the result and the whole scope, so
a test can check every intermediate value (`scope.readState("topic")`).

**Non-AI agents.** A step does not have to call a model. Plain Java methods can be agents too
(`AgenticServices.agentAction(...)` or an `@Agent` method on a class), for example to look up a booking in a database
between two model steps.

**Declarative style.** The module also lets you describe whole workflows with annotations such as
`@SequenceAgent(subAgents = {...})`, if you prefer configuration to builder code.

**Memory.** An agent can have chat memory like any AI Service, with a `@MemoryId` argument, so a multi-turn
conversation keeps its context across runs.
:::

:::step{type=recap}
You can now:

- say what LangChain4j calls an agent, what Anthropic calls one, and which of the two a workflow is;
- judge whether a job needs two agents, or whether one prompt does it as well and faster;
- build an agent with `AgenticServices.agentBuilder(...)`, a description and an output key;
- pass values between agents through the agentic scope;
- join agents in a sequence with `sequenceBuilder(...)`.

Next, chapter 28: more workflows. Loops that improve an answer, conditions that route a message, and agents that run
in parallel.

:::photo{src="/lesson-images/langchain4j/l4j-27-notes.webp" alt="Handwritten notes titled Agents, small AI Services joined by a shared scope: an agent is an AI Service with a description and an output key, and agents pass work through the scope, a map of named values for one run; message, classifier writes topic, writer reads message and topic, writer writes reply, workflow returns reply; classifier 56 tokens in and 2 out; writer 270 in and 24 out; no output key or writer first gives Missing argument topic; in a sequence, code decides the order" ai="true"}
One page of notes for this chapter. (Its token counts are from an older model and differ a little from today's.)
:::
:::
