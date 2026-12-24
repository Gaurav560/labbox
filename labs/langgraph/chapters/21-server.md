:::step{type=story title="Harsh needs a front door"}
Until now Harsh ran inside `python main.py`. The board's WhatsApp bridge, its website and the engineer's approval app
cannot import a Python file. They need a **server**: an address to which they can send a message. The server runs the graph,
keeps the thread of every conversation, streams progress back, and copes with many citizens who write at once.

You could write that server yourself, with FastAPI, threads, a database and a job queue. LangGraph brings one along. A file
named `langgraph.json` says where the graph is. The command `langgraph dev` runs it on your machine, with an HTTP API for
**threads** (conversations) and **runs** (one execution of the graph on a thread). And the package `langgraph_sdk` lets any
Python program talk to it. Later the same app can go to a production server without a change.

:::mission
Start the server with `langgraph dev`, and find out which detail of your graph it refuses. Repair that. Then write the
client function that sends a citizen's message and returns Harsh's answer.
:::
:::

:::step{type=history title="From scripts to servers"}
:::before{title="One program per request"}
Early web pages that did any work started a whole program for every request, and forgot everything when it ended.
:::

In **1993** the **Common Gateway Interface** let a web server run a script for each request. Python agreed on one way for
servers to call Python code with **WSGI** in **2003**. For long, streaming connections came **ASGI**, whose version 3 of
**2019** is the one in use today. Agents needed more than a request and a response: conversations that last for days, runs
that pause for a person, streams of tokens, work in the background. In **2024** LangChain released a server built for exactly
that, now called the **Agent Server**. It has threads, runs, streaming and a store of its own, and `langgraph dev` runs it on
your own machine.

:::solved
**Any program can talk to Harsh.** Over HTTP, with threads kept and runs managed by the server, not by your code.
:::

:::timeline
- **1993** CGI: a script per request.
- **2003** WSGI; **2019** ASGI for streaming.
- **2024** A server for agents: threads and runs.
:::
:::

:::step{type=concept title="An app the server can load" file="21-server/langgraph.json" line="1-7"}
A LangGraph app is a folder:

```text
21-server/
  langgraph.json        which graphs to serve, and where they are
  harsh/                the app's code, as a package
    graph.py            builds the graph; its last line is   graph = build_graph()
    prompts.py          the prompts, so they can be reviewed on their own
    tickets.py          the tools
  client.py             a program that talks to the server
```

The server reads `langgraph.json` first:

```json
{
  "dependencies": ["."],
  "graphs": {"harsh": "./harsh/graph.py:graph"},
  "env": {"LANGSMITH_TRACING": "false"}
}
```

- **`graphs`** gives each graph a name for the outside world, here `harsh`. After the name comes the file, a colon, and the
  variable in that file that holds the graph.
- **`dependencies`** lists what the app needs. The dot means the code in this folder.
- **`env`** holds settings for the server. This one says that nothing is sent to LangSmith, the company's service for traces.

The server then imports `harsh/graph.py` and takes the variable `graph`. It keeps every thread itself: `langgraph dev` writes
them into a folder `.langgraph_api` next to `langgraph.json`, and a server in production writes them to Postgres. Your graph
only describes the work.
:::

:::step{type=try title="Start it, and read why it refuses" file="21-server/harsh/graph.py" line="17-29"}
The server keeps its terminal busy. So open a **second terminal** with the **+** next to the Terminal tab, and start it there:

```bash run
cd /workspace/21-server && langgraph dev --no-browser --port 2024
```

`--no-browser` stops it from opening a web page. `--port 2024` is the number at which it will answer:
`http://localhost:2024`.

It prints a long log. These are the two lines that matter, without their dates and details:

```text
... Graph 'harsh' failed to load: ValueError: Heads up! Your graph 'graph' from './harsh/graph.py' includes a custom checkpointer (type <class 'langgraph.checkpoint.memory.InMemorySaver'>). With LangGraph API, persistence is handled automatically by the platform, so providing a custom checkpointer (type <class 'langgraph.checkpoint.memory.InMemorySaver'>) here isn't necessary and will be ignored when deployed.
... Application startup failed. Exiting.
```

"Persistence" means keeping the threads. Every graph in this course so far brought its own checkpointer for that, and the
server refuses such a graph.

Nothing answers at port 2024 yet, but the command has not ended. It watches your files, and tries again as soon as you save a
change. So leave it running. From here on, this is **the server's terminal**, and everything else happens in the first one.
:::

:::step{type=task task=server_graph title="Your turn: a graph the server accepts" file="21-server/harsh/graph.py" line="17-29"}
**The goal:** the server loads your graph, and answers.

