:::step{type=story title="What did I just tell you?"}
Ravi writes: "Hello, I am Ravi. I grow onions and have 40 crates to store." Then: "How much will storing them cost for
15 days?" Any person at the co-op's counter would answer. Navin, as built so far, cannot: every `invoke` starts from
nothing. "Them" refers to a message Navin no longer has.

A model has no memory of its own. Each request is complete in itself (chapter 5): whatever the model should know about
the conversation must be sent again, every time. **Short-term memory** means that the application keeps the conversation
and sends it along. In LangChain a **checkpointer** saves the agent's state after every step, and a **thread id** says
which conversation a message belongs to.

:::mission
Give Navin a checkpointer so that it remembers a conversation, then give every member their own thread, so that
conversations never mix.
:::
:::

:::step{type=history title="The web learns to remember"}
:::before{title="Every request a stranger"}
HTTP, the protocol of chapter 5, was designed in **1991** to be **stateless**: each request stands alone, and the server
forgets you as soon as it has answered. Fine for documents; useless for a shopping basket.
:::

In **1994** Lou Montulli at Netscape invented the **cookie**: a small id the server gives the browser, which sends it
back with every request, so the server can find "this visitor's" data again. A chat model has the same problem and the
same solution: the model is stateless, the application keeps the conversation, and an id (a session, a **thread**)
says whose conversation it is. When ChatGPT added a memory feature in **2024**, OpenAI described it as saved memories that the app brings into later
chats: kept by the application, not learned by the model.

:::solved
**State outside the model.** The model stays simple and stateless; the app decides what to remember, for whom, and
for how long.
:::

:::timeline
- **1991** HTTP: stateless by design.
- **1994** The cookie.
- **2024** Memory features in chat apps, kept outside the model.
:::
:::

:::step{type=concept title="Checkpointers and threads" file="15-memory/bus_memory.py" line="8-19"}
`bus_memory.py` is a small program that is already finished. It asks chapter 11's bus helper two questions, and the second
one only makes sense if the first is remembered. It does that twice: with an agent that has no checkpointer, and with one
that has. Run it:

```bash run
cd /workspace/15-memory && python bus_memory.py
```

A real run (your words will differ):

```text
Without a checkpointer:
  > I am Meera. I wait for the bus in Pimpalgaon.
    Meera, catch the bus from Pimpalgaon to get to the market.
    (messages in the result: 2)
  > Where do I wait?
    Wait at the bus stop listed on your trip ticket.
    (messages in the result: 2)
With a checkpointer:
  > I am Meera. I wait for the bus in Pimpalgaon.
    Meera, wait at the bus stop in Pimpalgaon for the bus to the market.
    (messages in the result: 2)
  > Where do I wait?
    Wait at the bus stop in Pimpalgaon.
    (messages in the result: 4)
```

Without a checkpointer the second `invoke` knows nothing of the first, so the model can only guess. With one, it knows the
answer, and the result holds four messages instead of two. The lines that make the difference:

```python
agent = create_agent("openai:ai-chat", tools=[], system_prompt=PROMPT, checkpointer=InMemorySaver())
agent.invoke({"messages": [{"role": "user", "content": text}]},     # the new message
             {"configurable": {"thread_id": "meera"}})              # the config: settings for this one run
```

After every step of a run (each model call, each round of tools) the **checkpointer** saves the agent's state, its list
of messages, under the thread id. The next `invoke` with the same thread id starts from that saved state and adds the new
message to it, so the model receives the whole conversation. The **config** is the second argument of `invoke`: a
dictionary with settings for this one run. Its part `configurable` holds the thread id, and any text can be one.

An agent with a checkpointer needs a thread id in every run. Without it, `invoke` stops with `ValueError: Checkpointer
requires one or more of the following 'configurable' keys: thread_id, checkpoint_ns, checkpoint_id`.

There are several checkpointers. They differ in the place where they keep the state:

| Checkpointer | Keeps the state in | Use it for |
|---|---|---|
| `InMemorySaver` | the memory of the Python program | learning and tests: everything is gone when the program ends |
| `SqliteSaver` | a SQLite file | a small app on one computer; it survives a restart |
| `PostgresSaver` | a PostgreSQL database | production: many servers can share it, and it survives restarts |

A thread grows with every message, and the whole thread is paid for again on every call. You will see that at the end of
this chapter. Chapter 22 adds summarising, so that long conversations stay affordable.
:::

