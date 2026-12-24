:::step{type=story title="A request nobody planned for"}
Chapter 28's workflows handle the messages the railway expected: refunds, timetables, complaints. Then a family
writes: "We are 2 adults going from Pune to Ratnagiri next Sunday. What is the date, and the total fare?" That needs
a date, a fare and some arithmetic, in an order no workflow was written for.

You could write one more workflow. Or you could let a model **plan**: give it a set of agents with clear
descriptions, and let it decide which to call, with which arguments, until the request is done. LangChain4j calls
that model a **supervisor**, and this is what its documentation calls **pure agentic AI**.

:::mission
Give a fare agent its tool, then build a supervisor that plans over the fare agent and a date agent and answers with
a summary.
:::
:::

:::step{type=history title="A model that chooses the tools"}
:::before{title="Every step written by hand"}
In a workflow, a programmer decides every step. That is predictable, and it means every new kind of request needs
new code.
:::

In **March 2023** Microsoft researchers published **HuggingGPT**: a language model that read a request, chose which
specialist models from the Hugging Face hub to run, in which order, and combined their results. A model as a
**controller** of other models. The same year, plan-and-execute agents split the work into a **planner** that writes
the next step and **workers** that do it. Through 2024 and 2025, frameworks made the idea a standard building block:
a supervisor agent over a team of sub-agents, as in LangGraph's supervisor and LangChain4j's `supervisorBuilder()`.

:::solved
**Requests nobody planned for.** A supervisor can combine its agents in new ways for new requests. The price is
predictability: you no longer know in advance how many calls a request will take, or that the plan will be right.
:::

:::timeline
- **2022** ReAct: a model chooses its next action (chapter 27).
- **2023** HuggingGPT: a model as controller of other models; planner and worker agents.
- **2024 to 2025** Supervisor agents in agent frameworks, including LangChain4j.
:::
:::

:::step{type=concept title="Agents with tools" file="29-supervisor/src/main/java/com/setu/Specialists.java" line="13-24"}
The sub-agents are small, and each says exactly what it does:

```java
public interface FareAgent {
    @UserMessage("Use the fare tool to find the fare from Pune to {{destination}} for one adult. Return only the number.")
    @Agent("Finds the fare in rupees from Pune to a station, for one adult")
    int fare(@V("destination") String destination);
}
```

An agent can have tools, exactly like the AI Service in chapter 19: you give its builder an object with `@Tool` methods. A
luggage agent, for example, that looks up fees in Java (only to read):

```java
LuggageAgent luggage = AgenticServices.agentBuilder(LuggageAgent.class)
        .chatModel(model)
        .tools(new LuggageTools())        // the Java methods that this agent's model may call
        .outputKey("luggageFee")
        .build();
```

So the fare agent never guesses a fare, and the date agent never guesses a date: each asks Java.

The `@Agent` description matters more here than anywhere else in the course. The supervisor's model reads only the agents'
names, descriptions and arguments to decide what to call. A vague description leads to a wrong plan.
:::

:::step{type=task task=tool_agent title="Your turn: the fare agent" file="29-supervisor/src/main/java/com/setu/Supervisor.java" line="18-22"}
`Supervisor.fareAgent(model)` returns `null`. Make it return an agent built from the `Specialists.FareAgent` interface:

- `fare("Ratnagiri")` returns `420`, and the number comes from the `fare` method in `RailTools`;
- in the shared scope, the answer is called `fare`.

`dateAgent(model)`, below it in the file, is an agent of the same kind. Read it first.

The usual slip is to leave out the tools. Everything compiles, but the agent's model has no fare tool. In a real run it wrote
a sentence where the method needs an `int`, and the run stopped with:

```text
OutputParsingException: Failed to parse "I can’t access the fare tool." [...] into java.lang.Integer
```

Press **Check**.
:::

:::step{type=concept title="How a supervisor plans" file="29-supervisor/src/main/java/com/setu/Supervisor.java" line="11-13"}
A supervisor is built from a model and the agents it may call. The lost-property office could have one (only to read):

```java
SupervisorAgent office = AgenticServices.supervisorBuilder()
        .chatModel(model)
        .subAgents(shelfAgent, addressAgent)
        .supervisorContext("Never tell a passenger the address of another passenger.")
        .responseStrategy(SupervisorResponseStrategy.LAST)
        .build();
String reply = office.invoke("Do you have a black umbrella, and where can I fetch it?");
```

