:::step{type=story title="Harsh, complete"}
Harsh started in chapter 1 as two nodes and a list of words. Since then he has learned to remember, to use tools, to look
things up, to wait for a person, and to run as a server. But each of these skills lives in a folder of its own. In this last
chapter they come together in one desk.

A message is read once, by a node named **intake**. Then the right part of the desk takes over:

- a question about a complaint goes to the **status agent**, which looks up tickets with its tools (chapter 13);
- a question about charges or rules goes to the **rules agent**, which searches the rulebook (chapter 15);
- a report of something broken goes to **repair**. Anything over Rs 50,000 waits there for the executive engineer
  (chapter 10), and now her answer arrives over HTTP;
- everything else gets a polite answer, and a person reads the message.

Both agents are finished graphs, used as nodes (chapter 16). The server keeps every thread (chapter 21).

:::mission
Send each message to its part of the desk, and let the engineer approve a waiting repair through the server. Then read the
whole conversation as the people on Station Road would.
:::
:::

:::step{type=history title="The call that had to wait in line"}
:::before{title="First come, first served"}
Before 1937, a Londoner who called the fire brigade by telephone rang the operator first, and waited until somebody answered.
The call stood in the same line as every other call.
:::

In **November 1935** a doctor's house in London was on fire. A neighbour rang the operator, and was kept waiting in the queue.
The fire engines were at the house before anybody had answered the call. Five women died in that fire.

On **30 June 1937** London got a number that the telephone exchange could tell from all others: **999**. It made red lights
flash and hooters sound. If no operator was free, one of them broke off an ordinary call to take the urgent one. In **1968**
the first **911** call of the United States was made in Haleyville, a small town in Alabama. And in **1991** the countries of
the European Community agreed on one number for all of them, **112**.

:::solved
**Urgent calls go first, and a rule sees to it.** Nobody has to think about it in the middle of the night. It is built into the
exchange.
:::

:::timeline
- **1935** A call about a fire waits for the operator.
- **1937** 999 in London: urgent calls go first.
- **1968** The first 911 call, in Haleyville, Alabama.
- **1991** 112 for the whole European Community.
:::

Your desk has a line too. Keep this story in mind: at the end of the chapter you will see who waits in it.
:::

:::step{type=concept title="The desk graph" file="24-capstone/harsh/graph.py" line="60-71"}
```python
graph.add_edge(START, "intake")
graph.add_conditional_edges("intake", route_intent, ["status", "rules", "repair", "other"])
```

| Node | What it is | From chapter |
|---|---|---|
| `intake` | one model call that fills in a form: `Intent(kind, problem, street)` | 4 |
| `status` | an agent with the ticket tools | 13, 16 |
| `rules` | an agent with the search in the rulebook | 15, 16 |
| `repair` | plain Python: a table of costs, `interrupt` over Rs 50,000, then a booking | 6, 10 |
| `other` | a fixed answer: a person will read the message | 14 |

The state, `Desk`, is `MessagesState` with two more keys, `intent` and `approved`. The two agents share `messages` with the
desk. So they see the whole conversation, and their answers become part of it.

`intake` stores the form as a dictionary under `intent`. What happens next is decided in Python, by a small router. Here is one
of the same kind, from the desk that sorts the board's letters:

```python
def next_desk(state):
    topic = state["letter"]["topic"]
    if topic in ("bill", "connection"):
        return topic
    return "person"

for topic in ["bill", "connection", "wedding"]:
    print(topic, "->", next_desk({"letter": {"topic": topic}}))
```

```text
bill -> bill
connection -> connection
wedding -> person
```

A topic with a desk of the same name goes there. Everything else goes to a person.

The last line of the function looks like a detail, and it is the safety net. Can a word that the router does not know come out
of `intake` at all? Not today. `kind` is a `Literal` with four words. We let a stand-in for the model answer with a fifth one,
`complaint`, and the run ended inside `intake`, before the router was asked:

```text
ValidationError: 1 validation error for Intent
kind
  Input should be 'status', 'rules', 'repair' or 'other' [type=literal_error, input_value='complaint', input_type=str]
```

But one day somebody adds a fifth kind to `Intent` and forgets the router. With the last line, such a message reaches a person.
Without it, the run ends with `KeyError: None`.

One thing is missing in the form on purpose: the cost. It comes from the table `REPAIR_COST`. For a problem that is not in the
table, `repair` books nothing and passes the message on to a person.
:::