Change the end of `build_graph`, so that the graph comes without a checkpointer of its own. After that, nobody uses the import
of `InMemorySaver` at the top any more: remove it.

**It works when** the server's terminal shows `Application started up in ...` a few seconds after you save, and when the server
answers a question from your first terminal:

```bash run
curl -sS --retry 15 --retry-connrefused --retry-delay 1 localhost:2024/ok
```

You should see `{"ok":true,"services":{"database":"skipped","core_api":"healthy"}}`. (The options with `--retry` let `curl`
wait while the server is still starting.)

The usual slip: removing the import, but not its use. The server's terminal then shows
`NameError: name 'InMemorySaver' is not defined`.

If nothing answers at all, look into the server's terminal. Did it stop, or did you close it? Then start it there again with
the same command.

Press **Check**. It starts a server of its own on your folder and sends it a message.
:::

:::step{type=concept title="Threads and runs, from a client" file="21-server/client.py" line="7-11"}
A program that talks to a server is called a **client**. The client from `langgraph_sdk` offers what you did by hand in Part 2:

| In Part 2 | Through the server |
|---|---|
| a `thread_id` that you chose | `client.threads.create()` gives you a new one |
| `app.invoke(input, config)` | `client.runs.wait(thread_id, "harsh", input=...)` |
| `app.stream(input, config, ...)` | `client.runs.stream(thread_id, "harsh", input=..., stream_mode="updates")` |
| `app.get_state(config)` | `client.threads.get_state(thread_id)` |
| `Command(resume=...)` | `client.runs.wait(thread_id, "harsh", command={"resume": ...})` (chapter 24) |

`runs.wait` waits until the run is finished, and gives back the state of the thread. Here is a first conversation, with
`runs.stream`. Run it while the server is up:

```bash run
cd /workspace/21-server && python - <<'EOF'
from langgraph_sdk import get_sync_client

client = get_sync_client(url="http://127.0.0.1:2024")
thread = client.threads.create()
hello = {"messages": [{"role": "user", "content": "Good morning!"}]}
for part in client.runs.stream(thread["thread_id"], "harsh", input=hello, stream_mode="updates"):
    if part.event == "updates":
        message = part.data["agent"]["messages"][0]
        print(message["type"], "|", message["content"])
print(client.threads.get_state(thread["thread_id"])["values"]["messages"][0])
EOF
```

```text
ai | Good morning! How can I help with your water complaint today?
{'content': 'Good morning!', 'additional_kwargs': {}, 'response_metadata': {}, 'type': 'human', 'name': None, 'id': '4a6c6218-bfa2-53f4-b7d9-2c74db081435'}
```

Everything that travels over HTTP is **JSON**, so there are no message objects here. Going in, a message is a dictionary with a
`role` and its `content`. Coming back, it is a dictionary too, and its text is again under `"content"`.

:::diagram{name="lg-server"}
A real conversation: one thread, one run for each message, and a restart of the server.
:::
:::

:::step{type=task task=sdk_client title="Your turn: talk to the server" file="21-server/client.py" line="7-11"}
**The goal:** `ask` sends one message to Harsh, waits until he is done, and returns his answer as text.

Finish `ask(client, thread_id, text)`:

- the message comes from the user, and its content is `text`;
- it goes to the graph `harsh`, on the thread that `ask` was given. The table names the method that waits for the end of a run;
- the answer is the text of the last message in the state that comes back.

**It works when** two calls with the same thread are one conversation: Harsh still knows the first message at the second one.

The usual slip: `.content`, as in the earlier chapters. We tried it: `AttributeError: 'dict' object has no attribute
'content'`.

`client.py` calls your function once for every text that you give it:

```bash run
cd /workspace/21-server && python client.py "Any update on my complaints?" "98220"
```

You should see a question for the phone number, and then the two complaints. `Connection refused` means that the server is not
running: look into its terminal.

Press **Check**.
:::

:::step{type=try title="Two messages, one thread, kept by the server"}
The same conversation once more, with the server still running in its terminal:

```bash run
cd /workspace/21-server && python client.py "Any update on my complaints?" "98220"
```

```text
> Any update on my complaints?
  Please share the phone number linked to your complaints so I can check for updates.
> 98220
  Your no-water complaint, T-4471, has a crew assigned, visiting Wednesday 8:00 to 11:00. For dirty water, T-4475, a sample was taken, the lab result is expected by Wednesday 18:00.
(thread ...aa2740af: 9 messages saved by the server)
```

(In two of our four runs the model asked for the number twice, in two sentences that were almost the same. That is the model,
not your code.)

