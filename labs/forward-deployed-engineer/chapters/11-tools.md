:::step{type=story title="Questions the wording cannot answer"}
Sunil, the senior adjuster, tries Claimdesk's lookup on Thursday and asks: "Is policy DS-POL-40185 in force on 4 October,
and what is its deductible?"

The wording cannot answer that. Each policy has its own dates and its own deductible, and they live in Deccan Shield's
database, which changes every day. The model has never seen that database, and must not guess it.

What the model **can** do is decide that it needs to look the policy up, and say which policy. Your code then does the
looking up, and gives the result back. This is a **tool**: a function your program offers to the model, described in
words, which the model may ask you to run.

In this chapter Claimdesk gets its first tool, `get_policy`, and the loop that runs it. At the end you will see the real
model make a mistake that teaches the most important rule about tools.

:::mission
Describe a tool the model can ask for, run it safely when asked, and write the loop that goes back and forth until the
model answers, with a limit.
:::
:::

:::step{type=concept title="How a tool call works" file="11-tools/agent.py" line="29-32"}
The model never runs anything. The conversation goes like this:

1. Your code sends the question **and a description of the tools** (`tools=TOOLS`).
2. The model answers, not with text, but with a **tool call**: "call `get_policy` with `{"policy_no": "DS-POL-40185"}`".
3. Your code runs `get_policy` itself, in your process, with your database access.
4. Your code sends the conversation back, now with a **tool message** holding the result.
5. The model writes the answer, using the result.

So you stay in control: the model can only **ask** for what you described, and you decide what actually happens.

:::diagram{name="fde-tool-loop"}
The loop with Sunil's question. The answer in the picture is a real one, from the model of November 2026 (gpt-4o-mini),
mistake included. The last try step comes back to it.
:::

A tool description has three parts, all read by the model:

| Part | Example | Good practice |
|---|---|---|
| `name` | `get_policy` | a clear verb and noun |
| `description` | "Looks up one Deccan Shield motor policy by its number (like DS-POL-40185). Returns ..." | what it returns, in which units, and the input's format |
| `parameters` | a JSON schema: one string, `policy_no`, required | as narrow as possible; each parameter can have a `description` of its own, for example its format |

The description is a **prompt** for the model: a vague one ("gets data") makes the model call the tool at the wrong
time, or with the wrong argument.
:::

:::step{type=example title="Worked example: one tool, by hand"}
This is only to read; it is not in your project. A tool for a library:

```python
TOOLS = [{
    "type": "function",
    "function": {
        "name": "find_book",
        "description": "Finds a book by its id. "
                       "Returns title, shelf and whether it is on loan.",
        "parameters": {
            "type": "object",
            "properties": {"book_id": {"type": "string",
                                       "description": "like BK-0042"}},
            "required": ["book_id"],
        },
    },
}]

def run_tool(name, arguments):
    if name != "find_book":
        return json.dumps({"error": f"unknown tool {name}"})
    args = json.loads(arguments)
    book = BOOKS.get(args["book_id"])
    return json.dumps(book or {"error": "no such book"})
```

- `"type": "function"` and the `function` object are the shape the chat API expects.
- `parameters` is a JSON schema, like chapter 9's: here one required string. The format of the id stands next to it. It could also
  stand in the tool's own description: the model reads both.
- The model sends the arguments as **JSON text**, so `json.loads(arguments)` turns them into a dict.
- The result goes back as JSON text too. For a missing book it returns `{"error": ...}`, never `null`: the model must be
  told clearly that the thing does not exist, or it may invent it.
- An unknown tool name returns an error and runs **nothing**. Never let a name the model sends pick arbitrary code.
:::

:::step{type=predict title="Guess first"}
:::question
The model is offered `get_policy` and asked "Who holds policy DS-POL-99999?". The policy does not exist. What should
`run_tool` send back?
:::
- [ ] An empty text, because there is nothing to send
- [x] An error that names the number: "no policy DS-POL-99999"
- [ ] The policy with the nearest number, because most wrong numbers are typing mistakes
:::explain
Silence leaves the model guessing, and the nearest policy belongs to somebody else. A clear error lets it answer correctly:
"there is no such policy, please check the number".
:::
:::

:::step{type=try title="No tools yet"}
```bash run
cd /workspace/11-tools && python agent.py
```