:::step{type=task task=memory_agent title="Your turn: an agent that remembers" file="15-memory/memory.py" line="10-12"}
`memory_agent()` gives back nothing yet. Make it build Navin and return it. It is the Navin of chapter 11, with the same
model, the same two tools and the same `SYSTEM` text, and one thing more: it remembers the conversation of a thread.

| On one thread | What the second request must hold |
|---|---|
| "I am Ravi", then "Who am I?" | both messages, with Navin's first answer between them |

Two usual slips. `InMemorySaver` without its round brackets is only the kind of saver, not a saver that can keep
something, and `create_agent` stops with `TypeError: Invalid checkpointer provided`. And an agent that is built but not
returned is thrown away.

See it work before you press Check. This line says two things to your agent, on one thread:

```bash run
cd /workspace/15-memory && python -c 'from memory import memory_agent; navin = memory_agent(); thread = {"configurable": {"thread_id": "test"}}; [print(navin.invoke({"messages": [{"role": "user", "content": text}]}, thread)["messages"][-1].content) for text in ("I am Ravi. I grow onions.", "What do I grow?")]'
```

```text
Nice to meet you, Ravi. How can I help with your onion crop today?
You grow onions.
```

If it stops with `'NoneType' object has no attribute 'invoke'`, your function still gives back nothing.

Press **Check**.
:::

:::step{type=concept title="One thread per member" file="15-memory/memory.py" line="15-17"}
The thread id decides **whose** conversation goes on. In `bus_memory.py` it was the fixed word `"meera"`, because only
Meera was talking. Navin talks to many members, so the id has to change with the member. The member's own id fits well:

:::trace{title="Four messages, two threads"}
| Message | thread_id | What the model receives |
|---|---|---|
| I am Ravi, 40 crates of onions | M-104 | that message |
| How much for 15 days? | M-104 | everything so far on this thread, then this question |
| How much for 15 days? | M-221 | only this question: Asha's thread is new |
| What is my name? | M-104 | all of Ravi's conversation so far, then this question |
:::

"Everything so far" is more than the words Ravi and Navin wrote. The model's tool calls and the results of the tools are
messages too, so they are saved and sent as well.

A real app often uses one thread per conversation instead, so that a member can start a new chat, and keeps the member id
in the context (chapter 12). Two rules hold either way. Two people never share a thread. And the thread id comes from your
app, which knows who has logged in, never from the text a member types: whoever can choose the id can read the
conversation.

:::diagram{name="lc-memory-threads"}
The program at the end of this chapter as two saved threads: Ravi's holds his whole conversation, Asha's starts empty. (The
words are from an earlier run. Yours will differ.)
:::
:::

:::step{type=task task=thread_per_member title="Your turn: one thread per member" file="15-memory/memory.py" line="15-17"}
`ask(agent, member_id, text)` gives back an empty text and never asks the agent. Make it send the member's text to the
agent it was given, in that member's own conversation, and return the text of Navin's answer.

| Call | What happens |
|---|---|
| `ask(agent, "M-104", "I am Ravi")` | a new thread for Ravi |
| `ask(agent, "M-221", "Who am I?")` | a new thread for Asha: the model gets only her message |
| `ask(agent, "M-104", "And my name?")` | Ravi's thread goes on: the model gets his first message too |

Run the agent once for each message. A second run would cost money again, and the message would stand in the thread twice.

The usual slip: a fixed word as the thread id, as in the bus example. Then Asha sees Ravi's crates.

See it work before you press Check. `main.py` calls your function four times:

```bash run
cd /workspace/15-memory && python main.py
```

Press **Check**.
:::

:::step{type=try title="Ravi is remembered; Asha starts fresh"}
A real run (your words will differ):

```text
$ python main.py
[M-104] > Hello, I am Ravi. I grow onions and have 40 crates to store.
Hello, Ravi! Storing 40 crates costs ₹80 per day. How many days would you like to store them?

[M-104] > How much will storing them cost for 15 days?
Storing 40 crates for 15 days will cost ₹1,200.

[M-221] > How much will storing them cost for 15 days?
For 15 days, storage costs ₹30 per crate. How many crates do you have?

[M-104] > What is my name?
Your name is Ravi.
```

