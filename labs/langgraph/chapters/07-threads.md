:::step{type=story title="Any update?"}
Harsh now answers on WhatsApp. A citizen writes "No water in Tilak Nagar, lane 3, since yesterday morning." An hour
later the same phone writes "Any update?". To the graph of Part 1, that second message is a brand-new run: it has no
idea which street, which problem, or that this person wrote before. Every run starts empty and forgets everything when it
ends.

People do not talk like that, and a help desk cannot work like that. Harsh needs **memory per conversation**: each phone
number gets its own thread, and every message in a thread sees the ones before it. That memory must also survive a
restart, because the server that runs Harsh is restarted every night.

LangGraph does this with a **checkpointer**: after every step, it saves the whole state of the thread.

:::mission
Give Harsh a checkpointer and one thread per phone number, then keep the threads in a SQLite file so a conversation
survives a restart.
:::
:::

:::step{type=history title="Save points and sessions"}
:::before{title="Long jobs that started over"}
On early computers a job that ran for hours and stopped near the end, because of a power cut or a card jam, had to be
run again from the beginning.
:::

IBM's **OS/360** (announced in **1964**) offered **checkpoint/restart**: a long job could save its progress at
checkpoints and, after a failure, continue from the last one instead of from the start. The web met the same problem
from the other side. HTTP (**1991**) forgets each visitor between requests; in **1994** Lou Montulli at Netscape added
**cookies**, a small id the browser sends back, so a site could find that visitor's session. A LangGraph thread is
both ideas together: the `thread_id` is the cookie, and the checkpoints are the saved progress.

:::solved
**Conversations and jobs that remember.** A thread can be continued tomorrow, after a restart, on another server, as
long as you know its id.
:::

:::timeline
- **1964** OS/360: checkpoint and restart.
- **1991** HTTP: every request forgets the last.
- **1994** Cookies: an id that finds your session.
- **2024** LangGraph checkpointers and threads.
:::

An IBM System/360 Model 30, one of the machines OS/360 ran on. After a power cut, a job with checkpoints lost only the work since the last one, not the whole night's.

