:::step{type=story title="Harsh needs a front door"}
Until now Harsh ran inside `python main.py`. The board's WhatsApp bridge, its website and the engineer's approval app
cannot import a Python file. They need a **server**: an address to which they can send a message. The server runs the graph,
keeps the thread of every conversation, streams progress back, and copes with many citizens who write at once.

You could write that server yourself, with FastAPI, threads, a database and a job queue. LangGraph brings one along. A file
named `langgraph.json` says where the graph is. The command `langgraph dev` runs it on your machine, with an HTTP API for
**threads** (conversations) and **runs** (one execution of the graph on a thread). And the package `langgraph_sdk` lets any
Python program talk to it. Later the same app can move to a production server. Your code stays as it is, but that server has
conditions of its own. This chapter names them too, so that they do not surprise you on the day of the release.

:::mission
Start the server with `langgraph dev`, and find out which detail of your graph it refuses. Repair that. Then write the
client function that sends a citizen's message and returns Harsh's answer. At the end you put a lock on the server, and decide
what it does when two messages come at once.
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

(The other files that you see there come later in this chapter.) The server reads `langgraph.json` first:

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

"Persistence" means keeping the threads. Every graph of this course that kept threads brought its own checkpointer for that.
The server refuses such a graph: two places that save the same thread could disagree about it. So there is only one, and it
belongs to the server.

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
wait while the server is still starting. Until then it may print a line such as `curl: (7) Failed to connect to localhost port
2024`. That is no mistake of yours: it tries again by itself.)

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

This server speaks **JSON**, a plain text form for data, so there are no message objects here. Going in, a message is a
dictionary with a `role` and its `content`. Coming back, it is a dictionary too, and its text is again under `"content"`.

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

:::step{type=predict title="Guess first"}
:::question
You stop `langgraph dev`, start it again, and look for a conversation from before. What do you find?
:::
- [x] The thread, with all its messages
- [ ] Nothing, because a development server keeps its threads only in memory
- [ ] The thread, but its messages are empty until somebody writes again
:::explain
You will see it in the next step. `langgraph dev` writes the threads into the folder `.langgraph_api`, and reads them again when it
starts. For a clean start, stop the server and delete that folder. We tried that as well, and the list was empty.
:::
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
:::

:::step{type=try title="Who may read which conversation?" file="21-server/harsh/sign_in.py" line="8-23"}
Look once more at what you just did. You asked for all threads, and the server handed them over. It never asked who you are.
Everybody who can reach port 2024 can do the same, and read the complaints, the phone number and the street of every citizen.
Chapter 7 told you to treat the id of a thread like the id of a session, as a secret. Here all these secrets are one call away. The
server says so itself when it starts, in a line of its log that is easy to miss: `Using auth of type=noop`. It means that nobody is
checked.

`client.py` writes the phone number onto each new thread, and `client.threads.search(metadata={"phone": "98220"})` finds only the
threads with that number. That is a filter, and not a lock: the caller chooses it, and the caller can leave it out.

The lock belongs into the server. `harsh/sign_in.py` holds one, in two functions:

```python
@auth.authenticate
async def who_is_it(authorization: str | None) -> str:
    phone = TOKENS.get((authorization or "").removeprefix("Bearer "))
    if phone is None:
        raise Auth.exceptions.HTTPException(status_code=401, detail="Please sign in.")
    return phone

@auth.on
async def only_your_own(ctx: Auth.types.AuthContext, value: dict) -> dict:
    owner = {"owner": ctx.user.identity}
    if value.get("metadata") is not None:
        value["metadata"].update(owner)  # what is new gets the mark of its owner
    return owner  # and a request finds only what carries this mark
```

- **Who is it?** `who_is_it` runs before every request. The citizen's app sends a **token** along: a long secret text that it was
  given when the citizen signed in. The function answers with the phone number that belongs to this token, or with an error. A real
  service asks its login service. Here a small table with two invented tokens is enough.
- **What may they touch?** `only_your_own` runs before the server creates, reads or searches anything. It writes the citizen's
  number onto every new thread. And what it returns is a condition: the server works only with threads that carry this mark.