Ravi's second message says "them". Navin knew that this means 40 crates, called `storage_cost(40, 15)` and got 1,200, which
is 40 × 15 × 2. Asha wrote **exactly the same words**, and Navin had to ask her how many crates: there is no Ravi in her
thread. And two questions later, Ravi's thread still knew his name.

The same question got two different, correct answers, because the memory was different, not the model.

Now look at the price of remembering. The gateway lists your last calls:

```bash run
lab requests
```

These are the last lines of our list, seven calls for the four messages:

```text
time (UTC)           model           kind           in    out     ms     cost $  status
2026-12-23 22:44:02  ai-chat         chat          253     22    998   0.000036  ok
2026-12-23 22:44:04  ai-chat         chat          287     28   1206   0.000043  ok
2026-12-23 22:44:05  ai-chat         chat          333     22   1538   0.000044  ok
2026-12-23 22:44:07  ai-chat         chat          368     19   1595   0.000046  ok
2026-12-23 22:44:08  ai-chat         chat          247     22   1283   0.000036  ok
2026-12-23 22:44:10  ai-chat         chat          281     22   1444   0.000039  ok
2026-12-23 22:44:12  ai-chat         chat          399      8   1678   0.000044  ok
```

Look at the column `in`, the input tokens. The first two lines are Ravi's first message: the model asked for a tool, then it
answered. The next two are his second message, then two for Asha. The last line is "What is my name?". (Your list can be a line
longer. Sometimes Navin looks up the onion rate for Ravi too, and that is one more call.)

In Ravi's thread every request is larger than the one before: 253, 287, 333, 368, 399. His last question was the shortest
of all, and it made the largest request, because the whole conversation went with it. Asha's requests are small again: her
thread is new.
:::

:::step{type=predict title="Guess first"}
:::question
The server restarts between Ravi's first and his second message. Navin uses an `InMemorySaver`. What happens?
:::
- [ ] Nothing changes: the saver wrote the conversation to a file as the server stopped
- [ ] Navin still knows his name, but no longer the number of crates
- [x] His conversation is gone, and Navin has to ask how many crates
:::explain
`InMemorySaver` keeps everything in the memory of the Python program, and that ends with the program. After the restart
the same thread id starts an empty thread. A real app uses a checkpointer with a database (SQLite, Postgres).
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does Navin's memory of Ravi live?
:::
- [x] In the checkpointer, under Ravi's thread id
- [ ] In the model, which learned his name from his first message
- [ ] In the system prompt, which the agent rewrites after each message
:::explain
The model is the same before and after the conversation: it learns nothing from it. The application saves the messages
and sends them again each time.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the tenth message of a conversation cost more than the first?
:::
- [ ] The price of a token rises as a conversation gets longer
- [x] The whole conversation so far is sent again, as input tokens
- [ ] The checkpointer charges for every message that it keeps
:::explain
The price of a token stays the same, but there are more of them in every request. A window (chapter 2) or summaries
(chapter 22) keep it in check.
:::
:::

:::step{type=deep-dive title="Go deeper: memory in production"}
**Checkpointers with a database.** `PostgresSaver` comes in a package of its own, `langgraph-checkpoint-postgres`, and
`SqliteSaver` in `langgraph-checkpoint-sqlite`. The agent's code stays the same; only the object you give as
`checkpointer` changes.

**Looking inside.** `agent.get_state({"configurable": {"thread_id": "M-104"}}).values["messages"]` gives you the saved
messages of a thread. That is useful when a member asks "why did Navin say that?".

**More than messages.** The checkpointer saves the agent's whole state after every step. That is what makes it possible to
pause for a person's approval and go on later (chapter 25).

**Long-term memory.** A thread is one conversation. Facts that should outlive it ("Ravi grows onions on 3 acres") go
into a **store** that all threads can read (chapter 27).
:::

:::step{type=recap}
You can now:

- explain why a model is stateless and where the memory of a conversation lives;
- add a checkpointer to an agent;
- keep one thread per member, so conversations never mix;
- choose a checkpointer for learning and for production.

Next, chapter 16: streaming an agent, its steps and its answer, as they happen.

:::photo{src="/lesson-images/langchain/lc-15-notes.webp" alt="Handwritten notes about memory: A model is stateless: it remembers nothing between calls. The app keeps the conversation and sends it again each time. A checkpointer saves the state after every step. A thread id says whose conversation continues. Give every member their own thread. Every saved message is paid for again on every call." ai="true"}
One page of notes for this chapter.
:::
:::