```text
Q: Is policy DS-POL-40185 in force on 4 October 2026, and what is its deductible?
   tool calls: []
   answer: 
Q: Who holds policy DS-POL-99999?
   tool calls: []
   answer: 
```

No tool, no loop, no answer.
:::

:::step{type=task task=policy_tool title="Your turn: the get_policy tool"}
Two parts, both in `agent.py`:

1. Describe **one** tool in `TOOLS`: `get_policy`, with one required text parameter, `policy_no`. The description tells the
   model what comes back (holder, registration, vehicle, start and end dates, sum insured and deductible in rupees). What a policy
   number looks like (`DS-POL-12345`) stands there too, or in the description of `policy_no`.
2. Write `run_tool(name, arguments)`. `arguments` arrives as JSON text, and the result goes back as JSON text:

| The model asks for | `run_tool` returns |
|---|---|
| `get_policy` with `{"policy_no": "DS-POL-40185"}` | the policy: `{"policy_no": "DS-POL-40185", "holder": "F. Shaikh", ...}` |
| `get_policy` with `{"policy_no": "DS-POL-99999"}` | `{"error": "no policy DS-POL-99999"}` |
| any other name, for example `delete_policy` | an `{"error": ...}`, and nothing runs |

The function `get_policy` (line 20) is already written. Play the model yourself, and ask for these three. (Inside the double
quotes of the command, `\"` stands for one quote mark of the JSON.)

```bash run
cd /workspace/11-tools && python -c "from agent import run_tool; print(run_tool('get_policy', '{\"policy_no\": \"DS-POL-40185\"}')); print(run_tool('get_policy', '{\"policy_no\": \"DS-POL-99999\"}')); print(run_tool('delete_policy', '{}'))"
```

```text
{"policy_no": "DS-POL-40185", "holder": "F. Shaikh", "vehicle_reg": "MH12GH9012", "vehicle": "car", "start_date": "2026-04-01", "end_date": "2027-03-31", "sum_insured": 650000, "deductible": 2000}
{"error": "no policy DS-POL-99999"}
{"error": "unknown tool delete_policy"}
```

(The words of the last error are yours.) Press **Check**.
:::

:::step{type=history title="From reasoning to acting"}
:::before{title="Before: models that could only talk"}
Early chat models could only produce text. To use a calculator or a database, developers parsed the text for commands,
which broke as soon as the model phrased things differently.
:::

In October 2022, Shunyu Yao and colleagues published **ReAct**, short for "reasoning and acting": a model alternates
between thinking and calling tools, reading each result before the next step. In June 2023 OpenAI added **function
calling** to its API: tools described as JSON schemas, and tool calls returned as structured data, not text to parse.

The safety principle behind giving a program only the tools it needs is much older. In 1975 Jerome Saltzer and Michael
Schroeder listed the **principle of least privilege**: every program should have only the access it needs for its job.
`get_policy` reads one policy; it cannot pay a claim or change an address.

:::solved
Models ask for actions in a structured form; programs decide what actually runs, with as little power as the job needs.
:::

:::timeline
- **1975** Saltzer and Schroeder describe least privilege.
- **October 2022** The ReAct paper.
- **June 2023** Function calling in the OpenAI API.
- **Today** Agents are mostly loops of model calls and tool calls, with limits.
:::

:::funfact
The word "agent" for a program acting on someone's behalf is decades older than language models; it was common in AI
research in the 1990s.
:::
:::

:::step{type=concept title="The loop, and why it needs a limit" file="11-tools/agent.py" line="43-51"}
One tool call is one round trip. A question may need several: look up a policy, then another. So the code runs a
**loop**:

```text
send messages -> tool calls?  yes -> run them, append results, send again
                              no  -> that is the answer
```

The messages list grows each turn. After the model asks for a tool, two kinds of message are added:

1. the model's own message, which holds its tool calls;
2. one **tool message** for each call, with the result.

Here is the library's conversation after one round, as data (only to read):

```python
messages = [
    {"role": "system", "content": "You are a librarian."},
    {"role": "user", "content": "Is BK-0042 on loan?"},
    {"role": "assistant", "tool_calls": [            # the model's own message
        {"id": "call_7", "type": "function",
         "function": {"name": "find_book", "arguments": '{"book_id": "BK-0042"}'}}]},
    {"role": "tool", "tool_call_id": "call_7",       # our answer to that call
     "content": '{"title": "Pune by Night", "shelf": "S7", "on_loan": true}'},
]
```