One setting switches the lock on, and `service.json` has it. The rest of that file you know from `langgraph.json`:

```json
"auth": {
  "path": "./harsh/sign_in.py:auth",
  "disable_studio_auth": true
}
```

(The second line closes a side door. Without it, the development server also lets in LangSmith Studio, LangChain's web page for
looking at graphs, which has no token of yours. We tried it, and a request that only called itself Studio came through.)

Go to the server's terminal, press **Ctrl+C**, and start the server there with this file. (`pkill` stops an old server that you may
have left running somewhere else.)

```bash run
cd /workspace/21-server && pkill -x langgraph; sleep 3; langgraph dev --config service.json --no-browser --port 2024
```

Wait until it shows `Application started up in ...`. Then, in your first terminal, the citizen with the number 98220 starts a
conversation, and three callers try to read it: the citizen, another citizen, and somebody with a token that does not exist.

```bash run
cd /workspace/21-server && python - <<'EOF'
from langgraph_sdk import get_sync_client

def client_of(token):
    return get_sync_client(url="http://127.0.0.1:2024", headers={"Authorization": f"Bearer {token}"})

question = {"messages": [{"role": "user", "content": "Any update on my complaints?"}]}
thread_id = client_of("token-of-98220").threads.create()["thread_id"]
client_of("token-of-98220").runs.wait(thread_id, "harsh", input=question)

for token in ["token-of-98220", "token-of-70300", "no-such-token"]:
    client = client_of(token)
    try:
        print(token, "| finds", len(client.threads.search()), "conversation(s)")
        print(token, "| reads:", client.threads.get_state(thread_id)["values"]["messages"][0]["content"])
    except Exception as e:
        print(token, "|", type(e).__name__, "|", e)
EOF
```

```text
token-of-98220 | finds 1 conversation(s)
token-of-98220 | reads: Any update on my complaints?
token-of-70300 | finds 0 conversation(s)
token-of-70300 | NotFoundError | thread 01a2a5f2-48a2-744c-b17f-4d7f552d7937 not found
no-such-token | AuthenticationError | Please sign in.
```

The second citizen even knew the thread's id, and it did not help: for them this thread does not exist. Two more things are worth
knowing before you use this in a service of your own:

- **Old threads have no owner.** The conversations from before the restart carry no mark, so nobody finds them any more, not even
  their own citizen. A service that adds the lock later must first write the owner onto its old threads.
- **The store is not covered.** We put a note about one citizen into the store of chapter 12, and with this file the other citizen
  could read it. A store needs a rule of its own, `@auth.on.store`.
:::

:::step{type=try title="A second message before the first is answered" file="21-server/two_messages.py" line="21-24"}
People write in pieces. "Any update on my complaints?", and a moment later: "My number is 98220." The second message arrives while
Harsh is still working on the first one. This has a name, **double texting**, and the server must know what to do then.

`two_messages.py` does exactly this. `runs.create` starts the first run and returns at once, without waiting for the answer. Half a
second later comes the second message, and its call says what should happen:

```python
first = client.runs.create(thread_id, "harsh", input=human("Any update on my complaints?"))  # does not wait
time.sleep(0.5)
...
    client.runs.wait(thread_id, "harsh", input=human("My number is 98220."), multitask_strategy=strategy)
```

If you leave `multitask_strategy` out, the server takes `enqueue`: one run after the other. See what that means for the citizen:

```bash run
cd /workspace/21-server && python two_messages.py enqueue
```

```text
7.4 seconds. The thread:
  human | Any update on my complaints?
  ai | Please share the phone number linked to your complaints so I can check for updates.
  human | My number is 98220.
  ai | Your no-water complaint, T-4471, has East zone crew 2 assigned, with a visit scheduled Wednesday 8:00 to 11:00. For dirty water, T-4475, the health team took a sample, and the lab result is expected by Wednesday 18:00.
```

Nothing is lost. But Harsh asks for a number that is already on its way, and the citizen waits for two answers. Now the same two
messages with `interrupt`:

```bash run
cd /workspace/21-server && python two_messages.py interrupt
```

