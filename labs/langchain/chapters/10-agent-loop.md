:::step{type=story title="A model that can ask for help"}
Chapter 9 made Navin honest by pasting facts into the prompt. But some answers are not facts to paste. "What does it cost
to store 60 crates for 10 days?" needs **arithmetic**, and a model predicts likely digits instead of calculating (chapter
4). In chapter 8 it worked out one storage bill ten times without thinking first, and got ten wrong amounts. For sums the
co-op charges money for, the answer must come from code. And "What is the onion rate?" needs today's **live** number from
the co-op's system, which changes every morning.

The fix is to let the model **ask your code**. You describe a few Python functions to the model. Described this way they
are called **tools**. When it needs one, it does not answer. It replies "please call `storage_cost` with crates=60 and
days=10". Your code runs the function and sends back the result, and the model then writes the answer. A model plus that
loop is an **agent**.

In this chapter you build the loop by hand, with no agent library, so that nothing about agents is magic afterwards.

Engineers did not multiply long numbers in their heads. For centuries they reached for a tool, such as this slide rule.
Tools give Navin the same habit: exact numbers from code, not likely-looking digits.

:::photo{src="/lesson-images/langchain/slide-rule.webp" alt="An old wooden slide rule with printed scales, lying on a flat surface" credit="Encik Tekateki" license="CC0" source="https://commons.wikimedia.org/wiki/File%3ASlide_Rule_Found_in_Perak%2C_Malaysia.jpg"}
A slide rule found in Perak, Malaysia.
:::
:::mission
Run one tool call and wrap its result for the model, then write the agent loop: call, run tools, send results, repeat
until the model answers.
:::
:::

:::step{type=concept title="Tools are descriptions the model can ask for" file="10-agent-loop/coop_tools.py" line="1-19"}
`coop_tools.py` has the co-op's two tools, plain Python functions with `@tool` above them:

```python
@tool
def storage_cost(crates: int, days: int) -> int:
    """The cold storage charge in rupees for some crates kept some days (Rs 2 per crate per day)."""
    return crates * days * 2
```

(`@tool` is a **decorator**: a line above a function that wraps it in something more. Here it turns the function into a
tool object with a name, a description and an `invoke` method.)

The model never sees the code. It sees a **description**, built from the function's name, its **docstring** (the text
in triple quotes under the `def`) and its **type hints** (`int`, `str`), written as a **JSON schema** (a standard
way to describe what shape some JSON must have). This is the real description of `storage_cost`:

```json
{"name": "storage_cost",
 "description": "The cold storage charge in rupees for some crates kept some days (Rs 2 per crate per day).",
 "parameters": {"properties": {"crates": {"type": "integer"}, "days": {"type": "integer"}},
                "required": ["crates", "days"], "type": "object"}}
```

`model.bind_tools(tools)` returns a model that sends those descriptions with every request. If the model decides it needs
a tool, its reply has a list of **tool calls**, and mostly an empty text. Asked "What do 60 crates cost for 10 days?", it
replied:

```text
[{'name': 'storage_cost', 'args': {'crates': 60, 'days': 10}, 'id': 'call_ZuI5iUGKlGv9kAjbYupDRg9R', 'type': 'tool_call'}]
```

A call is a dictionary: the tool's name, the arguments (`args`) that the model took from the question, an id of its own,
and a `type` that is the same in every call. Nothing has been calculated yet. The model has only asked.
:::

:::step{type=history title="From Toolformer to function calling"}
:::before{title="Models that could only talk"}
Until 2023 a model could only produce text. To make it "use a calculator", applications asked it to write a special
phrase and searched the answer for it, which broke whenever the model phrased it differently.
:::

In **October 2022** the **ReAct** paper (Shunyu Yao and colleagues) showed models alternating reasoning and actions, and in
**February 2023** Meta's **Toolformer** taught a model to insert calls to calculators and search engines into its own
text. In **June 2023** OpenAI added **function calling** to its API: tools described as JSON schemas, and replies that
are structured tool calls instead of text to parse. The other major providers added the same idea, and LangChain's
`bind_tools` and `tool_calls` hide the small differences between them.