:::step{type=task task=route_intent title="Your turn: every message to its place" file="24-capstone/harsh/graph.py" line="35-38"}
**The goal:** each kind of message reaches its own part of the desk, and what the desk does not know reaches a person.

Finish `route_intent(state)`. The form that `intake` has filled in is the dictionary `state["intent"]`:

| `kind` in the form | Next node |
|---|---|
| `status` | `status` |
| `rules` | `rules` |
| `repair` | `repair` |
| any other word | `other` |

The usual slip is `state["intent"].kind`. The form was stored with `model_dump()`, so it is a dictionary now. We tried it:
`AttributeError: 'dict' object has no attribute 'kind'`.

Try your router on five messages. `intake` reads each one with the model, and your function decides. These are five short calls,
about 1,000 tokens in all:

```bash run
cd /workspace/24-capstone && python - <<'PY'
from harsh.graph import intake, route_intent

for text in ["Any update on T-4471?", "Who repairs the tank on our roof?",
             "The meter in front of my house is cracked and leaks.",
             "The main on Station Road has burst, water is flooding the road!", "Thank you, you were very kind!"]:
    state = intake({"messages": [("user", text)]})
    print(route_intent(state), "<-", state["intent"], "|", text)
PY
```

You should see:

```text
status <- {'kind': 'status', 'problem': 'none', 'street': ''} | Any update on T-4471?
rules <- {'kind': 'rules', 'problem': 'none', 'street': ''} | Who repairs the tank on our roof?
repair <- {'kind': 'repair', 'problem': 'meter', 'street': ''} | The meter in front of my house is cracked and leaks.
repair <- {'kind': 'repair', 'problem': 'main_burst', 'street': 'Station Road'} | The main on Station Road has burst, water is flooding the road!
other <- {'kind': 'other', 'problem': 'none', 'street': ''} | Thank you, you were very kind!
```

If every line begins with `other`, your function still gives the same answer to all of them.

Press **Check**.
:::

:::step{type=concept title="The engineer's answer, over HTTP" file="24-capstone/client.py" line="7-18"}
In chapter 10 you answered a waiting run with `Command(resume=...)`. There the graph and the answer lived in the same program. Now
the graph runs inside the server, and the engineer's app is another program on another computer. All it has is the address of the
server and the id of the thread.

Here is the same situation in the board's store for spare parts. Its graph, named `parts`, has one node, `order`, which stops to
ask whether it may order:

```python
state = client.runs.wait(thread, "parts", input={"count": 3})
print(state["__interrupt__"][0]["value"], client.threads.get_state(thread)["next"])

state = client.runs.wait(thread, "parts", command={"resume": "yes"})
print(state["result"], client.threads.get_state(thread)["next"])
```

```text
Order 3 valves? ['order']
ordered []
```

Three things to see here:

- **A run that waits comes back too.** `runs.wait` returns, and the state has the key `__interrupt__` with the question.
- **`next` tells whether something waits.** It lists the nodes that come next on this thread. A waiting run has its node there. An
  empty list means that nothing is waiting.
- **The answer is not an input.** It travels as `command`, a dictionary with the key `resume`. Its value is what `interrupt` gives
  back inside the node. Here it is one word, `yes`. It can be a dictionary as well.

The server finds the waiting run by its thread. It runs the node again from its first line, this time with the answer, and gives you
the state at the end.
:::

:::step{type=try title="Start the desk"}
The client needs a running server. Open a **second terminal** with the **+** next to the Terminal tab, and start the desk there:

```bash run
cd /workspace/24-capstone && langgraph dev --no-browser --port 2024
```

Is the server of chapter 21 still running in another terminal? Then stop it first, with **Ctrl+C** in that terminal. Otherwise the new
one writes `Port 2024 is already in use, using port ... instead.` into its log, and your client talks to the old one.

It is ready when the log says `Application started up in ...`. Ask it from your first terminal:

```bash run
curl -sS --retry 15 --retry-connrefused --retry-delay 1 localhost:2024/ok
```

```text
{"ok":true,"services":{"database":"skipped","core_api":"healthy"}}
```

Leave it running until the end of the chapter. Whenever you save a Python file, it starts again by itself with your new code. The next
call then takes a few seconds longer. If it has stopped, start it again with the same command. It still knows its threads, because they
are kept in the folder `.langgraph_api`.
:::