```text
4.3 seconds. The thread:
  human | Any update on my complaints?
  human | My number is 98220.
  ai | You have two open complaints. T-4471, no water, has a crew assigned for Wednesday 8:00 to 11:00. T-4475, dirty water, a sample was taken and the lab result is expected by Wednesday 18:00.
```

The server stopped the first run. The first message stayed in the thread, the second one came after it, and one run answered both.
We tried it five times, and it was the same each time. The two other strategies:

```bash run
cd /workspace/21-server && python two_messages.py rollback && python two_messages.py reject
```

```text
3.5 seconds. The thread:
  human | My number is 98220.
  ai | I found two open complaints for your number: T-4471, no water, and T-4475, dirty water, both at Tilak Nagar, lane 3. Which ticket would you like an update on?
the second message was refused: 409 Conflict
1.7 seconds. The thread:
  human | Any update on my complaints?
  ai | Please share the phone number linked to your complaints so I can check for updates.
```

With `rollback` the first message is gone, so Harsh has to ask what the citizen wants. With `reject` the second one never arrives,
and the client must send it again later.

| `multitask_strategy` | The first run | The second message | Good for |
|---|---|---|---|
| `enqueue` (the default) | goes on to its end | waits for its turn | orders that must all be carried out |
| `interrupt` | is stopped; its message stays | is answered together with the first one | a chat |
| `rollback` | is stopped, and removed with its message | starts as if the first one was never sent | a corrected message that replaces the first |
| `reject` | goes on to its end | is refused | work that must not run twice at the same time |

So the bridge to WhatsApp takes `interrupt`. ("Go deeper" shows the one loose end that it can leave.)
:::

:::step{type=concept title="From your computer to production"}
`langgraph dev` is made for development: one process, and one folder with all the threads. A service for a whole town needs
Postgres for its threads, several processes that share the work, and a queue between them. LangChain sells a server that does all
this. It is the production version of the **Agent Server**, and it reads the same folder and the same `langgraph.json`. Your graph and
`client.py` stay as they are. Only the address changes.

This server is a product, and it has conditions. There are two ways to it, and a third way without it:

| | LangChain's cloud | the Agent Server on your own machines | a server that you write |
|---|---|---|---|
| Who runs it | LangChain | you, best on Kubernetes | you |
| What you hand over | the folder, with `langgraph deploy` or from GitHub | an image, made with `langgraph build` | a FastAPI app that calls the graph, with a Postgres checkpointer |
| What it asks for | a paid plan, from "Plus" on | Postgres, Redis, a LangSmith API key and a **licence key**, which it checks when it starts | Postgres |
| Threads, queue, streaming, double texting | come with it | come with it | you build them |
| The lock (`"auth"`) | works | only with an enterprise licence | you build it |