- The `tool_call_id` links each result to the call that it answers, because the model may ask for several at once. Every call
  needs its answer: with one missing, OpenAI refuses the whole request.
- In Python, the model's message is the object `completion.choices[0].message`. You may append that object as it is. Its
  `tool_calls` is a list, or `None` when the model wrote an answer. Each call has `call.id`, `call.function.name` and
  `call.function.arguments`.

Then the model is asked again, with the longer list.

Why `max_turns`? A model can keep asking for tools (the same lookup again, or one after another) and never answer. Each
turn is a paid call and a few seconds. Without a limit, one confused question becomes a loop that spends money until
something times out. After `max_turns` calls without an answer, stop and say so plainly. An honest "I stopped" is a
result; an endless loop is an incident.

`calls` records every tool call as `(name, arguments)`, in order. That list is how you will debug (and later evaluate)
what the model actually did.
:::

:::step{type=task task=tool_loop title="Your turn: the agent loop"}
Write `run_agent(question, openai=None, max_turns=4)`. It returns two things: the answer, and the list of the tool calls that
were made, each as `(name, arguments)`.

- The conversation starts with `SYSTEM` and the question. Every call uses `MODEL`, `temperature=0` and offers `TOOLS`. The client
  works as in chapter 8: the one that is passed, or else one from `client()`.
- When the model's message has no tool calls, its text is the answer.
- When it asks for tools, its message and one tool message for **each** call join the conversation. `run_tool` gives the
  results. Then the model is asked again.
- After `max_turns` model calls without an answer, the answer is `Stopped after 4 model calls without an answer.`, with the
  real number.

Try your loop with the real model. This question needs two policies:

```bash run
cd /workspace/11-tools && python -c "from agent import *; answer, calls = run_agent('Which has the higher deductible, DS-POL-40185 or DS-POL-40000?'); print(calls); print(answer)"
```

```text
[('get_policy', '{"policy_no": "DS-POL-40185"}'), ('get_policy', '{"policy_no": "DS-POL-40000"}')]
DS-POL-40185 has the higher deductible: ₹2,000, compared with ₹1,000 for DS-POL-40000.
```

It asked for both at once, in three of our three runs, and compared the two results. Now allow it only one call:

```bash run
cd /workspace/11-tools && python -c "from agent import *; print(run_agent('Who holds policy DS-POL-40185?', max_turns=1)[0])"
```

```text
Stopped after 1 model calls without an answer.
```

The one call went to asking for the tool, so there was none left for the answer. Press **Check**. It includes a model that
asks for two policies at once, and one that asks for tools forever.
:::

:::step{type=try title="It looked it up. Then we asked it to add up."}
First Sunil's question, with the real model:

```bash run
cd /workspace/11-tools && python agent.py
```

```text
Q: Is policy DS-POL-40185 in force on 4 October 2026, and what is its deductible?
   tool calls: [('get_policy', '{"policy_no":"DS-POL-40185"}')]
   answer: Yes. The policy is in force on 4 October 2026, and its deductible is ₹2,000.
Q: Who holds policy DS-POL-99999?
   tool calls: [('get_policy', '{"policy_no":"DS-POL-99999"}')]
   answer: I couldn’t find a Deccan Shield policy with number DS-POL-99999.
```

Everything worked. (Your sentences may use other words.) The model asked for the right policy, read the dates and the
deductible correctly, and the unknown policy got an honest answer, because the tool returned a clear error.

Then Meera asks something simpler. She pastes the amounts of 14 claims: "What do these add up to?" The small program
`totals.py` asks your agent three times, and then lets Python add:

```bash run
cd /workspace/11-tools && python totals.py
```

```text
Q: What do these claims add up to? Rs 12,500; Rs 45,000; Rs 8,900; Rs 18,000; Rs 4,20,000; Rs 6,200; Rs 32,000; Rs 4,500; Rs 5,60,000; Rs 3,800; Rs 9,750; Rs 11,200; Rs 68,000; Rs 7,000.
   the model: The claims add up to **Rs 11,06,850**.
   the model: The claims add up to **Rs 11,06,850**.
   the model: The claims add up to **Rs 11,06,850**.
   Python:    1206850
```