:::step{type=task task=approve_over_api title="Your turn: the engineer's answer over HTTP" file="24-capstone/client.py" line="14-18"}
**The goal:** the engineer's decision reaches the repair that waits for it, her yes as well as her no.

Finish `decide(client, thread_id, approve, note)`:

- it answers the question that waits on this thread. The graph is `harsh`;
- the answer has two parts, `approve` and `note`. Under these names `repair` looks for them, right after `interrupt` in
  `harsh/graph.py`;
- it returns the state that comes back.

| The engineer says | The citizen reads |
|---|---|
| yes | `A crew is booked for the main burst at Station Road: Thursday, 9:00 to 12:00.` |
| no, with the note `no budget` | `The engineer could not approve this repair yet (no budget). A person will call you.` |

The usual slip is `input=` instead of `command=`. We tried it on the server. There was no error, and the repair still waited: `next` was
still `['repair']`.

With the server running, play the whole conversation. It takes about 3,000 tokens:

```bash run
cd /workspace/24-capstone && python client.py
```

At the end you should see `[engineer] approve, note: before the evening rush`, and then a crew that is booked. The line
`(nothing came back)` means that `decide` is not finished yet. `'NoneType' object has no attribute 'get'` means that it returns nothing.

Press **Check**. It starts a server of its own on your folder, and lets the engineer say yes once and no once.
:::

:::step{type=try title="One conversation, the whole desk"}
Compare your run with one of ours:

```text
> Any update on my complaints? My number is 98220.
  Harsh: Your no-water complaint, T-4471, has East zone crew 2 assigned, with a visit scheduled Wednesday 8:00 to 11:00. Your dirty-water complaint, T-4475, has had a water sample taken, the lab result is expected by Wednesday 18:00.
> Do we have to pay for the tanker? Water has been off since Monday because of the burst.
  Harsh: If the burst is a board fault and water has been off for more than 24 hours, the Board sends a tanker free of charge. Ask the desk before 2 pm for a tanker the same evening.
> The main on Station Road has burst, water is flooding the road!
  (waiting for the engineer: main_burst at Station Road, Rs 65,000)
> Any news?
  Harsh: Your report is with the engineer. We write to you as soon as she has decided.
[engineer] approve, note: before the evening rush
  Harsh: A crew is booked for the main burst at Station Road: Thursday, 9:00 to 12:00.
```

One thread, and four messages that took four different ways:

1. The first answer comes from the tickets: both complaints, with the right crew and the right times.
2. The second one comes from the rulebook, with its conditions. Harsh does not promise a free tanker. He says when it is free.
3. The third message stopped the run, and the question went to the engineer.
4. The fourth got its answer without any model. We come back to that in a moment.

Now read the end once more, as the people on Station Road would. Water is flooding their road. The desk waits for a signature. Then it
books a crew, for **Thursday**. The engineer had even written "before the evening rush". Nobody read it: `repair` shows her note only
when she says no.

Every line of code did what it was told. But the graph asks what a repair **costs**, and never how **urgent** it is. You have met this gap
before: in chapter 6 the brown water was scheduled "for tomorrow", for the same reason. The graphs of this course did what was written
in them. The important question was always what we had written.

:::diagram{name="lg-capstone"}
Three of the messages and the engineer's answer, each with its way. "Any news?" is missing here, because no part of the desk was asked.
:::
:::

:::step{type=predict title="Guess first"}
:::question
A repair waits for the engineer. The citizen's next message starts a new run on the same thread. What happens to the question that was
waiting?
:::
- [x] It is gone, and her answer finds nothing to continue
- [ ] It stays, because the server keeps the two runs of a thread apart
- [ ] It stays, and the new message has to wait until she has decided
:::explain
We tried it, and in the next step you can see it yourself. An input means a new run from the beginning, and it takes the place of the one
that was waiting.
:::
:::

:::step{type=try title="A pause is not a lock" file="24-capstone/client.py" line="7-11"}
"Any news?" got a fixed answer, and no part of the desk was asked. That is the work of the `if` in `say`. Before it sends a message, it
looks at `next`. If something waits there, it starts no run.

What would happen without it? The program below sends the same question straight to the server, past `say`. Then it lets the engineer
say yes:

```bash run
cd /workspace/24-capstone && python - <<'PY'
from client import decide, get_sync_client, say, show

client = get_sync_client(url="http://127.0.0.1:2024")
thread = client.threads.create()["thread_id"]
show(say(client, thread, "The main on Station Road has burst, water is flooding the road!"))
print("waiting at:", client.threads.get_state(thread)["next"])

news = {"messages": [{"role": "user", "content": "Any news?"}]}
show(client.runs.wait(thread, "harsh", input=news))  # past the if in say
print("waiting at:", client.threads.get_state(thread)["next"])

print("[engineer] approve")
show(decide(client, thread, True))
PY
```

```text
  (waiting for the engineer: main_burst at Station Road, Rs 65,000)
waiting at: ['repair']
  Harsh: I can’t find an open ticket without your phone number. Please share the phone number used to report the burst main, and I’ll check for updates.
waiting at: []
[engineer] approve
  Harsh: I can’t find an open ticket without your phone number. Please share the phone number used to report the burst main, and I’ll check for updates.
```

Read it slowly. Before the question the thread waited at `repair`. After it, `next` is empty: the new run took the place of the old one,
and the repair is forgotten. The engineer says yes, and there is **no error**. She gets the last state of the thread, and believes that a
crew is on its way. No crew was booked.

A pause is not a lock. Any new input takes its place. So look at `next` twice:

- before you send a citizen's message, as `say` does;
- before you send the decision, as the last lines of `client.py` do. If nothing waits any more, tell the engineer.

The words of the citizen need not be lost, either. `client.threads.update_state(thread, news)` writes a message into the thread without
starting a run. We tried it on a waiting thread: `next` was still `['repair']`, and the later yes booked the crew.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does the Rs 65,000 come from?
:::
- [ ] The model estimated it from the words of the citizen's message
- [x] From `REPAIR_COST`, a table in Python
- [ ] The engineer typed it into her app before she said yes
:::explain
Money and promises stay in code. The model only says which problem it is, `main_burst`, and Python looks up the price. If a price is wrong,
one line in the table corrects it for everybody.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What has to change, so that a flooded road gets a crew today?
:::
- [ ] A larger model in `intake`, which understands how bad a burst main is
- [ ] A sentence about emergencies in the instructions of the rules agent
- [x] A rule in the graph that asks for the urgency before the cost
:::explain
The model may read the message and say whether water is flooding something. What the board does then is a rule of the board. It belongs in
the graph, and in a test.
:::
:::

:::step{type=try title="On your own: urgent calls go first" file="24-capstone/harsh/graph.py" line="41-53"}
The people of Station Road want a crew while the water is on the road, not on Thursday. The engineer agrees, on one condition: she
still signs every bill over Rs 50,000. Afterwards. This time there is no Check and no TODO, and it may take as long as you like,
tomorrow too.

| What happens | What the desk does |
|---|---|
| "The main on Station Road has burst, water is flooding the road!" | the citizen reads at once that an emergency crew is on its way to Station Road |
| The same citizen: "Do we have to pay for a tanker?" | he gets his answer from the rulebook, although nobody has signed yet |
| A neighbour reports the same burst, in a thread of her own | she reads that a crew is on its way, too, and there is still **one** bill |
| The engineer opens her list | main burst, Station Road, Rs 65,000. She signs it, and it leaves the list. No second crew drives |
| "The main has burst, water is flooding our road!" | Harsh asks for the street, and promises nothing. No crew can drive to "our road" |
| "The main on Station Road has a small crack, nothing is flooded." | as before: nothing is booked until the engineer has decided |

With the server running, this plays the citizens' side. Run it before you begin, too. Today every report waits for the engineer, and the
question about the tanker with it:

```bash run
cd /workspace/24-capstone && python - <<'PY'
from client import get_sync_client, say, show

client = get_sync_client(url="http://127.0.0.1:2024")
burst = "The main on Station Road has burst, water is flooding the road!"
for messages in [[burst, "Do we have to pay for a tanker?"], [burst], ["The main has burst, water is flooding our road!"],
                 ["The main on Station Road has a small crack, nothing is flooded."]]:
    thread = client.threads.create()["thread_id"]
    for text in messages:
        print(">", text)
        show(say(client, thread, text))
PY
```

The engineer's list is a small program of your own, such as `bills.py`. One thing may be new for it: the server keeps a store (chapter 12)
for every graph that it runs, and a client reaches it as `client.store`.