:::solved
**Facts and arithmetic in code, language in the model.** The model decides what it needs; Python computes it exactly.
:::

:::timeline
- **2022** ReAct: reason, act, observe.
- **2023** Toolformer (February), function calling in the OpenAI API (June).
- **2024** Tool calling in every major model API.
:::
:::

:::step{type=example title="Worked example: running a tool by hand" file="10-agent-loop/loop.py" line="5-8"}
The mandi counts in quintals, but farmers count in kilos. Here is a tool for that, and a call as the model would send it
(only to read; your task does the same for any tool):

```python
@tool
def quintals(kilos: int) -> float:
    """Turns kilos into quintals, the unit of the mandi (100 kg)."""
    return kilos / 100

tools_by_name = {"quintals": quintals}                                 # a name leads to its tool
call = {"name": "quintals", "args": {"kilos": 250}, "id": "call_7Rb2", "type": "tool_call"}

found = tools_by_name["quintals"]                                      # the tool object
answer = found.invoke({"kilos": 250})                                  # 2.5
ToolMessage(content="2.5", tool_call_id="call_7Rb2")                   # what goes back to the model
```

- **The dictionary.** The model sends a name, which is only text. `tools_by_name` turns the text into the tool.
- **`invoke`** takes the arguments as one dictionary, just as they stand in the call.
- **`ToolMessage`** is the message for a tool's result. Its content is text, because the model reads text.
- **`tool_call_id`** matters. The model may ask for several tools at once, and the id says which request each result
  answers. Without it, `ToolMessage` stops with `KeyError: 'tool_call_id'`.

**When a tool fails.** Asked for garlic, `mandi_price` raises a `ValueError`, because the co-op has no such rate. Left
alone, that stops the whole program. Python's `try` and `except` catch it:

```python
try:
    kilos = int("many")
except Exception as e:
    print(f"Could not read that: {e}")
# Could not read that: invalid literal for int() with base 10: 'many'
```

When a line inside `try` fails, Python jumps to `except`. There `e` is the error, and `{e}` prints its text. `except
Exception` catches every ordinary error; `except ValueError` would catch only that one kind, and a tool can fail in many
ways.
:::

:::step{type=task task=run_tool_call title="Your turn: run one tool call" file="10-agent-loop/loop.py" line="5-8"}
`run_tool_call(call, tools_by_name)` answers every call with an empty `ToolMessage`. Make it do the work for whichever tool
the call names:

| The call | Must give |
|---|---|
| `storage_cost`, crates 60, days 10 | a `ToolMessage` with `1200` |
| `mandi_price`, crop tomato | a `ToolMessage` with `1200` too: the tomato rate |
| `mandi_price`, crop garlic | `Error: The co-op has no rate for garlic: it trades onion, tomato and grapes.` |

- When the tool works, the content is its result as text (`str(...)` turns a number into text).
- When the tool fails, whatever the error, the content is `Error: ` and then the error's own text. The model can read that
  and tell the member.
- Every `ToolMessage` carries the id of the call it answers, the error too.

The usual slips:

- Writing a tool's name into the function. The call says which tool it wants.
- Catching the error but not passing on its text. Then the model only knows that something went wrong.

See it work before you press Check. The first call goes well, the second one fails inside the tool:

```bash run
cd /workspace/10-agent-loop && python -c 'from coop_tools import mandi_price; from loop import run_tool_call; [print(run_tool_call({"name": "mandi_price", "args": {"crop": crop}, "id": "call_1", "type": "tool_call"}, {"mandi_price": mandi_price}).content) for crop in ("onion", "garlic")]'
```

```text
1850
Error: The co-op has no rate for garlic: it trades onion, tomato and grapes.
```

Press **Check**.
:::

:::step{type=concept title="The loop" file="10-agent-loop/loop.py" line="11-16"}
An agent run is a loop over one growing list of messages:

:::trace{title="What is the onion rate, and what does storing 60 crates for 10 days cost?"}
| Step | Who | Message added |
|---|---|---|
| 1 | you | SystemMessage, HumanMessage (the question) |
| 2 | model | AIMessage with two tool calls: mandi_price(onion), storage_cost(60, 10) |
| 3 | your code | ToolMessage "1850", ToolMessage "1200" |
| 4 | model | AIMessage with text and no tool calls: the answer. Stop. |
:::

:::diagram{name="lc-agent-loop"}
This chapter's run as the growing list of messages: two model calls, and your code in between. (The words of the last
message differ from run to run.)
:::

Four rules keep the loop right:

- **The tool calls decide, not the text.** A reply can hold both. We gave our model one more instruction, "Before you use a tool,
  tell the member in one short sentence what you will look up", and asked for the onion rate six times. All six replies had words
  ("I’ll look up today’s onion rate at the mandi.") **and** a tool call. A loop that stops at the first text would give the member
  that sentence, and never the rate.
- **The model's request goes into the list first**, then the results. OpenAI refuses a result whose request is missing.
- **The model may ask for several tools in one reply.** Run them all. OpenAI also refuses a request that has no result.
- **A model can keep asking for ever**: a confused model, or a tool that keeps failing. Every turn is a paid model call, so
  the loop has a limit, `max_steps`.

**Trying a few times, then giving up** is a pattern you will need often. Here somebody calls a busy office, three times
at most:

```python
def reach_office(max_tries=3):
    for _ in range(max_tries):          # the _ says: we do not need the number
        voice = dial()
        if voice != "busy":
            return voice                # leaves the loop and the function at once
    raise RuntimeError("the office stayed busy")   # reached only when every try was used up
```

`raise` stops the function with an error of your own. The line stands **behind** the loop, not inside it. Inside, it would
give up after the first try.
:::

:::step{type=task task=agent_loop title="Your turn: the agent loop" file="10-agent-loop/loop.py" line="11-16"}
`agent_loop(model, messages, tools, max_steps)` calls the model once and returns what it says, even when that is a request
for tools. Turn it into the loop of the table above. `model_with_tools`, already made for you, is the model with the tool
descriptions bound to it.

- Every reply of the model joins `messages`, and so does the result of every tool call in it. Your `run_tool_call` makes
  those results.
- A reply without tool calls is the answer: return that reply.
- After `max_steps` model calls without an answer, stop with
  `RuntimeError("the agent did not finish in max_steps")`.

The usual slips:

- Looking at the reply's text instead of its tool calls. A reply can hold both.
- Adding the tool results but not the model's reply before them. The next call then stops with a 400 error.
- Running only the first tool call when the model asked for two. That stops with a 400 error as well.
- Building a new list instead of growing `messages`. `main.py` prints that list, to show you the whole run.

```bash run
cd /workspace/10-agent-loop && python main.py
```

Press **Check**.
:::

:::step{type=try title="Two tools in one turn"}
A real run (the call ids change every time):

```text
$ python main.py
SystemMessage  "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onion
HumanMessage   "What is today's onion rate, and what does it cost to store 60 crates for 10 days?"
AIMessage      [{'name': 'mandi_price', 'args': {'crop': 'onion'}, 'id': 'call_ZcCKuv0GQbsVJO8HNPdFcRNt', 'type': 'tool_call'}, {'name': 'storage_cost', 'args': {'crates': 60, 'days': 10}, 'id': 'call_OWH23FqtmatNt1TQt5zVFKms', 'type': 'tool_call'}]
ToolMessage    '1850'
ToolMessage    '1200'
AIMessage      'Today’s onion rate is ₹1,850 per quintal. Storing 60 crates for 10 days costs ₹1,200.'
```

The whole run, message by message. The model read the question, saw that it needed two numbers it must not guess, and
asked for **both tools at once**, with the right arguments pulled out of the English. Your code ran them: 1850 from the
co-op's rate table, 1200 from Python's arithmetic (60 × 10 × 2). One more model call turned two numbers into a sentence.

