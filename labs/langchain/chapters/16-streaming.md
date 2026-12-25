:::step{type=story title="Four seconds of silence"}
An agent takes longer than a single model call. Navin's question about tomatoes below needs two or three model calls and
two tools, and on average that takes about four seconds. In the co-op's test app that meant four seconds of an empty screen.
Members pressed the button again, which started a second run, and the co-op paid twice.

Chapter 8 streamed a model's words. An agent can stream more: **what it is doing** ("looking up the tomato rate...")
the moment each step finishes, and then its **answer**, piece by piece. LangChain agents stream in several **modes**, and
you choose what to show.

:::mission
Report each step of an agent's run as it finishes, then stream only the words of the answer, and keep tool calls and
results out of the text.
:::
:::

:::step{type=history title="Progress you can see"}
:::before{title="Waiting blind"}
Early programs simply went quiet while they worked. Nobody could tell a slow program from a stuck one.
:::

In **1985** Brad Myers, a computer scientist, published a study of **percent-done progress indicators** (bars that show
how much of a job is done): people strongly preferred programs that showed their progress. Progress bars, spinners
and "typing..." indicators followed everywhere. Agents brought the idea back with a twist: their progress is a list of
**steps** ("searching", "calling a tool", "writing"), which is exactly what LangGraph's streaming reports.

:::solved
**A wait that explains itself.** Members see that something is happening, and what, so they do not press again.
:::

:::timeline
- **1985** Myers: people prefer programs that show their progress.
- **2024** Agent frameworks stream their steps.
:::
:::

:::step{type=concept title="Stream modes" file="16-streaming/bus_stream.py" line="16-19"}
Beside `invoke`, an agent has the method `stream`. It takes the same input, but it hands you parts of the run while the
run is still going on. What those parts are is your choice, the **stream mode**:

| Mode | What you get | Use it to |
|---|---|---|
| `"updates"` | after each finished step: the step's name and its new messages | show progress: "asks for storage_cost" |
| `"messages"` | each piece of each model answer, and each tool's result | show the answer as it is written |
| `"values"` | after each step: the whole state | look for a mistake |
| `"custom"` | whatever a tool sends by itself | show a tool's own progress |

`bus_stream.py` is finished. It streams chapter 11's bus helper, first in the mode `updates`, then in the mode `messages`.
Run it:

```bash run
cd /workspace/16-streaming && python bus_stream.py
```

A real run (the words of the answer can differ):

```text
stream_mode="updates": one part for every finished step
  model has finished, new messages: 1
  tools has finished, new messages: 1
  model has finished, new messages: 1
stream_mode="messages": every piece, behind the step it comes from
  model: '' '' '' '' '' '' '' '' '' '' '' ''
  tools: '14:20'
  model: '' 'The' ' next' ' bus' ' from' ' P' 'imp' 'al' 'gaon' ' leaves' ' at' ' ' '2' ':' '20' ' PM' '.' '' '' ''
```

This step is about the first half. The second half comes after your first task. This is the loop behind the first half:

```python
for part in agent.stream(question, stream_mode="updates", version="v2"):
    for step, update in part["data"].items():
        print(f"  {step} has finished, new messages: {len(update['messages'])}")
```

- Every `part` is a dictionary, and what you want is under its name `data`.
- In the mode `updates` the data is one more dictionary: the **name of the step** that has just finished, and what this step
  adds to the state. The names are `model` and `tools`, the two boxes of the agent's graph (chapter 11).
- `update["messages"]` is a list of the new messages, and you know them all: an `AIMessage` with `tool_calls`, a `ToolMessage`
  with a tool's result, an `AIMessage` with the answer.

`version="v2"` asks for this shape of the parts. It is the same for every mode, and LangChain's documentation uses it
everywhere. If you leave it out, you get an older shape, in which each mode looks different and there is no `data`. Many
examples on the web are written for the older one.
:::

:::step{type=task task=stream_steps title="Your turn: report each step" file="16-streaming/streaming.py" line="13-18"}
`steps(agent, question, on_line)` returns an empty list. Make it follow a run and describe it, one line for each thing that
happened:

| The new message | Its line or lines |
|---|---|
| has tool calls | one line for **each** call: `model: asks for storage_cost` |
| anything else | the step and the kind of the message: `tools: ToolMessage`, or `model: AIMessage` |

- `steps` gives back all lines as a list, in the order of the run.
- `on_line` is a function that your function is given (like `on_piece` in chapter 8). Call it with each line **the moment the
  line exists**, so that a screen can show it. If nobody gives an `on_line`, it is `print`.