Calling `invoke(request)` runs a loop:

1. The **planner** (your model, with LangChain4j's own instructions) gets the request, the list of agents, and the last
   result. It answers with the next step as JSON: `{"agentName":"date$1","arguments":{"day":"Sunday"}}`. LangChain4j gives
   each agent a name: its method, a `$`, and its number in the list.
2. LangChain4j runs that agent with those arguments and stores its result.
3. Back to the planner with the new result, until it answers with the agent name `done` and a recap of what was found.

LangChain4j's instructions tell the planner to do things *"in small steps"*, *"never taking any shortcuts or relying on your
own knowledge"*. Two settings shape the answer:

| Setting | What it does |
|---|---|
| `responseStrategy(...)` | `LAST` (the default): the result of the agent that ran last. `SUMMARY`: the planner's recap. `SCORED`: a model picks the better of the two |
| `supervisorContext("...")` | House rules, added to the planner's instructions: things that the agents' descriptions cannot say |

:::diagram{name="l4j-supervisor"}
The seven model calls of one request, with the tokens of each.
:::
:::

:::step{type=task task=supervisor_agent title="Your turn: the supervisor" file="29-supervisor/src/main/java/com/setu/Supervisor.java" line="32-37"}
`Supervisor.supervisor(model)` returns `null`. Make it return a supervisor that can answer the family:

- it plans with the model it is given, and may call your fare agent and the date agent;
- it knows the house rules in `CONTEXT`, a text at the top of the file (read it first);
- the family asked for a date **and** a total, so the answer must be the planner's recap, not one agent's result.

Two usual slips:

- **No recap.** The default answer is the last agent's result. In a real run the family got `420` and nothing else.
- **No house rules.** What happens then is part of the next step.

The program sends two requests: the family's, and one for a town that Sahyadri Rail does not serve. `Trace` prints every
model call with its tokens, what the model read last, and what it wrote:

```bash run
cd /workspace/29-supervisor && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Careful: a confident plan with a wrong total"}
One real run. Your dates and words will differ:

```text
> We are 2 adults going from Pune to Ratnagiri next Sunday. What is the date, and the total fare?
  [437 in, 23 out] The user request is: 'We are 2 adults going from Pune to Rat...
    -> {"agentName":"date$1","arguments":{"day":"Sunday"}}
  [220 in, 20 out] Use the date tool to find the date of the next Sunday. Retur...
    -> please call the tool nextDate {"dayOfWeek":"SUNDAY"}
  [257 in, 9 out] The tool nextDate answered 2026-12-27
    -> 2026-12-27
  [545 in, 19 out] The user request is: 'We are 2 adults going from Pune to Rat...
    -> {"agentName":"fare$0","arguments":{"destination":"Ratnagiri"}}
  [236 in, 19 out] Use the fare tool to find the fare from Pune to Ratnagiri fo...
    -> please call the tool fare {"destination":"Ratnagiri"}
  [266 in, 4 out] The tool fare answered 420
    -> 420
  [650 in, 44 out] The user request is: 'We are 2 adults going from Pune to Rat...
    -> {"agentName":"done","arguments":{"response":"Next Sunday is December 27, 2026. The fare is ₹420 per adult, so the total for 2 adults is ₹840."}}
Next Sunday is December 27, 2026. The fare is ₹420 per adult, so the total for 2 adults is ₹840.
```

The plan is good, and so is the answer. It took **seven model calls**. Three of them only decide what to do next, and they
are the biggest: 437, 545 and 650 tokens in, growing as the results pile up. A fixed workflow with the same two agents would
take four calls. That is the price of planning.

Now the second request:

```text
> What is the fare for 2 adults to Goa next Sunday?
  [...]
  [234 in, 18 out] Use the fare tool to find the fare from Pune to Goa for one ...
    -> please call the tool fare {"destination":"Goa"}
  [272 in, 4 out] The tool fare answered Sahyadri Rail does not go to Goa
    -> 0
  [613 in, 44 out] The user request is: 'What is the fare for 2 adults to Goa n...
    -> {"agentName":"done","arguments":{"response":"The fare is ₹0 per adult, so the total for 2 adults is ₹0. Next Sunday is December 27, 2026."}}
The fare is ₹0 per adult, so the total for 2 adults is ₹0. Next Sunday is December 27, 2026.
```

A free trip to a town without a station. It happened in every run in the lab, six of six. Nothing failed, no error was
logged, and the answer sounds sure. Read the trace to see where the truth was lost. The tool said it clearly: *Sahyadri Rail
does not go to Goa*. But the fare agent's method returns an `int`, and an `int` cannot say "there is no such train". So its
model wrote `0`, and the planner believed it.

A house rule repairs it. In `Supervisor.java`, add one sentence to the end of `CONTEXT`:

```text
A fare of 0 means that Sahyadri Rail does not go to that station.
```

Put a space before it, inside the quotes, and run the program again. With this rule the lab got "Sahyadri Rail does not go to
Goa, so there is no fare for 2 adults" in six runs of six. The sturdier repair is in the code: a return type that has room
for "no such station", such as a record with a price and a message. And put this question into the golden set of chapter 26,
so the mistake cannot come back unnoticed.

The two rules that were already in `CONTEXT` have stories too:

- **The fare is for ONE adult.** An older model, gpt-4o-mini, called 420 the total for two. Today's model gives 840 even
  without the rule (eight runs of eight). Keep the rule: one day your provider will change the model again.
- **Answer in English.** LangChain4j asks the planner to answer *"in the same language as the user request"*. In eight runs
  without any house rules the numbers were right every time, but the English question was answered seven times in Hindi and
  once in Spanish. With the rule: ten answers of ten in English.
:::

:::step{type=predict title="Guess first"}
:::question
When should Setu use a supervisor instead of a workflow?
:::
- [ ] For every message, because a planning model is smarter
- [ ] For money questions, because a planner checks every sum
- [x] For requests that no workflow covers
:::explain
Prefer the simplest thing that works: workflows for the requests you know, a supervisor for the unusual ones. Its price is more
model calls and less certainty, so give it a ceiling and test it with golden questions.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does the supervisor's planner know about each agent?
:::
- [x] Its name, its description and its arguments
- [ ] Its prompt, its tools and its Java code
- [ ] Its description, its tools and its price per call
:::explain
That is all it plans with. The fare tool says "Children under 5 travel free", but the planner never sees a tool's text. For a
family with a child of 4 it answered: "The child’s fare is not included because no child fare information was provided." So
write descriptions as carefully as code.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
With `responseStrategy(LAST)`, what would the family have received?
:::
- [ ] The date and the total, without the reasons
- [x] `420`, the last agent's result
- [ ] Nothing, because `LAST` waits for a second request
:::explain
In two real runs the whole answer was `420`. `LAST` returns what the last agent wrote. `SUMMARY` returns the planner's recap
of everything that was found.
:::
:::

:::step{type=deep-dive title="Go deeper: supervisors safely"}
**A ceiling.** `.maxAgentsInvocations(n)` caps how many agents one request may call, like `maxIterations` for loops. Without
it the cap is 10.

**Typed supervisors.** `supervisorBuilder(MySupervisor.class)` gives the supervisor your own interface instead of
`SupervisorAgent`, and `@SupervisorAgent` declares one with annotations.

**Context strategy.** `.contextGenerationStrategy(...)` chooses what the planner remembers between steps: its own
chat memory, a summary of what the agents did, or both.

**Agents across services.** The agentic module can also call agents served elsewhere over the **Agent2Agent (A2A)**
protocol (`a2aBuilder(url)`), the agent-to-agent counterpart of chapter 20's MCP.
:::

:::step{type=recap}
You can now:

- explain a supervisor: a planner model choosing agents and arguments step by step;
- give agents tools, and write descriptions a planner can plan with;
- choose a response strategy, and add house rules with `supervisorContext`;
- spot a confidently wrong plan, and fix it with context, a tool and an eval.

Next, chapter 30: the capstone. Setu goes live as one Spring Boot app with everything from this course.

:::photo{src="/lesson-images/langchain4j/l4j-29-notes.webp" alt="Handwritten notes titled Supervisor agents, a model plans which agents to call: a planner model reads the request and each agent name, description and arguments, picks the next agent and repeats until it answers done; request, planner picks an agent, agent uses its tool, planner reads the result, done with a summary; 7 model calls, the planner 3 the biggest; no context gave 420 for two adults, wrong; with context 840, right; the LAST strategy answered just 420" ai="true"}
One page of notes for this chapter. (The wrong 420 for two adults came from an older model; see "Careful" above.)
:::
:::