One warning, and you have seen the reason: a pause is not a lock. Ask yourself in whose thread the bill waits, before you write an
`interrupt` for it. And if you like, write a test as well, as in chapter 20, without the server and without the model.

Chapters 4, 10, 12 and 21 help. One way to do it is further down, in "Go deeper: from here to production". When you have finished, stop
the server with **Ctrl+C** in its terminal.
:::

:::step{type=deep-dive title="Go deeper: from here to production"}
**One way to let urgent calls go first.** Look here after your own try. Yours may look different and be just as good. In
`harsh/graph.py`, the form `Intent` gets one more field, and `repair` one more question, before all others:

```python
    urgent: bool = Field(False, description="true only if water is flooding a road or a house right now")
```

```python
OPEN = ("bills", "open")  # where the bills wait that nobody has signed


def emergency(report: dict, store) -> dict:
    """The crew leaves now. A big bill waits in the store, not in the citizen's thread."""
    street, cost = report["street"], REPAIR_COST.get(report["problem"])
    if not street:
        return {"messages": [AIMessage("Which street is it? Write again with its name, and a crew leaves at once.")]}
    if cost is None or cost > APPROVAL_OVER:  # the street is the key: ten calls about one burst make one bill
        store.put(OPEN, street.lower(), {"street": street, "problem": report["problem"], "estimate": cost})
    return {"approved": True, "messages": [AIMessage(f"An emergency crew is on its way to {street}.")]}


def repair(state: Desk, runtime: Runtime) -> dict:
    if state["intent"].get("urgent"):  # how urgent it is comes before what it costs
        return emergency(state["intent"], runtime.store)
```

The rest of `repair` stays as it is, and `Runtime` comes from `langgraph.runtime`. This is `bills.py`:

```python
"""python bills.py shows the open bills, python bills.py "station road" signs this one."""
import sys
import uuid

from langgraph_sdk import get_sync_client

OPEN = ("bills", "open")
store = get_sync_client(url="http://127.0.0.1:2024").store
for key in sys.argv[1:]:
    store.put_item(("bills", "signed"), key=str(uuid.uuid4()), value=store.get_item(OPEN, key=key)["value"])
    store.delete_item(OPEN, key=key)
for item in store.search_items(OPEN, limit=100)["items"]:
    print(item["key"], item["value"])
```

And a test for `test_emergency.py`, without the server and without the model:

```python
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, StateGraph
from langgraph.store.memory import InMemoryStore

from harsh.graph import Desk, repair


def test_two_calls_about_one_burst_make_one_bill():
    graph = StateGraph(Desk)
    graph.add_node("repair", repair)
    graph.add_edge(START, "repair")
    store = InMemoryStore()
    app = graph.compile(checkpointer=InMemorySaver(), store=store)
    intent = {"kind": "repair", "problem": "main_burst", "street": "Station Road", "urgent": True}
    for caller in ["1", "2"]:
        state = app.invoke({"messages": [], "intent": intent}, {"configurable": {"thread_id": caller}})
        assert "on its way to Station Road" in state["messages"][-1].content
    assert len(store.search(("bills", "open"))) == 1
```

The bill is not a pause, because nothing waits for it: the crew has left, whatever the engineer decides. So the citizen's thread stays
free, and `client.py` needs no change. The store belongs to all threads, and the street is the key, so the tenth call about the same burst
writes the same open bill once more, and there is still one. A problem without a price in the table gets its crew, too, and the engineer
reads `None` as the price. The model only says whether water is flooding something. It was right in 59 of 60 tries with six messages. The
one that it missed, a flooded kitchen, would have gone the old way, to the engineer.

Just as good: a thread of its own for every bill, with an `interrupt` in it. `client.threads.search(status="interrupted")` gives the
engineer her list then, and "one burst, one bill" becomes a rule that you write yourself.

**First, at home.** Harsh also runs on your own computer, with an OpenAI key of your own in the environment variable `OPENAI_API_KEY`.
These are the versions of this course:

```text
pip install langgraph==1.3.6 langchain==1.7.1 langchain-openai==1.8.11 "langgraph-cli[inmem]==0.5.2"
```

(Chapters 7, 9, 10 and 19 also need `langgraph-checkpoint-sqlite==3.2.0`, chapter 20 needs `pytest`, and chapter 22 `deepagents==0.7.56`.)