- `type(message).__name__` is the kind of a message, as a text.
- Run the agent once for each question: every run costs money, and one stream gives you every line.

Two usual slips. Calling `on_line` only after the loop: the lines are right, but they all appear at once, when the run is
over. And reading `message.tool_calls` from every message: a `ToolMessage` has none, and Python stops with `AttributeError`.
Chapter 11 showed the polite way to ask.

See it work before you press Check. Here nobody gives an `on_line`, so your lines are printed:

```bash run
cd /workspace/16-streaming && python -c 'from streaming import navin_agent, steps; steps(navin_agent(), "What is the onion rate, and what do 10 crates cost for 3 days?")'
```

```text
model: asks for mandi_price
model: asks for storage_cost
tools: ToolMessage
tools: ToolMessage
model: AIMessage
```

(The order can differ, and the model may ask for both tools at once.)

Press **Check**.
:::

:::step{type=concept title="Only the words of the answer" file="16-streaming/bus_stream.py" line="21-30"}
Now the second half of `bus_stream.py`'s output. In the mode `messages`, the data of a part is a **pair**:

```python
for part in agent.stream(question, stream_mode="messages", version="v2"):
    chunk, metadata = part["data"]
```

The `chunk` is a piece of a message, as in chapter 8, and `chunk.content` is its text. The `metadata` is a dictionary that
says where the piece comes from: `metadata["langgraph_node"]` is the name of the step.

Look at what arrived, from the top:

1. **`model`, all texts empty.** The model is asking for a tool. The pieces of a tool call have no text; the call itself is
   in another part of the chunk.
2. **`tools: '14:20'`.** The result of the tool is a message too, so it comes along in one piece.
3. **`model`, with the words of the answer.** This is what a member should see.

What if you print every piece as it comes? We did that with Navin and a question about tomatoes:

```text
3601200Storing 30 crates for 6 days costs ₹360. The tomato rate is ₹1,200 per quintal.
```

`360` and `1200` at the front are the raw results of the two tools, glued together. So you have to choose the pieces. This
loop, for example, prints only what the tools gave back, `14:20`, and nothing the model wrote:

```python
for part in agent.stream(question, stream_mode="messages", version="v2"):
    chunk, metadata = part["data"]
    if metadata["langgraph_node"] == "tools":
        print(chunk.content)
```
:::

:::step{type=task task=stream_answer_text title="Your turn: stream the answer" file="16-streaming/streaming.py" line="21-25"}
`answer_text(agent, question, on_piece)` returns an empty text. Make it stream the agent's answer:

- `on_piece` is called with the **text** of each piece of the answer, the moment the piece arrives;
- pieces without any text are left out, and so are the results of the tools;
- at the end, `answer_text` returns the whole answer as one text. One stream is enough for all this: a second run would cost
  money again.

The usual slip: no look at the step. Then the member reads `360` in front of the answer, as you just saw.

See it work before you press Check. `main.py` asks the same question twice, once with `steps` and once with `answer_text`:

```bash run
cd /workspace/16-streaming && python main.py
```

Press **Check**.
:::

:::step{type=try title="Progress, then words"}
A real run (your times and words will differ):

```text
$ python main.py
 1.96s  model: asks for storage_cost
 1.96s  model: asks for mandi_price
 1.96s  tools: ToolMessage
 1.96s  tools: ToolMessage
 3.96s  model: AIMessage

Storing 30 crates for 6 days costs ₹360. The tomato rate is ₹1,200 per quintal.

79 characters in 2.19s
```

**The first half** shows the shape of the agent's work, with the seconds since the start. A tool here is a line of Python
arithmetic, so it takes no time you could notice. All the waiting is for the model. With these lines, a screen can say
"looking up the storage charge and the tomato rate..." for most of the wait.

Run it a few times, and the shape changes. We ran the question 16 times. In 10 runs the model asked for both tools in one
message, as above. In 6 runs it asked for one, waited for the result, and then asked for the other, which costs one more
model call. The whole run took between 2.5 and 6.7 seconds, and the first line came after 1.5 seconds on average.

**The second half** is the same question again. Only the words of the answer appear, as they are written: no tool calls,
and no raw `360` from a `ToolMessage`.

Why does `steps` have to call `on_line` inside the loop? Here is a real run of a version that first collects the lines and
reports them after the loop:

```text
 2.24s  model: asks for storage_cost
 2.24s  model: asks for mandi_price
 2.24s  tools: ToolMessage
 2.24s  tools: ToolMessage
 2.24s  model: AIMessage
```

The lines are right, and all five appear at the same moment, when the run is over. Correct, and useless for a progress
display. Streaming helps only if you use each piece as soon as it arrives.
:::

:::step{type=predict title="Guess first"}
:::question
You stream in the mode `"messages"` and print every piece, without looking at its step. What does a member see for a question
that needs a tool?
:::
- [x] The tool's raw result, stuck to the front of the answer
- [ ] Only the answer, because a tool call has no text
- [ ] The answer twice, once from the model and once from the tools
:::explain
The pieces of a tool **call** have no text, that is true. But the tool's **result** is a message with text, and it comes
along too: `3601200Storing 30 crates...`. Looking at the step keeps it out.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which mode tells your program that the agent has just asked for `mandi_price`?
:::
- [ ] `"custom"`, because that is where every tool is reported
- [x] `"updates"`, because it brings the new messages of each step
- [ ] None of them: tool calls stay inside the agent until the run is over
:::explain
When the step `model` finishes, its update holds the new `AIMessage`, and that message has the tool calls. The mode
`custom` stays empty unless a tool sends something itself.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Members pressed the button a second time while they waited. Why does showing the steps help?
:::
- [ ] The run gets shorter, so there is less time to press again
- [ ] The app can block the button until the first run is over
- [x] They see that the run is working, and on what
:::explain
The run takes as long as before. What changes is the wait: people prefer to see progress, as Myers found in 1985.
:::
:::

:::step{type=deep-dive title="Go deeper: more ways to stream"}
**Several modes at once.** `stream_mode=["updates", "messages"]` gives you both kinds of parts in one run, so the co-op does
not pay for two. Then ask each part what it is: `part["type"]` is `"updates"` or `"messages"`.

**A tool's own progress.** A slow tool can say how far it is. It gets the `runtime` of chapter 12, and sends a part in the mode
`custom` whenever it wants. This tool asks three bus stands, one after the other:

```python
for stop, leaves in {"Pimpalgaon": "14:20", "Ozar": "14:45", "Niphad": "15:10"}.items():
    runtime.stream_writer({"progress": f"asking the bus stand of {stop}"})
```

`bus_progress.py` is finished, and listens to both modes in one run, `stream_mode=["updates", "custom"]`:

```bash run
cd /workspace/16-streaming && python bus_progress.py
```

```text
 1.26s  updates: model has finished
 1.28s  custom: {'progress': 'asking the bus stand of Pimpalgaon'}
 2.28s  custom: {'progress': 'asking the bus stand of Ozar'}
 3.28s  custom: {'progress': 'asking the bus stand of Niphad'}
 4.28s  updates: tools has finished
 5.54s  updates: model has finished
```

Without the three lines in the middle, a member would see nothing for three seconds. `part["data"]` is exactly what the tool sent,
so you choose what stands in it.

**Many members at once.** `astream` does the same as `stream` for asynchronous code, with `async for`. A web server can
stream to many members at the same time with it, and send each piece as a Server-Sent Event (chapter 8).

**Words before a tool call.** A model can write a short sentence before it asks for a tool, such as "Let me check". It
comes from the step `model`, so your filter shows it. In our runs this model did that only when an instruction asked for it
(chapter 10).

**Event streaming.** In articles from 2026 you may meet `agent.stream_events(..., version="v3")`. LangGraph 1.3, the version in
this lab, still has it, but says that it goes away in version 1.4. The replacement is what you used here: `stream` with
modes and `version="v2"`.
:::

:::step{type=recap}
You can now:

- choose a stream mode: updates, messages, values, custom;
- report each step of an agent's run as it finishes;
- stream only the words of the answer, and say what a member sees without that filter;
- use each piece as soon as it arrives, after seeing what happens when you do not.

That ends Part 3. Next, chapter 17: documents. The co-op's rule book, loaded and cut into pieces Navin can search.

:::photo{src="/lesson-images/langchain/lc-16-notes.webp" alt="Handwritten notes about streaming an agent: An agent run can be streamed step by step and word by word. updates reports each finished step: model or tools. messages streams the tokens of every model call. Keep only text from the model node for the member's screen. Use each piece at once, or it is no progress at all. In our runs the tools were asked for after about 1.5 to 2.4 seconds." ai="true"}
One page of notes for this chapter. (The times are from an earlier model. In our runs with today's model the first line came
after 0.9 to 3.6 seconds.)
:::
:::