:::photo{src="/lesson-images/langgraph/s360.webp" alt="A large red IBM System/360 cabinet with a grey operator panel full of switches, dials and lamps, beside a desk" credit="ArnoldReinhold" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:IBM_System_360_model_30_profile.agr.jpg"}
An IBM System/360 Model 30 at the Computer History Museum.
:::
:::

:::step{type=concept title="A checkpointer and a thread id" file="07-threads/chat.py" line="23-37"}
Two changes turn a forgetful graph into one with memory. Here they are in the graph of the meter desk. Its state has one
key, `readings`, with a reducer that joins lists (chapter 2):

```python
app = graph.compile(checkpointer=InMemorySaver())       # 1. save the state after every step
house_12 = {"configurable": {"thread_id": "house-12"}}  # 2. say which thread a run belongs to
house_14 = {"configurable": {"thread_id": "house-14"}}

print(app.invoke({"readings": [410]}, house_12))        # the config is the second argument of invoke
print(app.invoke({"readings": [455]}, house_12))
print(app.invoke({"readings": [90]}, house_14))
```

Three runs, two threads. This was printed:

```text
{'readings': [410]}
{'readings': [410, 455]}
{'readings': [90]}
```

The second run found the first reading, because it named the same thread. House 14 started empty.

With a checkpointer, `invoke` first **loads** the thread's last saved state, applies your input to it with the reducers,
runs the graph, and saves after every step. Harsh's chat uses `MessagesState`, a ready-made state from LangGraph with one
key, `messages`. Its reducer, `add_messages`, appends each new message.

| Checkpointer | Where it saves | Use it for |
|---|---|---|
| `InMemorySaver` | the process's memory | tests and notebooks: gone when the process ends |
| `SqliteSaver` | a SQLite file | one server, small apps, this course |
| `PostgresSaver` | a Postgres database | production, many servers sharing threads |

`app.get_state(config)` shows a thread's saved state at any time, without running anything.

(LangGraph 1.3.6 also accepts the short form `{"thread_id": "98220"}` without `configurable`: we tried it, and it
saved to the same thread. This course writes the full form, which every version understands.)

:::diagram{name="lg-threads"}
The three real runs of this chapter: each process loads its thread from the file and saves it back.
:::
:::

:::step{type=task task=thread_memory title="Your turn: one thread per phone" file="07-threads/chat.py" line="23-37"}
**The goal:** two messages from the same phone belong together, and another phone has a chat of its own.

There are two places to work in, and each needs one change:

- `build_graph(checkpointer)` gets a checkpointer, but the compiled graph does not use it yet. (Use the one it gets, not a new
  `InMemorySaver()`: from the next task on, the chats go into a file.)
- `ask(app, phone, text)` runs the graph without saying whose message it is. Use the phone number itself as the id of
  the thread.

**It works when** the second message from phone 98220 reaches the model together with the first one, and a message from
phone 70300 reaches it alone.

The usual slip: a config that is built but never passed to `invoke`. We tried it: a graph with a checkpointer refuses to
run without a thread, `ValueError: Checkpointer requires one or more of the following 'configurable' keys: thread_id,
checkpoint_ns, checkpoint_id`.

`main.py` also needs the next task. Until then, try your two changes with a checkpointer that keeps everything in memory:

```bash run
cd /workspace/07-threads && python - <<'EOF'
from langgraph.checkpoint.memory import InMemorySaver

from chat import ask, build_graph

app = build_graph(InMemorySaver())
print("98220:", ask(app, "98220", "My name is Meena Joshi. The tap in my kitchen is dry."))
print("98220:", ask(app, "98220", "What is my name?"))
print("70300:", ask(app, "70300", "What is my name?"))
EOF
```

This is one of our runs. Harsh's words differ a little each time:

```text
98220: Hello Meena Joshi, I’m sorry your kitchen tap is dry. A crew will be assigned, and you’ll receive an SMS.
98220: Your name is Meena Joshi.
70300: You haven’t told me your name in this chat.
```

Phone 98220 is remembered, and phone 70300 learns nothing about it.

Press **Check**.
:::

:::step{type=concept title="Memory on disk" file="07-threads/chat.py" line="40-43"}
`InMemorySaver` forgets everything when the process ends, which is exactly what happens every time you run
`python main.py`. A `SqliteSaver` keeps the checkpoints in a file. In a short script you can open it like this:

```python
with SqliteSaver.from_conn_string("meters.db") as saver:    # opens the file, and closes it after the block
    app = graph.compile(checkpointer=saver)
    print(app.invoke({"readings": [470]}, house_12))
```

We ran this script twice. Each run was a new process, and still the second one found the reading of the first:

```text
{'readings': [470]}
{'readings': [470, 470]}
```

The file holds every checkpoint of every thread. The next process that opens it finds them all.

`with` closes the file at the end of its block. A function that must hand back a saver which stays open cannot use that
form. It builds the saver from its two parts instead: a connection, which Python's `sqlite3.connect(file)` opens, and
`SqliteSaver(connection)` around it.

The connection needs one setting. LangGraph uses it from its worker threads, and Python's `sqlite3` normally allows only
the thread that opened it. The argument `check_same_thread=False` of `sqlite3.connect` switches that rule off. Without it, the
first run stopped with `ProgrammingError: SQLite objects created in a thread can only be used in that same thread`. (These
are the threads of a program, which run side by side. They have nothing to do with LangGraph's threads, which are
conversations.)
:::

:::step{type=task task=sqlite_saver title="Your turn: a chat that survives a restart" file="07-threads/chat.py" line="40-43"}
**The goal:** the conversations are kept in a file, so they are still there when the program starts again.

Finish `open_saver(path)`. It returns a `SqliteSaver` that keeps its checkpoints in the file `path` and stays open.
`sqlite3` and `SqliteSaver` are already imported.

The usual slip: leaving out the setting for the worker threads. The step above shows the error.

Send the first message:

```bash run
cd /workspace/07-threads && python main.py 98220 "No water in Tilak Nagar, lane 3, since yesterday morning."
```

The last line should be `(2 messages saved in thread 98220)`: yours and Harsh's answer. The folder also has a new file,
`harsh.db`.

Press **Check**.
:::

:::step{type=try title="Three processes, two threads, and a promise to a stranger"}
Each command is a separate process, like three WhatsApp messages arriving hours apart. The first command also deletes the
file from before, so that every thread starts empty. (Harsh's words differ a little from run to run. The numbers of
messages do not.)

```bash run
cd /workspace/07-threads && rm -f harsh.db
python main.py 98220 "No water in Tilak Nagar, lane 3, since yesterday morning."
```

```text
Harsh: Sorry for the trouble. A crew will be assigned to check the supply in Tilak Nagar, lane 3, and you’ll receive an SMS.
(2 messages saved in thread 98220)
```

```bash run
python main.py 98220 "Any update? Also, the little water that came at night was brown."
```

```text
Harsh: Sorry, the water was brown when it briefly returned in Tilak Nagar, lane 3. A crew will be assigned to check the supply and water quality, and you’ll receive an SMS.
(4 messages saved in thread 98220)
```

```bash run
python main.py 70300 "Any update?"
```

```text
Harsh: A crew will be assigned to your complaint, and you’ll receive an SMS update.
(2 messages saved in thread 70300)
```

The memory works. The second message never said "Tilak Nagar, lane 3", yet the answer used it: the checkpointer loaded
the thread from `harsh.db`, and the state grew from 2 to 4 messages. The other phone, 70300, got its own empty thread.

Now read the answers as the board would.

**The third one is a promise to a stranger.** Phone 70300 has reported nothing. There is no complaint, no street, no name.
Harsh still says "A crew will be assigned to your complaint". We sent this message ten times, each time to an empty
thread, and Harsh promised a crew ten times. In three of the ten it also asked for the complaint number. The reason is in
`SYSTEM`: "say a crew will be assigned and an SMS will follow". That is an instruction for everybody, so the model says it
to everybody.

**The second one is polite and changes nothing.** Brown water is urgent (chapter 1): people may drink it. The model repeats
the words "water quality", but no crew hears of it, and it does not tell the citizen to stop drinking the water.

Memory gives the model the conversation. It does not give it the facts, and it does not start any work. Parts 3 and 4
connect Harsh to the real ticket system with tools, and route dirty water in code, as in Part 1.
:::

:::step{type=predict title="Guess first"}
:::question
You run `python main.py 98220 "..."` again, but `build_graph` now uses `InMemorySaver()` instead of the SQLite saver.
How many messages are saved in thread 98220 afterwards?
:::
- [ ] 6, because the four from before are still in harsh.db
- [x] 2, because the new process starts with an empty memory
- [ ] 0, because an in-memory saver does not keep any messages
:::explain
We tried it: 2 messages. `InMemorySaver` lives as long as the process. Each `python main.py` is a new process.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does LangGraph do first when you invoke a graph that has a checkpointer, with a thread id it has seen before?
:::
- [ ] Starts from an empty state and adds the old messages at the end
- [ ] Runs every earlier message of the thread again, one by one
- [x] Loads the thread's last saved state, then applies the input
:::explain
The input is merged into the saved state by the reducers, here appended to the messages.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Phone 70300 had reported nothing. Why did Harsh still promise it a crew?
:::
- [x] Its instruction says so, and nothing looks for a complaint
- [ ] The checkpointer mixed up the threads of the two phones
- [ ] The newest thread was loaded, and that was the one of 98220
:::explain
The model has the chat and its instruction, and nothing else. No code asks whether there is a complaint at all. Memory
stores what was said, not what is true. Facts come from tools and code.
:::
:::

:::step{type=deep-dive title="Go deeper: threads in production"}
**Choosing thread ids.** One thread per conversation is the usual choice: per phone number for a chat, per ticket for a
job, per user and session for an app. A thread id is a lookup key; anyone who knows it can continue the thread, so treat
it like a session id.

**Postgres.** `PostgresSaver` (package `langgraph-checkpoint-postgres`) stores the same checkpoints in Postgres, so
several servers can serve the same threads. Call `saver.setup()` once to create its tables.

**Size and cost.** A checkpoint is saved after every step, and a chat thread grows with every message. The next chapter
keeps long threads small and cheap.
:::

:::step{type=recap}
You can now:

- explain why a graph without a checkpointer forgets everything between runs;
- give a graph memory with a checkpointer and a `thread_id`;
- keep threads on disk with `SqliteSaver`, so they survive a restart;
- tell memory (what was said) apart from facts (what is true).

Next, chapter 8: long chats, trimmed and summarised.

:::photo{src="/lesson-images/langgraph/lg-07-notes.webp" alt="Handwritten notes titled Checkpointers and threads, memory per conversation: a checkpointer saves the state after every step, and a thread_id says which conversation a run belongs to, the same id continues it and a new id starts empty; a message from 98220, load thread 98220, run the graph, save after every step, harsh.db keeps it; the second process saw 2 messages become 4; InMemorySaver in a new process went back to 2; without check_same_thread False, ProgrammingError; the model invented that a crew is still working" ai="true"}
One page of notes for this chapter. Its last line, about a crew that is still working, comes from a run with an earlier model.
:::
:::
