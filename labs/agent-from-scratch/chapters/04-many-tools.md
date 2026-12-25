:::step{type=story title="Every tool written twice"}
Gearlog needs more tools: reserve gear, and soon log a callout. In chapters 2 and 3 each tool is written twice: once as
a Python function and once as a JSON schema by hand. Change one and forget the other, and the model calls a function
with arguments it no longer takes.

And tools fail. Someone asks for five stretchers when two are free. The model asks for a kind of gear that does not
exist. The arguments are not valid JSON. Today any of these stops the whole program, in the middle of a conversation.

:::photo{src="/lesson-images/agent-from-scratch/mountain-rescue-team.webp" alt="A mountain rescue team's white Land Rover ambulance with orange and blue markings, parked beside a gazebo where team members lay out red kit bags" credit="Steve Houldsworth" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Mountain_Rescue_Team_-_geograph.org.uk_-_6198377.jpg"}
A mountain rescue team in England with its vehicle and kit bags. Every team runs on knowing exactly what gear it has.
:::

:::mission
Build each tool's schema from the Python function itself with a `@tool` decorator, and make `run_tool` turn every
mistake of the model into a result that it can read and fix.
:::
:::

:::step{type=try title="One mistake, and the program stops" file="04-many-tools/tools.py" line="51-56"}
Here is such a mistake, without any model: a call for kayaks, which the store does not have.

```bash run
cd /workspace/04-many-tools && python -c "import json, tools; print(tools.run_tool('check_stock', json.dumps({'kind': 'kayak', 'date': '2026-12-05'})))"
```

Captured in this lab, with the code as it is now:

```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/workspace/04-many-tools/tools.py", line 56, in run_tool
    return json.dumps(fn(**json.loads(arguments)))
                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/workspace/04-many-tools/tools.py", line 34, in check_stock
    return store.check_stock(kind, date)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/workspace/04-many-tools/store.py", line 33, in check_stock
    raise ValueError(f"unknown kind {kind!r}: the kinds are {', '.join(KINDS)}")
ValueError: unknown kind 'kayak': the kinds are stretcher, rope, transceiver, oxygen, satphone
```

Read the last line again. It is a very good message: it says what is wrong and what would be right. The model could use
it. But the model never sees it, because the program is gone.

Does a model really ask for kayaks, when the schema lists the kinds? Yes. In 20 runs of chapter 3's agent with the
question "How many kayaks are free tomorrow?", 8 ended with exactly this error. By the end of this chapter the same
command will give an answer instead of a crash.
:::

:::step{type=history title="Models that learned to use tools"}
In February 2023 a team at Meta AI published **Toolformer**: a model that taught itself when to call a calculator, a
search engine or a calendar, by trying calls on its own training text and keeping the ones that helped it predict the
next words. It showed that a model can learn *when* a tool is worth calling. Today's models are trained for tool use
directly, and agent frameworks (LangChain, the OpenAI Agents SDK, Spring AI) all generate schemas from code the way you
are about to.
:::

:::step{type=example title="Worked example: a decorator, and a look inside a function" file="04-many-tools/peek.py" line="9-26"}
You need two things that may be new to you: decorators, and asking Python about a function. `peek.py` shows both with a
function that has nothing to do with Gearlog:

```bash run
cd /workspace/04-many-tools && python peek.py
```

```text
announce got the function road_status
a normal call: The Solang road is open
docstring: 'Is a mountain road\nopen today?'
type hints: {'road': <class 'str'>, 'truck': <class 'bool'>, 'return': <class 'str'>}
parameter road | no default: True
parameter truck | no default: False
```

**A decorator** is a function that is handed another function. The line `@announce` above `def road_status` means the
same as writing this after the function:

```python
road_status = announce(road_status)
```

Python does that once, when the file is loaded. That is why the first line of the output comes before any call. Whatever
the decorator returns takes the function's place, so a decorator that only looks at a function ends with `return fn`.
Without that line, `road_status` would now be `None`.

**Asking about a function.** Python remembers how each function was written:

| Code | What it gives |
|---|---|
| `fn.__name__` | the function's name, as text |
| `inspect.getdoc(fn)` | its docstring, without the indentation; `\n` marks a line break |
| `typing.get_type_hints(fn)` | a dictionary with the type of each parameter, and of the result under the name `return` |
| `inspect.signature(fn).parameters` | the parameters in order, as a dictionary: the name, and an object that describes it |
| `parameter.default` | the default value, or the marker `inspect.Parameter.empty` when there is none |

Why a special marker, and not just `None`? Because `None` can be a real default. In the output, `truck` has a default
(`False`), and `road` has none. So a call must give `road`, and may leave `truck` out.
:::

:::step{type=concept title="A schema from a function" file="04-many-tools/tools.py" line="13-34"}
So a Python function already holds everything a schema needs:

| Schema field | From the function |
|---|---|
| name | its name |
| description | its docstring, on one line |
| properties | its parameters, each with the JSON name of its type |
| required | the parameters without a default |

`JSON_TYPES` holds the names: Python's `str` is `"string"` in a JSON schema, `int` is `"integer"`, and so on. The
decorator `@tool` builds the schema once, when the file is loaded, and keeps the pair `(function, schema)` in the
dictionary `TOOLS`. From then on, adding a tool is writing one function.

The tools here are `check_stock`, `weather` and a new one, `reserve_gear(kind, count, date, mission)`. It writes to
`state/reservations.json`. Delete the `state` folder to start again from the original bookings.

One thing gets lost compared with the schema you wrote by hand. `kind: str` does not say which kinds exist, so there is
no `enum`. That is why the docstrings of `check_stock` and `reserve_gear` list the kinds.
:::

:::step{type=task task=registry title="Your turn: schemas from functions" file="04-many-tools/tools.py" line="17-23"}
In `tools.py`, write the decorator `tool(fn)`. It builds the schema of any function it is handed, stores the pair
`(fn, schema)` in `TOOLS` under the function's name, and gives the function back.

- The schema has the same shape as the one you wrote in chapter 2, `"additionalProperties": False` included.
- The description is one line, with one space between two words, even when the docstring runs over two lines. (`split()`
  without an argument cuts a text at every space and line break.)
- The properties are the parameters and nothing else. What the function returns is not a parameter.

It has to work for every function, also for one with a `float`, a `bool` or a default value: the check hands it a
function of its own.

```bash run
cd /workspace/04-many-tools && python tools.py
```

You should see three schemas. This is the end of the output, captured with the finished code: the third one, for
`reserve_gear`, with `count` as an integer and all four parameters required.

```text
 {
  "type": "function",
  "function": {
   "name": "reserve_gear",
   "description": "Reserve count pieces of one kind of rescue gear for a date (YYYY-MM-DD) and a mission. Kinds: stretcher, rope, transceiver, oxygen, satphone.",
   "parameters": {
    "type": "object",
    "properties": {
     "kind": {
      "type": "string"
     },
     "count": {
      "type": "integer"
     },
     "date": {
      "type": "string"
     },
     "mission": {
      "type": "string"
     }
    },
    "required": [
     "kind",
     "count",
     "date",
     "mission"
    ],
    "additionalProperties": false
   }
  }
 }
]
```

None of the three has a parameter that may be left out. `road_status` from the worked example has one, and its docstring
runs over two lines. This command gives it to your decorator:

```bash run
cd /workspace/04-many-tools && python -c "import json, peek, tools; tools.tool(peek.road_status); print(json.dumps(tools.TOOLS['road_status'][1]))" | tail -n 1
```

Captured in this lab. (It is one long line; here it is broken to fit.)

```text
{"type": "function", "function": {"name": "road_status", "description": "Is a mountain road open today?",
"parameters": {"type": "object", "properties": {"road": {"type": "string"}, "truck": {"type": "boolean"}},
"required": ["road"], "additionalProperties": false}}}
```

The description is one line, `truck` is a boolean, and only `road` is required. Press **Check**.
:::

:::step{type=concept title="Errors are results" file="04-many-tools/tools.py" line="51-56"}
When the model makes a mistake, the agent should not crash. It should tell the model what went wrong, in words, as the
tool's result. Then the model can decide what to do: try again with other arguments, look something up, or tell the
person.

So `run_tool(name, arguments)` always gives back JSON text: either the tool's result, or `{"error": "..."}`.

| The model's mistake | An error result that helps |
|---|---|
| a tool that does not exist | "there is no tool called fly; the tools are check_stock, weather, reserve_gear" |
| arguments that are not valid JSON | "the arguments are not valid JSON: ..." |
| missing or unknown arguments | "missing arguments: ['date']; unknown arguments: ['colour']" |
| arguments the function cannot accept: it raises ValueError or TypeError | the function's own message, such as "only 2 stretcher free on 2026-12-05, not 5" |

A good error message says what to do next. "only 2 stretcher free" lets the model talk about two. "error 17" would not.

Not every failure is the model's mistake. If your own code has a bug, such as a KeyError, the model cannot repair it,
and hiding it in a result would only hide it from you. So catch ValueError and TypeError around the tool, and let
everything else stop the program, where you will see it.
:::

:::step{type=task task=error_results title="Your turn: errors the model can read" file="04-many-tools/tools.py" line="51-56"}
In `tools.py`, write `run_tool(name, arguments)`, so that all four mistakes in the table come back as a result.

- It returns JSON **text** in every case, for a good result as well as for an error.
- The words are yours, but an error has to name the argument that is missing or unknown, and it has to pass on what the
  function itself complained about.
- Which arguments must be there, and which may be there? The tool's schema says it, under `parameters`. You built it:
  use it.

Start with the command from the beginning of this chapter:

```bash run
cd /workspace/04-many-tools && python -c "import json, tools; print(tools.run_tool('check_stock', json.dumps({'kind': 'kayak', 'date': '2026-12-05'})))"
```

```text
{"error": "unknown kind 'kayak': the kinds are stretcher, rope, transceiver, oxygen, satphone"}
```

The same good message, and this time the model gets to read it. Here are the other three rows of the table: a tool that
does not exist, arguments that are not JSON, and then one argument too few and one too many:

```bash run
cd /workspace/04-many-tools && python -c "import tools; print(tools.run_tool('fly', '{}')); print(tools.run_tool('weather', '{oops')); print(tools.run_tool('weather', '{\"area\": \"Solang\"}')); print(tools.run_tool('check_stock', '{\"kind\": \"rope\", \"date\": \"2026-12-05\", \"colour\": \"red\"}'))"
```

Captured in this lab with the finished code (your words may be different):

```text
{"error": "there is no tool called fly; the tools are check_stock, weather, reserve_gear"}
{"error": "the arguments are not valid JSON: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)"}
{"error": "missing arguments: ['date']; unknown arguments: []"}
{"error": "missing arguments: []; unknown arguments: ['colour']"}
```

Now ask the agent for more than there is. (`rm -rf state` deletes the bookings of earlier runs, so you begin with the
original ones.)

```bash run
cd /workspace/04-many-tools && rm -rf state && python agent.py "Reserve 5 stretchers for the Hampta Pass sweep on 2026-12-05."
```

Captured in this lab with the finished code:

```text
  step 1: reserve_gear {"kind":"stretcher","count":5,"date":"2026-12-05","mission":"Hampta Pass sweep"}
  step 2: answers
I couldn’t reserve 5 stretchers for the Hampta Pass sweep on 2026-12-05; only 2 are free.
```

The reservation failed, the model read "only 2 stretcher free", and it told the person. In 10 runs it never booked the
two that are free on its own. That is sensible: nobody said that two are enough. And the question that used to crash
chapter 3's agent:

```bash run
cd /workspace/04-many-tools && python agent.py "How many kayaks are free tomorrow?"
```

```text
  step 1: check_stock {"kind":"kayak","date":"2026-12-05"}
  step 2: answers
Kayaks aren’t tracked by our stock system. It only lists stretchers, ropes, transceivers, oxygen, and satphones.
```

The model made the same mistake as before, read the error, and answered from it. Press **Check**.
:::

:::step{type=try title="Tools for files, inside one folder" file="04-many-tools/files.py" line="16-21"}
An assistant that writes programs for people works mostly with tools for files: list them, read one, write one. With your
`@tool` and your `run_tool`, each of them is one function. `files.py` gives three to Gearlog, for one folder: `handbook`, where
the team keeps its rules for looking after gear.

```bash run
cd /workspace/04-many-tools && ls handbook && python files.py "What do we do with an oxygen cylinder that is one third full?"
```

Captured in this lab:

```text
oxygen.md  ropes.md  transceivers.md
  step 1: list_files {}
  step 2: read_file {"name":"oxygen.md"}
  step 3: answers
A cylinder one third full is below half, so send it to the hospital in Kullu for refilling. Don’t put it back on the rack.
```

No model can know this team's rule about Kullu. It listed the files, chose one by its name, and opened only that one. So a good
file name does the same work as a good description of a tool.

**The model chooses the file name, so your code has to check it.** The name can be anything, also `../store.py`, or a file that a
stranger's message asked for. `inside(name)` looks at the name before anything is opened:

```python
path = (FOLDER / name).resolve()  # works out every ".." and every link
if not path.is_relative_to(FOLDER):
    raise ValueError(f"{name} is outside the handbook; use a name from list_files")
```

`resolve()` has to come first: `handbook/../store.py` begins with the right folder, and still leads out of it. A name that begins
with `/` is worse, because Python then drops `FOLDER` completely. Try both:

```bash run
cd /workspace/04-many-tools && python -c "import files, tools; print(tools.run_tool('read_file', '{\"name\": \"../store.py\"}')); print(tools.run_tool('read_file', '{\"name\": \"/etc/passwd\"}'))"
```

```text
{"error": "../store.py is outside the handbook; use a name from list_files"}
{"error": "/etc/passwd is outside the handbook; use a name from list_files"}
```

Thanks to your `run_tool`, the model can read that too, and answer from it.

**Now a file that the model writes.** `write_file` only makes new files. One that is there already stays as it is.

```bash run
cd /workspace/04-many-tools && rm -f handbook/drying.md && python files.py "Write a short checklist for drying a wet rope into the handbook, as drying.md." && cat handbook/drying.md
```

Look at the steps. Did it open `ropes.md` before it wrote? In 10 runs it did so 3 times. In the other 7 it wrote what is said about
ropes in general: "clean, cool water", for example, while the team's own rule says lukewarm. Then we added one sentence to the
request: "It must agree with what the handbook already says." Now it read first in 10 of 10 runs. **A tool lets the model look.
Your instructions decide whether it does.**

Reading the handbook harms nobody. Writing can, and in chapter 6 a person is asked first.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In `reserve_gear` you rename the parameter `mission` to `purpose`, in its first line and in its body. What else must
change, so that the model can still use the tool?
:::
- [x] Nothing: `@tool` builds the schema from the function at every start
- [ ] The schema in `TOOLS`: it keeps the old name until you edit it
- [ ] The system message: it has to tell the model about the new name
:::explain
The schema is built from the function each time the program starts, so the two cannot drift apart. That is the whole
point of generating it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The store raises a ValueError, and `run_tool` turns it into `{"error": ...}`. What does the model see?
:::
- [ ] Nothing: a failed call is left out of the conversation
- [ ] A system message that tells it to repeat the call with other arguments
- [x] A tool message with the error in it, like any other result
:::explain
Errors travel the same way as results. The model reads the text and decides what to do next, which is how an agent
recovers from a mistake.
:::
:::

:::step{type=deep-dive title="Go deeper: tools in practice"}
- **Types are not checked yet.** A model could send `count` as the text `"2"`. Your `run_tool` then passes on what
  Python says: `'<' not supported between instances of 'str' and 'int'`. That is true, but it does not help a model
  much. A check of each type against the schema could say "count must be an integer". Try to add it.
- **Richer schemas.** Frameworks also read a description for each parameter, and turn the type hint
  `Literal["stretcher", "rope"]` (only these values are allowed) into an `enum`. Add such things when a model keeps
  sending wrong values.
- **Validation libraries.** Pydantic, a widely used Python library, gives you the JSON schema and the checking of values
  from one class. Many frameworks use it.
- **How many tools?** Models choose worse among many similar tools. OpenAI's guide suggests fewer than 20 at a time.
  Keep them few, distinct and well described.
- **Sources:** Schick et al., "Toolformer: Language Models Can Teach Themselves to Use Tools" (2023); Python
  documentation, `inspect`, `typing` and the glossary entry "decorator"; OpenAI's function calling guide, best
  practices.
:::

:::step{type=recap}
You can now:

- generate tool schemas from Python functions with a decorator;
- keep one source of truth for each tool;
- turn a model's mistakes into error results it can act on, and let your own bugs show;
- give an agent files to read and write, and keep it inside one folder.

Next, chapter 5: long conversations, and memory that outlives the program.
:::