This is the agent of chapter 13, now behind HTTP. `client.py` never touched a checkpointer, and still the second message knew
the first: the server loaded the thread, ran the graph, and saved it again. Nine messages are in it: two from the citizen, the
first answer, two requests for tools, three results, and the last answer.

Now stop the server and see what is left. Press **Ctrl+C** in its terminal, and start it there again with the same command:
`cd /workspace/21-server && langgraph dev --no-browser --port 2024`. Then ask it for its threads:

```bash run
cd /workspace/21-server && python - <<'EOF'
from langgraph_sdk import get_sync_client

client = get_sync_client(url="http://127.0.0.1:2024")
for thread in client.threads.search():
    messages = client.threads.get_state(thread["thread_id"])["values"]["messages"]
    print(thread["thread_id"][-8:], "|", len(messages), "messages | the first one:", messages[0]["content"])
EOF
```

```text
aa2740af | 9 messages | the first one: Any update on my complaints?
2aaa5eb0 | 9 messages | the first one: Any update on my complaints?
44829497 | 2 messages | the first one: Good morning!
```

The restarted server still knows every conversation, down to the "Good morning!" from the example.

When you are done, stop the server with **Ctrl+C**. In chapter 24 you start another one on the same port. If this one is still
running then, the new one quietly takes another port. We tried it: `Port 2024 is already in use, using port 41177 instead.` Your
client would then talk to the old server.

In production, the same `langgraph.json` is built into a container that runs with Postgres and Redis behind it. The client code
stays as it is. Only the address changes.
:::

:::step{type=predict title="Guess first"}
:::question
You stop `langgraph dev`, start it again, and look for a conversation from before. What do you find?
:::
- [x] The thread, with all its messages
- [ ] Nothing, because a development server keeps its threads only in memory
- [ ] The thread, but its messages are empty until somebody writes again
:::explain
We tried it above: the restarted server listed all three threads. `langgraph dev` writes them into the folder `.langgraph_api`.
For a clean start, stop the server and delete that folder. We tried that as well, and the list was empty. It is still a
development server: one machine, one folder. A server in production keeps its threads in Postgres.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the server refuse a graph with its own checkpointer?
:::
- [ ] A checkpointer makes every answer slower, and a server has to be fast
- [x] The server saves every thread itself
- [ ] A server is not allowed to write to files or to a database of its own
:::explain
Two places that save the same thread could disagree about it. So there is only one, and it belongs to the server.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What is a run?
:::
- [ ] A conversation with one citizen, from the first message to the last
- [ ] The time from the start of the server until somebody stops it
- [x] One execution of the graph on a thread
:::explain
A thread holds the conversation, and every message starts a run on it. A run has an id and a status of its own. A client can
wait for it, stream it, or leave it to work in the background.
:::
:::

:::step{type=deep-dive title="Go deeper: serving graphs"}
**Studio.** The first lines of the server's log name a "Studio UI". LangSmith Studio is a web page that draws your graph, shows
its threads, and goes back in time by clicking (chapter 11). You sign in to LangSmith for it, and your browser has to reach the
server, so try it on your own computer. With `LANGSMITH_TRACING` set to `false`, as here, the conversations stay on your server.

**Background runs.** `client.runs.create(...)` starts a run and returns at once. `client.runs.join(thread_id, run_id)` waits for
it later. Long research runs (chapter 23) work this way.

**Double texting.** A citizen sends a second message while the first run is still working. The server puts the second run into a
queue. With `multitask_strategy="reject"` or `"interrupt"` in the call it refuses the second one, or stops the first one.

**Your own server.** A FastAPI app that calls `graph.invoke` with a Postgres checkpointer works too. You then build the API for
the threads, the queue and the streaming yourself.
:::

:::step{type=recap}
You can now:

- lay out a LangGraph app with `langgraph.json` and a package;
- run it with `langgraph dev`, stop it, start it again, and read in its log why it refuses a graph;
- talk to it with the SDK: threads, runs and state;
- tell development (`langgraph dev`) from production (a server with Postgres and Redis).

Next, chapter 22: Deep Agents, for long tasks with files and helpers.

:::photo{src="/lesson-images/langgraph/lg-21-notes.webp" alt="Handwritten notes titled A local server, langgraph dev, threads and runs: langgraph.json says where the graph is, and langgraph dev serves it over HTTP and keeps the threads itself, so the graph must not bring its own checkpointer; langgraph.json, langgraph dev, threads.create, runs.wait, the answer as JSON; with its own checkpointer the server refused the graph; after a restart the thread was still there; it is kept in .langgraph_api; messages come back as dicts, so use the content key" ai="true"}
One page of notes for this chapter.
:::
:::