We ran it ten times. Nine times the model asked for both tools together. Once it asked for the rate, waited for the
result, and only then asked for the storage charge. Your loop does not care: it goes on until a reply has no tool calls.

Two model calls for one answer, sometimes three. That is the price of an agent: more calls, but numbers that are right.
:::

:::step{type=predict title="Guess first"}
:::question
A member asks "What is today's garlic rate?" The model calls `mandi_price("garlic")`, and the tool raises an error. With
your `run_tool_call`, what happens next?
:::
- [x] The model reads the error as the tool's result, and can tell the member
- [ ] The program stops with a ValueError, as Python programs do
- [ ] The model gets 0 as the rate and answers with that
:::explain
To the model, an error message is just another tool result. It reads the text and explains it to the member. The next step
shows it.
:::
:::

:::step{type=try title="A tool that fails" file="10-agent-loop/garlic.py" line="10-15"}
`garlic.py` asks that question with your loop:

```bash run
cd /workspace/10-agent-loop && python garlic.py
```

```text
HumanMessage   "What is today's garlic rate?"
AIMessage      [{'name': 'mandi_price', 'args': {'crop': 'garlic'}, 'id': 'call_N7X68pzqkWIXKpt5kcK6O66u', 'type': 'tool_call'}]
ToolMessage    'Error: The co-op has no rate for garlic: it trades onion, tomato and grapes.'
AIMessage      'Sorry, we don’t have a garlic rate. We trade onions, tomatoes, and grapes.'
```

Read the third line. The tool failed, your `except` turned the failure into a message, and the model built its answer from
that message: the three crops of the co-op are in both. That is why the error's text matters, and why it is worth writing
error messages that a member could understand.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does the model see of `storage_cost`?
:::
- [ ] Its Python code, so that it can work out the charge
- [x] Its name, its docstring and its parameters
- [ ] Nothing, until it has called the tool once
:::explain
The parameters come with their types, as a JSON schema. That description is all the model has to decide when to call a
tool. Chapter 12 is about writing good ones.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why cap the loop with `max_steps`?
:::
- [ ] The API refuses a conversation with more than five tool calls in it
- [ ] A tool can only run a limited number of times in one program
- [x] A model that keeps asking would run on, and every turn costs money
:::explain
A ceiling on steps is a ceiling on cost and time.
:::
:::

:::step{type=deep-dive title="Go deeper: tools in practice"}
**Parallel calls.** Asking for two tools in one reply saves a round trip. Your loop runs them one after the other;
agents in production can run them at the same time.

**The short way.** A LangChain tool also takes the whole call, not only its `args`: `storage_cost.invoke(call)` gives back the
finished `ToolMessage`, with the id in it. (The tool knows a call by its `type`.) It does not catch errors, so the `try`
stays your job.

**Errors as messages.** Turning exceptions into tool results is a deliberate choice: the model can retry with better
arguments, or explain. LangChain's `create_agent` does not do this by default (chapter 11 shows what happens instead);
middleware in chapter 22 adds it.

**Never trust arguments.** The model chooses the arguments. A tool that changes data (a booking, a payment) must
check them like any user input.
:::

:::step{type=recap}
You can now:

- describe a tool as the model sees it: name, description, parameter schema;
- run a tool call and answer it with a `ToolMessage` and the call's id;
- write the agent loop, with a step limit;
- read a run as a list of messages.

Next, chapter 11: `create_agent`, the same loop built by LangChain.

:::photo{src="/lesson-images/langchain/lc-10-notes.webp" alt="Handwritten notes about the agent loop: A tool is a Python function the model can ask you to run. The model sees only its name, docstring and parameter types. A reply with tool calls has no answer yet: run the tools. Each ToolMessage carries the id of the call it answers. Repeat until a reply has no tool calls, at most max_steps times. Our question needed two model calls and two tools." ai="true"}
One page of notes for this chapter.
:::
:::
