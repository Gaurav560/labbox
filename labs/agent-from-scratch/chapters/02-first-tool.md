:::step{type=story title="It cannot see the store room"}
A model knows a great deal about the world, and nothing about your data. Nobody ever showed it the Beas Valley Rescue
Team's records. Ask it how many stretchers are free tomorrow, and there are only two things it can do: say that it does
not know, or make a number up.

**Tools** fix that. You describe a function to the model. When it needs that function, it does not answer in words but
asks your code to call it, with arguments. Your code runs the function and sends the result back, and the model answers
from real numbers.

:::mission
Describe `check_stock` as a JSON schema, then do one round: the model asks for the tool, your code runs it, the model
answers from the result.
:::
:::

:::step{type=try title="Ask it without a tool" file="02-first-tool/once.py" line="8-20"}
See the problem first. `once.py` is not finished: it sends the question, but it does not tell the model about any tool.

```bash run
cd /workspace/02-first-tool && python once.py
```

Captured in this lab:

```text
I can’t check the equipment inventory without access to the gear lookup tool.
```

The words change from run to run, but in 13 runs gpt-6-luna never made a number up. That is what you want from a model.
It is no help to a rescuer who needs a stretcher, though. (In one of the runs it wrote "I’ll check the equipment log for
2026-12-05." and nothing happened. A model can promise to look something up. Only your code can do it.)
:::

:::step{type=history title="From prompts to function calls"}
Before mid-2023, programmers who wanted a model to use a tool wrote prompts like "if you need the weather, write
WEATHER(city) on a line of its own". Then they searched the reply for that pattern, and the program broke whenever the
model phrased it differently.

On 13 June 2023 OpenAI added **function calling** to its chat API. You pass descriptions of your functions as JSON
schemas, and the model, trained for it, returns a structured field instead of text. At first the field was called
`function_call` and held one call. Since 6 November 2023 it is `tool_calls`, a list, so that a model can ask for several
things at once. Other providers added the same idea, under the names "tools" or "tool use". It is the feature that made
agents practical.
:::

:::step{type=concept title="A tool, described" file="02-first-tool/tools.py" line="1-21"}
`store.py` (written, you do not change it) is the team's gear store. Its function `check_stock(kind, date)` looks into
the files in `data/`. Try it, without any model:

```bash run
cd /workspace/02-first-tool && python -c "import store; print(store.check_stock('stretcher', '2026-12-05'))"
```

```text
{'kind': 'stretcher', 'date': '2026-12-05', 'free': 2, 'ids': ['STR-02', 'STR-03']}
```

The model cannot see this function, and it can never run it. It only reads a description of it, called a **schema**: the
tool's name, a sentence that says what it is good for, and the arguments it takes. A **JSON schema** is a standard way
to describe what a piece of JSON must look like, written in JSON itself.

When the model wants the tool, it sends back the name and the arguments. The arguments arrive as JSON **text**, not as a
dictionary. `tools.run(name, arguments)` (written) does the rest:

| Code | What it does |
|---|---|
| `json.loads(arguments)` | turns the JSON text into a dictionary |
| `FUNCTIONS[name]` | finds the Python function with that name |
| `function(**dictionary)` | calls it, with each key of the dictionary as a named argument |
| `json.dumps(result)` | turns the result into JSON text, because messages carry text |

The two stars are worth a second look. `store.check_stock(**{"kind": "rope", "date": "2026-12-07"})` is the same call as
`store.check_stock(kind="rope", date="2026-12-07")`.
:::

:::step{type=example title="Worked example: the schema of another tool"}
Say the team also had a function `road_status(road, vehicle)`, which tells whether a mountain road is open today for a
car, a truck or an ambulance. This is its full schema, as Python code:

```python
ROAD_STATUS = {
    "type": "function",
    "function": {
        "name": "road_status",
        "description": "Whether a mountain road is open today for one kind of vehicle, and why not if it is closed.",
        "parameters": {
            "type": "object",
            "properties": {
                "road": {"type": "string", "description": "the name of the road, such as Rohtang"},
                "vehicle": {"type": "string", "enum": ["car", "truck", "ambulance"], "description": "the kind of vehicle"},
            },
            "required": ["road", "vehicle"],
            "additionalProperties": False,
        },
    },
}
```

| Field | What the model learns from it |
|---|---|
| `description` | **when** to use the tool, and what comes back. The model chooses by this sentence, so write it with care |
| `properties` | the arguments: one entry each, with its type and, if you like, a short explanation |
| `enum` | the only values that exist. Without it, a model may send "van" or "4x4" |
| `required` | the arguments that must always be given |
| `additionalProperties` | `False`: there are no other arguments |

Look at the place of each field. `required` and `additionalProperties` belong beside `properties`, not inside it.

One warning: a schema informs the model, it does not hold it back. Most calls follow it, but not all, and in chapter 4
you will meet a call that does not.
:::

:::step{type=task task=tool_schema title="Your turn: describe check_stock" file="02-first-tool/tools.py" line="8-13"}
In `tools.py`, `CHECK_STOCK` has a name and nothing else. Give it a full schema, so that a model that has never seen the
store knows when to use the tool and what to send:

- a description of what `check_stock` returns (you saw its result two steps ago);
- `kind`, a string that can only be one of the store's kinds. The list is already in the code, as `store.KINDS`, so use
  it rather than typing the five words again;
- `date`, a string. Say in its description which form the date has: YYYY-MM-DD;
- both must be given, and no other argument exists.

There is nothing to run yet: the next task uses it. Press **Check**.
:::

:::step{type=concept title="One round trip" file="02-first-tool/once.py" line="1-20"}
With tools in the request, the model's reply can be a **tool call** instead of an answer. This is a raw reply to "How
many stretchers are free tomorrow?", captured in this lab:

```text
{
 "role": "assistant",
 "content": null,
 "tool_calls": [
  {
   "id": "call_u2k7dima75bcplBb5sjXjXYX",
   "type": "function",
   "function": {
    "name": "check_stock",
    "arguments": "{\"kind\":\"stretcher\",\"date\":\"2026-12-05\"}"
   }
  }
 ],
 "refusal": null,
 "annotations": []
}
```

There is no text in it, only a request. (`content` is `null`, JSON's word for Python's `None`.) The model picked the
kind from your enum. It also worked out the date, because the system message in `SYSTEM` says which day it is. A model
has no clock of its own. This one gets the real date from its provider, and the bulletins and bookings in this course
are for December 2026. So the message says: "For you, today is always Friday 4 December 2026; tomorrow is 2026-12-05.
Ignore any other current date." In your own programs, put the real date there.

Now your code goes on:

1. Append the model's message to the conversation, with its `tool_calls`. You can append it just as it came.
2. Run each call, and append one message per call: `{"role": "tool", "tool_call_id": ..., "content": ...}`. The id is
   the call's own id, so the model knows which result answers which call. The content is the result, as text.
3. Call the model again, with the longer list and the same tools. Now it has the numbers.

With the road tool from the example, the list that goes out the second time would look like this:

```text
{"role": "system",    "content": "You are Gearlog, ..."}
{"role": "user",      "content": "Can the ambulance get to Rohtang?"}
{"role": "assistant", "content": null, "tool_calls": [{"id": "call_7", ... road_status ...}]}
{"role": "tool",      "tool_call_id": "call_7", "content": "{\"open\": false, \"why\": \"heavy snow\"}"}
```

Not every message needs a tool. When the model answers in words, the reply has no `tool_calls` field at all, and
`reply["tool_calls"]` would stop your program with a KeyError. `reply.get("tool_calls")` gives `None` instead.
:::

:::step{type=task task=one_round title="Your turn: run the tool, send the result back" file="02-first-tool/once.py" line="15-20"}
In `once.py`, write `answer_once(question)`: one round, as described in the step before. It returns the text of the
answer. The tools' descriptions are in `tools.SCHEMAS`, and `llm.chat` takes them as its second argument.

Three cases must work:

| The model's first reply | What your code does |
|---|---|
| asks for one tool | runs it, sends the result back, returns the second reply's text |
| asks for two or more tools at once | runs them all and sends one tool message for each, then asks the model once more |
| answers in words, for example to "Hello" | returns that text, without a second call |

```bash run
cd /workspace/02-first-tool && python once.py
```

Captured in this lab with the finished code:

```text
2 stretchers are free tomorrow (2026-12-05).
```

Correct: the team has three stretchers, and STR-01 is booked for a drill on 5 December. The model did not know that. It
read it from your tool's result.

Now the third case, a question that needs no tool:

```bash run
cd /workspace/02-first-tool && python -c "import once; print(once.answer_once('Hello'))"
```

```text
Hello! How can I help with the team’s gear or mountain weather?
```

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Who runs `check_stock`?
:::
- [ ] The model: it runs the function on its provider's servers
- [x] Your program: it reads the model's request and calls the function
- [ ] The gateway: it runs the tool and puts the result into the reply
:::explain
The model only writes the request: a name, and arguments as JSON text. Your code decides whether and how to run it,
which is why an agent can be made safe (chapter 6).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You send the tool's result, but you forgot to append the model's message with its `tool_calls` first. What happens?
:::
- [x] The API refuses the request: nothing in it asked for that result
- [ ] The model answers, but it takes the result for something the user said
- [ ] The model does not see the result and asks for the same tool once more
:::explain
The conversation must read in order: the assistant asked, with an id, and then the tool answered that id. Without the
first part the API replies with status 400, and `lab requests --last` shows its reason: "messages with role 'tool' must
be a response to a preceeding message with 'tool_calls'." (The spelling is the API's.)
:::
:::

:::step{type=deep-dive title="Go deeper: tool descriptions in practice"}
- **Descriptions are prompts.** Models choose tools by their descriptions. A vague one ("gets data") leads to wrong or
  missing calls. Say what the tool returns and when to use it.
- **They cost tokens.** The schemas travel with every call and count as input, so do not describe tools that a task
  cannot need.
- **Strict mode.** With `"strict": true` beside the name, OpenAI's API makes sure that the arguments follow the schema.
  Without it the model does its best, so you check the arguments yourself (chapter 4).
- **Who decides?** By default the model chooses whether to use a tool (`"tool_choice": "auto"`). You can also force one
  (`"required"`) or forbid them (`"none"`).
- **Reasoning.** gpt-6-luna can think before it answers, but in Chat Completions it takes tools only with
  `reasoning_effort` set to `none`. The lab's gateway sets that for you. Remember it when you call OpenAI yourself.
- **Sources:** OpenAI, "Function calling and other API updates" (13 June 2023), the API changelog (6 November 2023), the
  function calling guide and the gpt-6-luna model page; JSON Schema specification.
:::

:::step{type=recap}
You can now:

- describe a function to a model as a JSON schema, with an enum and required fields;
- read a tool call from a reply, run it, and send the result back with its id;
- explain why the model never runs anything itself.

Next, chapter 3: one round is not enough. The loop.
:::