(These are the facts of LangChain's own pages in December 2026: [the server on your own machines](https://docs.langchain.com/langsmith/deploy-standalone-server),
[the cloud](https://docs.langchain.com/langsmith/deploy-to-cloud-overview) and [sign-in](https://docs.langchain.com/langsmith/set-up-custom-auth).
Such conditions change. So look there before you plan a release.)

Without the lock, never put this server on the open internet. Then the board's own website stands in front of it: the website
checks who the citizen is, knows which thread is theirs, and only it can reach the server, inside a private network.

An **image** is a packed copy of an app with everything it needs, ready to run on another machine. You can look at the recipe for
Harsh's image here:

```bash run
cd /workspace/21-server && langgraph dockerfile /tmp/Dockerfile > /dev/null && grep -E "^(FROM|COPY|ENV)" /tmp/Dockerfile
```

```text
FROM langchain/langgraph-api:3.11
COPY . /deps/outer-21-server/src
ENV LANGSERVE_GRAPHS='{"harsh": "/deps/outer-21-server/src/harsh/graph.py:graph"}'
```

It starts from LangChain's image, copies your folder into it, and tells the server where the graph is. To build it, you need Docker
and the internet, so do that on your own computer, in this folder: `langgraph build -t harsh`.
:::

:::step{type=predict title="Quick check"}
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
server, so try it on your own computer, with `langgraph.json`. With `LANGSMITH_TRACING` set to `false`, as here, the conversations
stay on your server.

**Background runs.** `client.runs.create(...)` starts a run and returns at once. `client.runs.join(thread_id, run_id)` waits for
it later. Long research runs (chapter 23) work this way.

**The loose end of `interrupt`.** It may stop a run after the model has asked for a tool, and before the tool has answered. Then the
thread holds a request without an answer. We built such a thread by hand. The next message failed, and every message after it would
fail too, because the model refuses such a list: `An assistant message with 'tool_calls' must be followed by tool messages
responding to each 'tool_call_id'`. The repair is a small node before `agent`. It takes the open request out of the thread, with the
`RemoveMessage` of chapter 8. With it, Harsh answered again:

```python
def drop_open_requests(state: MessagesState) -> dict:
    answered = {m.tool_call_id for m in state["messages"] if m.type == "tool"}
    left_open = [m for m in state["messages"] if m.type == "ai" and any(c["id"] not in answered for c in m.tool_calls)]
    return {"messages": [RemoveMessage(id=m.id) for m in left_open]}
```

**One graph for several towns.** A second town wants a greeting desk like Harsh's, with its own name and its own language. That needs
no second graph. The graph in `harsh/town.py` reads both from `runtime.context` (chapter 12), and `service.json` serves it under the
name `town`. On the server you can save such settings under a name of their own. That is called an **assistant**. Try it while the
server with `service.json` is running:

```bash run
cd /workspace/21-server && python - <<'EOF'
from langgraph_sdk import get_sync_client

client = get_sync_client(url="http://127.0.0.1:2024", headers={"Authorization": "Bearer token-of-98220"})
question = {"messages": [{"role": "user", "content": "There is no water since morning."}]}

def ask(desk):
    state = client.runs.wait(None, desk["assistant_id"], input=question)
    print(desk["name"], "| version", desk["version"], "|", state["messages"][-1]["content"])

ask(client.assistants.create("town", name="Ujjwal Nagar", context={"name": "Ujjwal Nagar", "language": "English"}))
desk = client.assistants.create("town", name="Devgaon", context={"name": "Devgaon", "language": "Hindi"})
ask(desk)
ask(client.assistants.update(desk["assistant_id"], context={"name": "Devgaon", "language": "Marathi"}))
EOF
```

```text
Ujjwal Nagar | version 1 | I’m sorry to hear that; which street are you on?
Devgaon | version 1 | आपकी गली का नाम क्या है?
Devgaon | version 2 | नमस्कार, कृपया आपला रस्ता सांगा.
```

A run names the assistant's id in the place of the graph's name. `update` does not overwrite the old settings, it adds version 2,
and `client.assistants.set_latest(id, version=1)` goes back to the first one. So a town changes its language without a new release of
the code. (`None` in the place of the thread means that this run keeps no thread.) Assistants exist only on the server. LangGraph
itself does not know them.
:::

:::step{type=recap}
You can now:

- lay out a LangGraph app with `langgraph.json` and a package;
- run it with `langgraph dev`, stop it, start it again, and read in its log why it refuses a graph;
- talk to it with the SDK: threads, runs and state;
- put a lock on it: who is asking, and which threads are theirs;
- choose what happens with a second message that comes too early;
- say what production asks for: Postgres, Redis and a licence for LangChain's server, or a server that you write.

**Stop the server now**, with **Ctrl+C** in its terminal. In chapter 24 you start another one on the same port. If this one is still
running then, the new one quietly takes another port. We tried it: `Port 2024 is already in use, using port 41177 instead.` Your
client would then talk to the old server.

Next, chapter 22: Deep Agents, for long tasks with files and helpers.

:::photo{src="/lesson-images/langgraph/lg-21-notes.webp" alt="Handwritten notes titled A local server, langgraph dev, threads and runs: langgraph.json says where the graph is, and langgraph dev serves it over HTTP and keeps the threads itself, so the graph must not bring its own checkpointer; langgraph.json, langgraph dev, threads.create, runs.wait, the answer as JSON; with its own checkpointer the server refused the graph; after a restart the thread was still there; it is kept in .langgraph_api; messages come back as dicts, so use the content key" ai="true"}
One page of notes for this chapter.
:::
:::