In this lab a gateway, a small server between you and OpenAI, gave the models their names and switched the reasoning off. At home both
are your work. Make the model like this, in `harsh/llm.py` and in every other chapter that you take with you:

```python
init_chat_model("openai:gpt-6-luna", temperature=0, reasoning_effort="none", use_responses_api=False)
```

Without `reasoning_effort="none"`, OpenAI refuses the temperature, and it refuses tools: "function tools conflict with the requested
'reasoning_effort'". And without the last setting, LangChain sends this model's calls with tools to another address, the Responses API,
where the `content` of an answer is a list of parts and not a text. For the rulebook, the embedding model is `text-embedding-3-small`
instead of `ai-embed`. And nobody counts your tokens there, so look at the usage page of your OpenAI account.

**Deploy.** Chapter 21 compared the ways: LangChain's cloud, its server on your own machines, or a server that you write around the graph.
For the second way, `langgraph build` makes an image out of the same `langgraph.json`, and the server asks for Postgres, Redis and a licence
key. In the first two ways your code stays as it is, and your client gets a new address.

**Lock the door first.** The server of this chapter answers everybody who reaches it, and here that means more than reading. Whoever has
the thread's id can also send the answer `yes`. So a citizen could sign for the Rs 65,000 in the place of the engineer. Put on the lock
of chapter 21, and add one rule. `@auth.on.threads.create_run` runs before every new run, and `value["kwargs"]["command"]` shows whether
the request brings an answer. We tried it with a small graph: the citizen's `yes` was refused with `403 Forbidden`, and the engineer's was
accepted. (Only the most exact rule is called for a request. So the new rule must also do what the general one does: mark the owner.)

**When a model call fails.** A retry policy (chapter 9) helps `intake` when the network has a bad moment. But LangGraph does not repeat
every error by itself. We tried it with the invented word `complaint`. With `RetryPolicy(max_attempts=3)` the run still ended after one
call: Pydantic's `ValidationError` is a kind of `ValueError`, and LangGraph does not repeat those. With `retry_on=ValidationError` it asked
a second time, got a good answer, and went on.

**Watch.** Record every run: the input and the output of each node, its tokens and its time. You did it for one run with `watch.py` in
chapter 13. For all runs of all days there are LangSmith and the tools that speak OpenTelemetry. When a citizen complains about an answer,
look there first.

**Measure.** Collect real messages, and write down for each one where it should go. Then count how often `intake` agrees, every time you
change a prompt or a model.

**Protect.** Messages hold names, phone numbers and addresses. Decide what may go to a model and what may stay in a log, limit how much one
citizen can send in an hour, and have a person on duty for everything that the desk hands over.
:::

:::step{type=recap}
You can now:

- build one desk out of agents, plain Python and a step for a person;
- route a message by what a model has understood, with a safety net for words that nobody expected;
- answer a waiting run over HTTP, and look at `next`, so that no new message pushes it aside;
- read a working system for what nobody had written into it.

That is the end of the course. Harsh began as two nodes and a list of words. Now he remembers, asks, waits, checks himself, looks things up,
works in a team, and answers over HTTP. Four things will stay true, whatever you build next and whichever model you use:

1. **The model reads and writes. Code decides** what costs money, what is promised, and what is forbidden.
2. **State that is saved at every step** is what makes the rest possible: a crash, a pause of two days, a look into the past.
3. **Every loop that a model controls needs an end that Python controls.**
4. **A clean run is not yet a good result.** Read what comes out, as the person who receives it.

For your own first graph, take a piece of work that you know well. Draw it on paper: a box for each step, an arrow for each decision. Mark the
boxes that need a model. There will be fewer than you think. Mark the ones where a person must decide. Then open a new file, and begin with
`StateGraph`.

:::photo{src="/lesson-images/langgraph/lg-24-notes.webp" alt="Handwritten notes titled Harsh, complete, one server, the whole desk: an intake model reads each message once and names its kind, code routes it to the status agent, the rules agent, repairs or a person, and big repairs wait for the engineer whose answer comes over HTTP; message, intake kind, route_intent, status, rules or repair, reply; status came from the tickets and the tanker answer from the rulebook; Rs 65,000 waited for the engineer; approved, then booked for Thursday; check urgency before cost" ai="true"}
One page of notes for this chapter, made with an earlier model.
:::
:::
