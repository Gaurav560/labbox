:::step{type=story title="Three seconds of nothing"}
A citizen asks Harsh for an update in the board's chat app. Harsh looks up the tickets, and the ticket system is slow: about
a second. Then a model writes the reply, which takes another second or two. For almost three seconds the screen shows
nothing. People tap again, close the app, or call the helpline, which is exactly what the chat was meant to prevent.

Not much can be done about the work itself. What can change is what the citizen **sees** while it happens: "finding your
tickets", "checking the crew schedule", and then the reply, appearing piece by piece long before it is finished. LangGraph
streams all of that from a running graph: progress events written by your nodes, and the model's words as they arrive.

:::mission
Send progress events from the slow lookup node, then stream progress and the reply's tokens together, the way a chat
screen needs them.
:::
:::

:::step{type=history title="Response times people can bear"}
:::before{title="Waiting without a sign"}
A program that works silently looks exactly like a program that has stopped. People cannot tell the difference, and
assume the worst.
:::

In **1968** Robert B. Miller described how people experience waiting at a computer, and Jakob Nielsen put the limits into
three numbers in **1993**: about **0.1 seconds** feels instant, about **1 second** keeps the user's train of thought, and after
about **10 seconds** attention is lost unless the system shows progress. Teleprinters had always shown text as it came, one
character at a time. A first web browser received events pushed by a server in **2006**, with **Server-Sent Events**, which
later became a web standard. And in **November 2022** ChatGPT made the word-by-word answer the normal face of a language
model.

:::solved
**The first sign of life in well under a second**, and the answer readable while it is still being written.
:::

:::timeline
- **1968** Miller: response time and attention.
- **1993** Nielsen's limits: 0.1 s, 1 s, 10 s.
- **2006** Server-Sent Events.
- **2022** Answers that appear word by word.
:::

A Teletype Model 33, the terminal of countless early computers. It printed every answer one character at a time, as it arrived: streaming, at ten characters a second.