The right sum is Rs 12,06,850. The model is Rs 1,00,000 short, and it says so in one confident sentence. We asked it 14 times
in all: eight times it said 11,06,850, six times 11,08,850, and never the right number.

Can it not calculate at all? Give it room. Now the same model may write down every step:

```bash run
cd /workspace/11-tools && python totals.py slowly
```

```text
Running totals:

1. Rs 12,500
2. Rs 57,500
...
13. Rs 11,99,850
14. Rs 12,06,850
tokens written: 137
   Python:    1206850
```

(Your lines may look different.) This time it is right, and it was right in all 12 of our runs. Asked for a short answer, and
`SYSTEM` wants at most three sentences, a model writes the number that **seems likely**. Step by step it gets there.

So is it safe to let it add, as long as it adds slowly? Put the two answers next to each other. The wrong one was exactly as sure of
itself as the right one, and **nothing marks it**. You only know which is which because Python did the sum as well.

This is the most important rule about tools: **let the model decide what to look up; let code decide anything exact.**
Adding amounts, comparing dates, checking limits: those are code's job. The same code gives the same answer every time, a test can
check it, and a sum costs nothing.

But the model was right about the dates. Why not trust it with those? Here is Sunil's question again, with the same code and
the same data, in November 2026, when `ai-chat` was gpt-4o-mini:

```text
   answer: Policy DS-POL-40185 is not in force on 4 October 2026, as it starts on 1 April 2026 and ends on 31 March 2027. The deductible for this policy is ₹2000.
```

4 October 2026 lies **between** those dates. That model had the right data in front of it and still drew the wrong
conclusion: a covered customer would have been told that they were not covered. Today's model gets it right. The next one may
not, and nobody will ask you before the name `ai-chat` changes again.

So in the next chapter "is it in force?" becomes a tool of its own that computes the answer, and the model only reports it.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does each tool message carry the `tool_call_id`?
:::
- [x] It links each result to the call that it answers
- [ ] It counts what each tool call costs
- [ ] It tells the model which tool to call next
:::explain
The model can ask for several tools in one turn. With two lookups, the ids keep the results from being mixed up.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The model is given a policy's start and end dates and asked whether a date falls between them. Who should decide?
:::
- [ ] The model, since it has both dates in front of it and reads them well
- [ ] The adjuster, every time, because a wrong date costs the customer money
- [x] Code compares the dates, and the model reports the result
:::explain
One model got exactly this wrong with the data in front of it, and the next one got it right. Code is right with either.
:::
:::

:::step{type=deep-dive title="Go deeper: tools in production"}
**Validate arguments.** OpenAI recommends `"strict": True` for every tool, next to its name (it also wants every parameter in
`required`, and `"additionalProperties": False`). The arguments then always have the shape of your schema. The shape, not the truth:
`"40185"` without `DS-POL-` is a string too. So check and normalise arguments in `run_tool`, and return a helpful error.

**Read and write tools.** Reading a policy changes nothing; paying a claim does. Write tools need human approval (chapter 19),
idempotency keys (so a retried call does not pay twice), and their own audit log. Reading needs a limit too, because whatever a tool
returns goes to the model. Our `get_policy` also sends the name of the holder, and no question in this chapter needs it. In a real
project, return only the fields that the questions need.

**Parallel calls.** Models can request several tools in one turn. Run independent ones together to save time.

**Frameworks.** LangChain, LangGraph, the OpenAI Agents SDK and others wrap this loop. Knowing the loop underneath, as you
now do, is what lets you debug them. They also bring what is missing here: a memory that outlives one question, several agents that
share the work, and long jobs that continue after a crash. The LabBox course "LangGraph" builds all three.
:::

:::step{type=recap}
You can now:

- describe a tool with a name, a precise description and a narrow schema;
- run tool calls safely: known names only, clear errors instead of null;
- write the agent loop with tool messages linked by id, and stop it after a limit;
- explain why exact decisions (dates, amounts, limits) belong in code, from two real mistakes.

Next, chapter 12: Deccan Shield's own AI assistant wants Claimdesk's tools too. Offer them once, through a standard
protocol, with "in force" computed in code.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-11-notes.webp" alt="Handwritten notes about tools and the agent loop: A tool is a function the model may ask for. Your code runs it, never the model. Send a clear error, never null. Link each result to its call by id. Stop the loop after a few turns. Let code decide exact things like dates." ai="true"}
One page of notes for this chapter.
:::
:::
