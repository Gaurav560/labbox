:::step{type=story title="Every tool written twice"}
Gearlog needs more tools: reserve gear, and soon log a callout. In chapters 2 and 3 each tool is written twice: once as a
Python function and once as a JSON schema by hand. Change one and forget the other, and the model calls a function with
arguments it no longer takes.

And tools fail. Someone asks for five stretchers when two are free; the model passes `"kayak"` as a kind; the arguments
are not valid JSON. Today any of these crashes the whole program, mid-conversation.

:::photo{src="/lesson-images/agent-from-scratch/mountain-rescue-team.webp" alt="A mountain rescue team's white Land Rover ambulance with orange and blue markings, parked beside a gazebo where team members lay out red kit bags" credit="Steve Houldsworth" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Mountain_Rescue_Team_-_geograph.org.uk_-_6198377.jpg"}
A mountain rescue team in England with its vehicle and kit bags. Every team runs on knowing exactly what gear it has.
:::

:::mission
Build each tool's schema from the Python function itself with a `@tool` decorator, and make `run_tool` turn every failure
into a result the model can read and fix.
:::
:::

:::step{type=history title="Models that learned to use tools"}
In February 2023 a team at Meta AI published **Toolformer**: a model that taught itself when to call a calculator, a
search engine or a calendar, by trying calls on its own training text and keeping the ones that helped it predict the
next words. It showed that a model can learn *when* a tool is worth calling. Today's models are trained for tool use
directly, and agent frameworks (LangChain, the OpenAI Agents SDK, Spring AI) all generate schemas from code the way you
are about to.
:::

:::step{type=concept title="A schema from a function" file="04-many-tools/tools.py" line="1-30"}
A Python function already holds everything a schema needs:

| Schema field | From the function |
|---|---|
| name | `fn.__name__` |
| description | its docstring, `inspect.getdoc(fn)`, on one line |
| properties | its parameters, `inspect.signature(fn).parameters`, typed by `typing.get_type_hints(fn)` |
| required | the parameters without a default |

`JSON_TYPES` maps Python types to JSON schema types: `str` to `"string"`, `int` to `"integer"` and so on. A decorator,
`@tool`, does it once when the module loads and keeps `(function, schema)` in `TOOLS`. Then adding a tool is writing one
function.

The functions here are `check_stock`, `weather` and a new one, `reserve_gear(kind, count, date, mission)`, which writes to
`state/reservations.json` (delete the `state` folder to start again).
:::

:::step{type=task task=registry title="Your turn: schemas from functions" file="04-many-tools/tools.py" line="17-24"}
In `tools.py`, write `tool(fn)` as in the table, with `"additionalProperties": False`, store `(fn, schema)` in
`TOOLS[fn.__name__]`, and return `fn`.

```bash run
cd /workspace/04-many-tools && python tools.py
```

You should see three schemas; `reserve_gear` has `count` as an `"integer"` and all four parameters required. Press
**Check**.
:::

:::step{type=concept title="Errors are results" file="04-many-tools/tools.py" line="52-58"}
When a tool fails, the agent should not crash. It should tell the model what went wrong, in words, as the tool's result,
and let the model decide what to do: try again with other arguments, look something up, or tell the person.

`run_tool(name, arguments)` therefore never raises. It returns JSON text, either the result or `{"error": "..."}`:

| Problem | Error result |
|---|---|
| unknown tool | "there is no tool called fly; the tools are check_stock, weather, reserve_gear" |
| arguments not valid JSON | "the arguments are not valid JSON: ..." |
| missing or unknown arguments | "missing arguments: ['date']; unknown arguments: ['colour']" |
| the function raises ValueError or TypeError | its own message, such as "only 2 stretcher free on 2026-12-05, not 5" |

A good error message says what to do next. "only 2 stretcher free" lets the model offer two; "error 17" would not.

Check yourself: why catch only ValueError and TypeError, not every exception? (Those are the caller's mistakes, which the
model can fix. A bug in your own code, such as a KeyError, should stop the program where you will see it.)
:::

:::step{type=task task=error_results title="Your turn: errors the model can read" file="04-many-tools/tools.py" line="52-58"}
In `tools.py`, write `run_tool(name, arguments)` with the four checks above.

```bash run
cd /workspace/04-many-tools && rm -rf state && python agent.py "Reserve 5 stretchers for tomorrow's Hampta Pass sweep."
```

Captured in this lab with the finished code:

```text
  step 1: reserve_gear {"kind":"stretcher","count":5,"date":"2026-12-05","mission":"Hampta Pass sweep"}
  step 2: check_stock {"kind":"stretcher","date":"2026-12-05"}
  step 3: answers
Only 2 stretchers are available for tomorrow's Hampta Pass sweep. Their IDs are STR-02 and STR-03. Would you like to
reserve those?
```

The first reservation failed with "only 2 stretcher free", the model checked the stock, and it asked before reserving
fewer than it was told to: sensible. Nothing was written. Asked to "Reserve 2 ice axes", it answered straight away that
ice axes are not in the inventory: it read the kinds in `reserve_gear`'s description. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You rename a parameter of `reserve_gear` from `mission` to `purpose`. What else must change?
:::
- [ ] The schema, by hand
- [x] Nothing: @tool builds the schema from the function, so the model sees `purpose` next time
- [ ] The system prompt
:::explain
One source of truth. That is the whole point of generating schemas from code.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A tool raises an exception that run_tool turns into {"error": ...}. What does the model see?
:::
- [ ] Nothing: the call is skipped
- [x] A tool message whose content is the error, like any other result
- [ ] A crash
:::explain
Errors travel the same path as results. The model reads them and adapts, which is how agents recover.
:::
:::

:::step{type=deep-dive title="Go deeper: tools in practice"}
- **Richer schemas.** Frameworks read per-parameter descriptions from docstrings or annotations, and turn `Literal[...]`
  types into enums. Add them when a model keeps passing wrong values.
- **Validation libraries.** Pydantic models give full JSON schemas and validation in one place; many frameworks use them.
- **How many tools?** Models choose worse among dozens of similar tools. Keep tools few, distinct and well described.
- **Sources:** Schick et al., "Toolformer: Language Models Can Teach Themselves to Use Tools" (2023); Python documentation,
  inspect and typing.
:::

:::step{type=recap}
You can now:

- generate tool schemas from Python functions with a decorator;
- keep one source of truth for each tool;
- turn every tool failure into an error result the model can act on.

Next, chapter 5: long conversations, and memory that outlives the program.
:::