:::photo{src="/lesson-images/langgraph/teletype.webp" alt="A beige teleprinter with a round-key keyboard, a paper tape punch on its left and a paper roll holder above, on its own stand" credit="Dennis van Zuijlekom" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Teletype_Model_33_ASR_(1968)_(14689737122).png"}
A Teletype Model 33 ASR from 1968.
:::
:::

:::step{type=concept title="Progress from inside a node" file="18-streaming/stream.py" line="27-34"}
A node can send events of its own while it is still running. It asks LangGraph for a **stream writer**, which is a function.
Whatever the node gives to that function comes out of the stream at once. Here the night watch checks its pumps, half a
second for each:

```python
from langgraph.config import get_stream_writer

def check_pumps(state: Round) -> dict:
    tell = get_stream_writer()
    for number, pump in enumerate(state["pumps"], start=1):
        tell({"progress": f"pump {number} of {len(state['pumps'])}: {pump}"})
        time.sleep(0.5)     # measuring takes a while
    return {}

for chunk in app.stream({"pumps": ["Canal Road", "Dam Road", "Old Market"]}, stream_mode="custom"):
    print(f"{time.perf_counter() - start:.1f} s", chunk)
```

```text
0.0 s {'progress': 'pump 1 of 3: Canal Road'}
0.5 s {'progress': 'pump 2 of 3: Dam Road'}
1.0 s {'progress': 'pump 3 of 3: Old Market'}
```

The three events arrived one by one, not together at the end of the node. `stream_mode="custom"` is the mode for your own
events. If nobody asks for it, for example in a plain `invoke`, the events are dropped and the node works as before.

One catch for tests: the writer needs a running graph. We called `lookup({"phone": "98220"})` directly, as a unit test might,
and got `RuntimeError: Called get_config outside of a runnable context`. Test such a node through its graph (chapter 20).
:::

:::step{type=task task=progress_events title="Your turn: progress from a node" file="18-streaming/stream.py" line="27-34"}
**The goal:** the citizen sees what the slow lookup is doing.

`lookup` waits twice: for the ticket system, and for the crew schedule. Send one event before each wait. Each event is a
dictionary with the key `progress`:

| When | The text |
|---|---|
| before the first wait | `finding your tickets` |
| before the second wait | `found 2, checking the crew schedule`, with the number of tickets in `found` |

`get_stream_writer` is already imported.

**It works when** the first event arrives at once and the second one half a second later.

The usual slip: sending a bare text instead of a dictionary. The node still runs, but the next task reads the key
`progress`, and a text has no keys. We tried it: `TypeError: string indices must be integers, not 'str'`.

Watch only your own events:

```bash run
cd /workspace/18-streaming && python - <<'EOF'
import time

from stream import build_graph

start = time.perf_counter()
for chunk in build_graph().stream({"phone": "98220"}, stream_mode="custom"):
    print(f"{time.perf_counter() - start:.1f} s", chunk)
EOF
```

```text
0.0 s {'progress': 'finding your tickets'}
0.5 s {'progress': 'found 2, checking the crew schedule'}
```

Press **Check**.
:::

:::step{type=concept title="Several stream modes at once" file="18-streaming/stream.py" line="51-56"}
You have seen three stream modes. With the fourth, `"messages"`, the answer of a model arrives piece by piece:

| Mode | Each chunk | Use it for |
|---|---|---|
| `"values"` | the whole state after each step | debugging, simple screens |
| `"updates"` | `{node: its update}` after each step | following the steps, as in most chapters |
| `"custom"` | whatever a node gave to its stream writer | progress, partial results |
| `"messages"` | a pair: a piece of a message, and information about it | showing an answer while it is written |

`stream_mode` can also be a list. Then every item is a pair of the mode and its chunk. The night watch's graph has a second
node, `write_report`, in which a model writes a short report:

```python
for mode, chunk in app.stream({"pumps": ["Canal Road", "Dam Road"]}, stream_mode=["custom", "messages"]):
    if mode == "custom":
        print(mode, chunk)
    else:
        piece, meta = chunk
        print(mode, meta["langgraph_node"], repr(piece.content))
```

```text
custom {'progress': 'pump 1 of 2: Canal Road'}
custom {'progress': 'pump 2 of 2: Dam Road'}
messages write_report ''
messages write_report 'Can'
messages write_report 'al'
messages write_report ' Road'
messages write_report ' and'
messages write_report ' Dam'
messages write_report ' Road'
messages write_report ' pumps'
messages write_report ' run'
messages write_report ' well'
messages write_report '.'
messages write_report ''
messages write_report ''
messages write_report ''
```

Three things to see here:

- The pieces are **tokens**, the units in which a model writes. They are not always whole words.
- Some pieces are empty. The model's first and last pieces carry other information, but no text.
- `meta["langgraph_node"]` names the node in which the model is writing. In a graph with a classifier or a checker, those
  models send their pieces too, and nobody wants to read them on a citizen's screen.

The node itself did not change for this. It still calls `invoke`. LangGraph notices that somebody asked for `"messages"`, and
lets the model stream.

:::diagram{name="lg-stream"}
One run on a time line: what the citizen sees, and when.
:::
:::

:::step{type=task task=stream_tokens title="Your turn: the reply piece by piece" file="18-streaming/stream.py" line="51-56"}
**The goal:** one stream for the chat screen: first the progress, and then the reply while it is still being written.

Finish `events(app, phone)`. It is a **generator**: a function with `yield`. Each `yield` hands one pair to the program that
called it, and then the function goes on. Today it waits for the whole reply and hands it over in one piece. For phone 98220 the
screen wants pairs like these, each one at the moment when it is there:

```python
("progress", "finding your tickets")
("progress", "found 2, checking the crew schedule")
("token", "T")
("token", "-")
("token", "447")
```

And so on, until the last piece of the reply. **It works when**

- the pieces together are the whole reply;
- only the words of the node `reply` reach the screen. In a bigger graph another node may ask a model too, and those words are not
  for the citizen;
- no piece is empty. We counted 4 empty ones in one reply, and a screen that starts a new line for each piece would show them;
- one call of `events` runs the graph once. A second run would wait again, and the reply would be paid for twice.

```bash run
cd /workspace/18-streaming && python main.py
```

You should see two progress lines, and then the reply with a `|` after every piece.

Press **Check**.
:::

:::step{type=try title="What the citizen's screen would show"}
```bash run
cd /workspace/18-streaming && python main.py
```

One of our runs:

```text
[0.00s] ... finding your tickets
[0.50s] ... found 2, checking the crew schedule
[2.35s] first token
T|-|447|1|:| An| East| zone| crew| |2| has| been| assigned|,| with| a| visit| scheduled| for| Wednesday| between| |8|:|00| and| |11|:|00|.
|T|-|447|5|:| The| health| team| has| taken| a| water| sample|,| with| lab| results| expected| by| Wednesday| |18|:|00|.|
[2.71s] done, 57 chunks
```

A `|` marks where a piece ended. The ticket number came in four pieces, `T`, `-`, `447` and `1`, and most words bring the
space in front of them along.

Now read the times. The first sign of life came at **0.00 s** and the second at 0.50 s. The lookup was finished at about 1 second,
and the model began. Its first token arrived at **2.35 s**, the last at **2.71 s**. In two more runs the first token came at
2.14 s and 2.52 s, and the end at 2.50 s and 3.03 s. The progress events never moved.

Without streaming, the citizen would look at an empty screen for 2.71 seconds. With it, the longest silence is the time
between the second event and the first token, almost two seconds. A third event, "writing your reply", would cut that in
two.

The work took exactly as long as before. Only the waiting feels different.
:::

:::step{type=predict title="Guess first"}
:::question
You call `app.invoke({"phone": "98220"})` on this graph, with the stream writer still in `lookup`. What happens to the
progress events?
:::
- [x] Nobody receives them, and the result is the same
- [ ] They are added to the state, under the key `progress`
- [ ] `invoke` stops with an error, because nobody reads the stream
:::explain
We tried it: `invoke` returned the usual state, `phone`, `facts` and `reply`, with no sign of the events. A stream writer only
matters to a caller that asks for the custom stream.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `events` look at `meta["langgraph_node"]`?
:::
- [ ] The mode `messages` gives nothing until the name of a node is asked for
- [x] Other nodes may call a model too, and their words are not for the citizen
- [ ] The reply arrives sooner when only the pieces of one single node have to be read
:::explain
In the graph of chapter 14, the labels of the checker would otherwise appear on the citizen's screen.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What did streaming change about the total time of the run?
:::
- [ ] It halved it, because the reply is read and written at the same time
- [ ] It made it longer, because every small piece has to be sent on its own
- [x] Nothing: it changed what the citizen sees while waiting
:::explain
Streaming is about how the waiting feels: an early sign of progress, and a reply that can be read while it is written.
:::
:::

:::step{type=deep-dive title="Go deeper: streaming to a real screen"}
**To the browser.** A web server turns these events into Server-Sent Events or websocket messages; chapter 21's server
does it for you, and its client library streams the same modes.

**Two citizens at once.** A web server has many conversations open at the same time. While one of them waits for the model, the others
must go on. `astream` is `stream` for this case (chapter 9 showed what `async` does):

```bash run
cd /workspace/18-streaming && python - <<'EOF'
import asyncio, time
from stream import build_graph

app, start = build_graph(), time.monotonic()

async def screen(phone):
    async for mode, chunk in app.astream({"phone": phone}, stream_mode=["custom", "updates"]):
        news = chunk["progress"] if mode == "custom" else "done: " + ", ".join(chunk)
        print(f"[{time.monotonic() - start:.1f}s] {phone} | {news}")

async def both():
    await asyncio.gather(screen("98220"), screen("70300"))

asyncio.run(both())
EOF
```

```text
[0.0s] 98220 | finding your tickets
[0.0s] 70300 | finding your tickets
[0.5s] 98220 | found 2, checking the crew schedule
[0.5s] 70300 | found 1, checking the crew schedule
[1.0s] 98220 | done: lookup
[1.0s] 70300 | done: lookup
[2.6s] 70300 | done: reply
[2.9s] 98220 | done: reply
```

One program, two streams, and nobody waits for the other. Your nodes stay as they are. In an async run, LangGraph puts an ordinary
node into a thread of its own, so its `time.sleep` holds up nobody else.

**Subgraphs.** Add `subgraphs=True` to see events from inside subgraphs too, each with its namespace (chapter 16).

**Tokens are not words.** Screen code should never expect whole words in a piece. Show the pieces as they come.

**A newer form of the chunks.** With `version="v2"` in the call, every chunk is a dictionary with the same three keys,
whatever modes you ask for: `type` (the mode, such as `"custom"`), `ns` (the namespace, empty for the outer graph) and `data`.
Without it, the form depends on the modes, as in this chapter.
:::

:::step{type=recap}
You can now:

- send progress events from inside a node with `get_stream_writer`;
- stream several modes at once and tell them apart;
- show a model's reply piece by piece, only from the node that talks to the citizen;
- measure what streaming changes: the time to the first sign of life, not the total time;
- stream to two people at once with `astream` ("Go deeper").

Next, chapter 19: the Functional API, the same durable machinery in plain Python functions.

:::photo{src="/lesson-images/langgraph/lg-18-notes.webp" alt="Handwritten notes titled Streaming, show progress while the work happens: a node sends progress with get_stream_writer, and stream_mode custom and messages together give progress and the reply tokens as they arrive; 0.00 seconds finding your tickets, 0.50 seconds found 2, the model starts, 2.27 seconds first token, 3.09 seconds done; the same total time with no long silent wait; filter tokens to the reply node; 4 empty chunks, so check the content; a node called outside a run raises RuntimeError" ai="true"}
One page of notes for this chapter. Its times come from an earlier run.
:::
:::
