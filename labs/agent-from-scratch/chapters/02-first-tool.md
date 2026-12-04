:::step{type=story title="It cannot see the store room"}
Ask the model "Are two stretchers free tomorrow?" and it will answer something, confidently, from nothing: it has never
seen the Beas Valley Rescue Team's records. A model knows a great deal about the world and nothing about your data.

**Tools** fix that. You describe a function to the model; when it needs that function, it does not answer in words but
asks your code to call it, with arguments. Your code runs it and sends the result back, and the model answers from real
numbers.

:::mission
Describe `check_stock` as a JSON schema, then do one round: the model asks for the tool, your code runs it, the model
answers from the result.
:::
:::

:::step{type=history title="From prompts to function calls"}
Before mid-2023, programmers who wanted a model to use a tool wrote prompts like "if you need the weather, write
WEATHER(city) on a line of its own", then searched the reply for that pattern, and broke whenever the model phrased it
differently. On 13 June 2023 OpenAI added **function calling** to its chat API: you pass tool descriptions as JSON
schemas, and the model, trained for it, returns a structured `tool_calls` field instead of text. Other providers added
the same within months, under the names tools or tool use. It is the feature that made agents practical.
:::

:::step{type=concept title="A tool, described" file="02-first-tool/tools.py" line="1-21"}
The model never runs anything. It reads a **schema**: the tool's name, a description it chooses by, and its parameters as
a JSON schema:

```json
{"type": "function", "function": {
  "name": "check_stock",
  "description": "How many pieces of one kind of rescue gear are free on a date, and their ids.",
  "parameters": {"type": "object",
    "properties": {"kind": {"type": "string", "enum": ["stretcher", "rope", "..."]},
                   "date": {"type": "string", "description": "the date, YYYY-MM-DD"}},
    "required": ["kind", "date"], "additionalProperties": false}}}
```

Every word counts. The description decides **when** the model calls it; `enum` stops it inventing a kind ("litter",
"ice axe"); `required` and `additionalProperties: false` say exactly which arguments exist.

`store.py` (written, you do not change it) is the team's gear store: `check_stock(kind, date)` returns
`{"kind", "date", "free", "ids"}` from `data/`. `tools.run(name, arguments)` (written) runs a call: the arguments arrive as
JSON **text**, so it parses them first.
:::

:::step{type=task task=tool_schema title="Your turn: describe check_stock" file="02-first-tool/tools.py" line="8-13"}
In `tools.py`, replace `CHECK_STOCK` with the full schema: a real description, `kind` (a string with `"enum":
store.KINDS`) and `date` (a string), both required, and `"additionalProperties": False`.

There is nothing to run yet: the next task uses it. Press **Check**.
:::

:::step{type=concept title="One round trip" file="02-first-tool/once.py" line="1-14"}
With tools in the request, the model's reply can be a **tool call** instead of an answer. Captured in this lab, the raw
reply to "Are two stretchers free tomorrow?":

```text
{
 "role": "assistant",
 "content": null,
 "tool_calls": [
  {
   "id": "call_zYgxlkllf1z0HX0gHcxMabDW",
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

The model worked out "tomorrow" (the system prompt says today is 4 December 2026) and picked the kind from the enum. Now
your code must:

1. Append the model's message to the conversation, **with** its `tool_calls`. Keep only `role`, `content` and
   `tool_calls`: fields like `annotations` belong to replies, not requests.
2. Run each call and append a `{"role": "tool", "tool_call_id": <the call's id>, "content": <result>}` message. The id
   pairs each result with its call.
3. Call the model again with the same tools. Now it has the numbers.
:::

:::step{type=task task=one_round title="Your turn: run the tool, send the result back" file="02-first-tool/once.py" line="15-21"}
In `once.py`, write `answer_once(question)` as described: ask; no tool calls means return the content; otherwise append
the assistant message and one tool message per call, ask again, and return the second reply's content.

```bash run
cd /workspace/02-first-tool && python once.py
```

Captured in this lab with the finished code:

```text
Yes, there are two stretchers free tomorrow, with IDs STR-02 and STR-03.
```

Correct: the team has three stretchers, and STR-01 is booked for a drill on 5 December. The model did not know that; it
read it from your tool's result. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Who runs `check_stock`?
:::
- [ ] The model, on OpenAI's servers
- [x] Your program, after the model asks for it
- [ ] The gateway
:::explain
The model only writes the request (a name and JSON arguments). Your code decides whether and how to run it, which is why
an agent can be made safe (chapter 6).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What goes wrong if you send the tool result without first appending the model's message with its tool_calls?
:::
- [ ] Nothing
- [x] The API rejects the request: a tool message must answer a tool call that appears earlier in the conversation
- [ ] The model calls the tool again
:::explain
The conversation must read in order: the assistant asked (with an id), then the tool answered that id.
:::
:::

:::step{type=deep-dive title="Go deeper: tool descriptions in practice"}
- **Descriptions are prompts.** Models choose tools by their descriptions; a vague one ("gets data") leads to wrong or
  missing calls. Say what it returns and when to use it.
- **Strict schemas.** Some APIs offer a strict mode that guarantees the arguments match the schema; without it, check them
  yourself (chapter 4).
- **Sources:** OpenAI, "Function calling and other API updates" (13 June 2023); OpenAI API reference, tools; JSON Schema
  specification.
:::

:::step{type=recap}
You can now:

- describe a function to a model as a JSON schema, with an enum and required fields;
- read a tool call from a reply, run it, and send the result back with its id;
- explain why the model never runs anything itself.

Next, chapter 3: one round is not enough. The loop.
:::
