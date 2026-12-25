:::step{type=story title="Please reply in Marathi, from now on"}
Some facts belong to a conversation: "no water in lane 3 since Monday". Others belong to the **person**, and should be
known in every conversation they ever start: "please reply in Marathi from now on". A thread (chapter 7) forgets the
first kind when the complaint is closed, which is right. It also forgets the second kind, which is wrong: the next
complaint from the same phone gets English again, and the citizen has to ask again, every time.

The crews have the same need for the **board**: notes like "the Gandhi Chowk tank's inlet valve sticks after heavy
rain" should be found whenever a complaint is about that tank, whatever words it uses.

LangGraph keeps such facts in a **store**: a place outside any thread, shared by all of them, organised in namespaces
like folders. Nodes read and write it through the runtime.

:::mission
Save a citizen's reply language in the store when they ask for one, then read it in every new thread from the same
phone. Then search crew notes by meaning. At the end you design a small desk of your own, for water tankers. It needs a
thread, a store and a question that waits for a person.
:::
:::

:::step{type=history title="Remembering the customer"}
:::before{title="Memory in one person's head"}
A corner shopkeeper remembers that you take the newspaper in Marathi and pay on Sundays. When the shop grew, or the
shopkeeper changed, that memory was gone.
:::

Businesses wrote such facts down: card files, and from **1956** the **Rolodex**, a wheel of cards with a customer on each,
on desks all over the world. In the **1990s** customer databases (CRM) put them in shared software, so every clerk saw
the same facts about you. Chat assistants needed the same thing: in **February 2024** ChatGPT got a "memory" of facts
about each user across chats, and LangGraph's **store** gives your own graphs that layer: facts per person (or per
street, or per team), kept apart from any one conversation.

:::solved
**Facts that follow the person.** Asked once, used in every thread, on every server that shares the store.
:::

:::timeline
- **1956** The Rolodex.
- **1990s** Customer databases.
- **2024** Memory across chats; LangGraph stores.
:::

A Rolodex: one card per person or business, kept on the desk, so whoever sat there could find what the office knew about them.

:::photo{src="/lesson-images/langgraph/rolodex.webp" alt="A rotary card file seen from the front, with cream cards on a wheel and blue letter tabs B, C and D, the front card typed with a name and phone numbers" credit="ArnoldReinhold" license="CC BY 2.5" source="https://commons.wikimedia.org/wiki/File:Rolodex.agr.jpg"}
A Rolodex card file from the 1970s.
:::
:::

:::step{type=concept title="A store, a namespace, a key" file="12-stores/chat.py" line="33-37"}
A store keeps dictionaries. Each one lies under a **namespace** and a **key**. A namespace is a tuple of texts and works
like the path of a folder: `("streets",)` is one folder, and `("streets", "north")` would be a folder inside it. The key is the
name of the file in the folder.

Here is a graph for the crews' day. When a crew starts a job, the node notes who is in that street, so that every other run can
look it up:

```python
@dataclass
class Crew:
    number: str

def start_work(state: Job, runtime: Runtime[Crew]) -> dict:
    runtime.store.put(("streets",), state["street"], {"crew": runtime.context.number})
    return {}

graph = StateGraph(Job, context_schema=Crew)
...
store = InMemoryStore()
app = graph.compile(store=store)
app.invoke({"street": "Canal Road"}, context=Crew("2"))
app.invoke({"street": "Station Road"}, context=Crew("5"))

for item in store.search(("streets",)):
    print(item.namespace, item.key, item.value)
```

```text
('streets',) Canal Road {'crew': '2'}
('streets',) Station Road {'crew': '5'}
```

Three things are new:

- **`compile(store=...)`** gives the graph a store. A graph can have a checkpointer and a store at the same time.
- **`runtime`** is a second argument that LangGraph passes to a node when the node asks for it. `runtime.store` is the
  store.
- **`context`** is information about this run that does not belong in the state: here, which crew is calling. Its form is
  declared with `context_schema`, it is passed to `invoke`, and the node reads it as `runtime.context`.

`put` on the same namespace and key replaces the old value. When crew 7 starts in Canal Road later, crew 2 is no longer noted
there.

| | Checkpointer (thread) | Store |
|---|---|---|
| Holds | one conversation's state, every step | facts you choose to keep |
| Shared by | one thread | every thread |
| Ends | when you delete the thread | when you delete the fact |
| Example | "no water since Monday" | "reply in Marathi" |
:::

:::step{type=task task=save_preference title="Your turn: remember the language" file="12-stores/chat.py" line="33-37"}
**The goal:** when a citizen asks for a language, the desk still knows it in every later conversation with this phone.

Finish `note_preferences`. The model has already read the message: `prefs.language` is the name of a language, or `None`
when the citizen did not ask for one. The phone number is in the context, as `phone`.

The next task and `main.py` will look for the fact in one place. After "Reply in Marathi please" from 98220, this is what they
have to find there:

```python
store.get(("citizens", "98220"), "profile").value     # {'language': 'Marathi'}
```

(`get` takes one entry out again, by its namespace and its key. The next step says more about it.)

**It works when**

- every phone that asks has an entry of its own, with its own language;
- a message that asks for no language saves nothing, and leaves alone what was saved before.

The usual slip: saving the bare text instead of a dictionary. We tried it: `ValueError: dictionary update sequence element
#0 has length 1; 2 is required`, an unclear message for a simple cause.

```bash run
cd /workspace/12-stores && python main.py
```

Look for the line that starts with `stored:`. It should show the citizen 98220 and Marathi. The replies are still in English:
nobody reads the fact yet. (If the first one does come in Marathi, the model took the wish from the message itself. The second
message says nothing about a language.)

Press **Check**.
:::

:::step{type=concept title="Reading it in every thread" file="12-stores/chat.py" line="40-44"}
`get` finds one fact again. These lines ran right after the example of the crews:

```python
found = store.get(("streets",), "Canal Road")
print(found)
print(found.value)
print(store.get(("streets",), "Dam Road"))
```

```text
Item(namespace=['streets'], key='Canal Road', value={'crew': '2'}, created_at='2026-12-25T08:34:26.723082+00:00', updated_at='2026-12-25T08:34:26.723082+00:00')
{'crew': '2'}
None
```

`get` does not return your dictionary. It returns an `Item`: an envelope with the place, the times, and your dictionary in
`.value`. When there is nothing at that place, it returns `None`, without an error. So look before you open the envelope.

No thread id is needed to read a fact. That is the point of a store: a brand-new thread finds what an old one saved.

:::diagram{name="lg-store"}
The three real complaints of this chapter, and the one fact that the store kept.
:::
:::

:::step{type=task task=use_preference title="Your turn: use it in every thread" file="12-stores/chat.py" line="40-44"}
**The goal:** every new complaint from a phone is answered in the language that the citizen once asked for.

In `respond`, the variable `language` is always `"English"`. Give it the right value: read the profile of the phone that is
calling, from the place where the last task saved it.

| The citizen | `language` |
|---|---|
| has a profile | the language in it |
| has none | `"English"` |

The usual slips, both tried:

- square brackets on the envelope: `TypeError: 'Item' object is not subscriptable`;
- no look before opening it, which fails for every new phone: `AttributeError: 'NoneType' object has no attribute 'value'`.

```bash run
cd /workspace/12-stores && python main.py
```

Now the second complaint should be answered in Marathi too, although it says nothing about a language. The third comes from
another phone and gets English.

Press **Check**.
:::

:::step{type=concept title="Searching by meaning" file="12-stores/main.py" line="18-25"}
A store can also find things by meaning. It turns every text you put in it into a list of numbers with an **embedding
model** (the LangChain course, chapter 3), and `search` compares those numbers. Texts with a similar meaning have similar
numbers:

```python
notes = InMemoryStore(index={"embed": init_embeddings("openai:ai-embed"), "dims": 1536})
notes.put(("crew_notes",), "n1", {"text": "Gandhi Chowk tank: the inlet valve sticks after heavy rain, ..."})
notes.search(("crew_notes",), query="the tank valve jams in the monsoon", limit=2)
```

`dims` is how many numbers this embedding model makes for one text. Each result has a `score`: how similar it is to the
question. Higher is closer.

By default the store embeds the **whole dictionary as JSON**, with braces and key names. Add `"fields": ["text"]` to the
index to embed only the note itself. We measured both with the question above:

| What is embedded | Tank note | Station Road note |
|---|---|---|
| the whole dictionary | 0.59 | 0.27 |
| only the field `text` | 0.63 | 0.30 |

The order is the same, and the right note is a little closer without the braces. This is how an agent finds "what do we
know about this?" in a store full of notes, without exact words.
:::

:::step{type=try title="Two threads, one memory, and a note found by meaning"}
Run the program again and read all of its output. It sends three complaints and then searches the crews' notes:

```bash run
cd /workspace/12-stores && python main.py
```

```text
98220 / complaint-1
> Please reply in Marathi from now on. No water in Shivaji Nagar since morning.
  शिवाजी नगरमध्ये सकाळपासून पाणी नसल्याची तक्रार नोंदवली आहे. तपासणीसाठी पथक नेमले जाईल.

98220 / complaint-2
> The pipe near my gate is leaking.
  तुमच्या गेटजवळील पाईप गळतीची तक्रार नोंदवली आहे. दुरुस्तीसाठी पथक नेमले जाईल.

70300 / complaint-3
> The pipe near my gate is leaking.
  Sorry about the leak near your gate. A crew will be assigned to inspect it.

stored: [(('citizens', '98220'), {'language': 'Marathi'})]
0.59  Gandhi Chowk tank: the inlet valve sticks after heavy rain, open it by hand.
0.27  Station Road: the main is 40 years old, cast iron, expect bursts in summer.
```

(The wording of the replies can differ a little from run to run.)

Complaint 1 asked for Marathi. `note_preferences` saved it, and the reply came in Marathi: "The complaint about no water in
Shivaji Nagar since the morning has been registered. A team will be assigned to check." Complaint 2 is a **new thread** with
nothing about a language in it, and it was still answered in Marathi: the profile was in the store. Complaint 3 has the same
words but comes from another phone, so it got English. The store holds exactly one fact.

The search found the right note. It shares the words "tank" and "valve" with the question, but the note says "sticks" for
"jams", and "heavy rain" for "monsoon". A score of 0.59 against 0.27 is a clear winner.

One thing is missing before citizens can use this. A model decided what to save, from a single message, and the citizen
never saw it. Real systems show what they remember ("From now on I reply in Marathi. Write ENGLISH to change it.") and let
people correct it.
:::

:::step{type=predict title="Guess first"}
:::question
The server restarts. A new complaint arrives from 98220. With `InMemoryStore`, in which language is the reply?
:::
- [x] In English, because the store was in the memory of the old process
- [ ] In Marathi, because the preference was saved in the store before the restart
- [ ] In no language, because the run stops when the store has no profile
:::explain
Like `InMemorySaver`, `InMemoryStore` is for tests: it is gone when the process ends. Production uses a store that writes to
a database, such as `PostgresStore`.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does a fact belong that every future conversation with a citizen should know?
:::
- [ ] In the state of the thread, because the checkpointer saves it after every step
- [x] In the store, under a namespace for that citizen
- [ ] In the system prompt, because every call to the model reads it
:::explain
The state belongs to one thread, and the next complaint is a new thread. The system prompt is the same for all citizens.
The store is shared by all threads, and its namespaces keep the citizens apart.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
How do the nodes know whose phone number the run is for?
:::
- [ ] From the thread id, which is the citizen's phone number in this chapter
- [ ] From the last message, in which the citizen writes the number
- [x] From the context that is passed to `invoke`
:::explain
Context holds information about one run that is not part of the state: a phone number, a user's id, a setting. In this
chapter the thread ids are `complaint-1` to `complaint-3`, one for each complaint.
:::
:::

:::step{type=task task=tanker_desk title="Your turn, your design: the second tanker" file="12-stores/tankers.py" line="4-7"}
A main has burst, and half the town has no water for three days. The board has eleven tankers. On the first day, one house in
Tilak Nagar got four of them: the mother wrote, then her son from his own phone, and then both once more. Each chat knew only
itself.

From tonight on there is a rule. **The first tanker for a house leaves at once. Every further one for the same house leaves
only when the engineer has said yes**, whoever asks for it.

Build the desk that keeps this rule, in `tankers.py`. This time you choose the way: the state, the nodes, the edges, and the
place where each fact is kept. The course has shown you every piece that it needs, and no model takes part.

**From outside**, the desk is used like this:

```python
app = build_graph(checkpointer, store)      # your compiled graph
chat = {"configurable": {"thread_id": "chat-1"}}

state = app.invoke({"text": "Please send a tanker.", "house": "14 Tilak Nagar"}, chat)
state["reply"]                              # what the citizen reads
state["__interrupt__"][0].value             # the question for the engineer, if one waits

app.invoke(Command(resume={"approve": True}), chat)     # her answer, True or False
```

Every message asks for one tanker. `text` is only for people, so nothing in it has to be understood. `house` is the house that
the citizen has picked in the app, always in the same spelling. If nothing was picked, the key `house` is missing.

The citizen reads one of these four sentences:

| `reply` | When |
|---|---|
| `A tanker is on its way to 14 Tilak Nagar.` | a tanker leaves |
| `I am asking the engineer about 14 Tilak Nagar.` | as long as her answer is awaited |
| `No further tanker for 14 Tilak Nagar.` | she said no |
| `Which house is it for?` | this chat has not named a house yet |

The question for the engineer is a dictionary with two keys: `house`, and `tankers`, the number of tankers that this house has
had so far.

**One day at the desk:**

| Chat | What arrives | What happens |
|---|---|---|
| chat-1 | "Please send a tanker.", `14 Tilak Nagar` | a tanker leaves |
| chat-1 | "One more, please." | she is asked, `tankers` is 1 |
| chat-1 | she says yes | a tanker leaves |
| chat-2 | "We need water here.", `14 Tilak Nagar` | she is asked, `tankers` is 2 |
| chat-2 | she says no | no further tanker |
| chat-3 | "Please send a tanker." | which house? |
| chat-3 | "Sorry, this one.", `3 Dam Road` | a tanker leaves |
| chat-4, then chat-5 | both ask for `3 Dam Road` | she is asked twice, `tankers` is 1 both times |
| chat-4, then chat-5 | she says yes to both | two tankers leave |
| chat-3 | "And one for tomorrow, please." | she is asked, `tankers` is 3 |

Four rules hold on every day:

- A chat may name another house later. From then on, that one counts.
- Only a tanker that has left is counted, never a request that waits or was refused.
- A yes is for one tanker, and a no is for one request. The next message is a new request.
- The program is started again every night, also while questions wait. It gets the same checkpointer and the same store as before,
  and nothing may be lost. Another town gets two empty ones, and its desk knows nothing yet.

(While a chat waits for the engineer, the app takes no new message in it.)

The program `tanker_day.py` plays this day with your graph:

```bash run
cd /workspace/12-stores && python tanker_day.py
```

Compare every line with the table. A quarter of an hour is a normal time for this task, and the hints go from a question to nearly
the whole plan.

Press **Check**. It plays another day, with other houses. If something goes wrong there, the message names the chat and what was
written. Put the same lines into `DAY` in `tanker_day.py`, and you can watch your graph do it.
:::

:::step{type=deep-dive title="Go deeper: memory that lasts"}
**Kinds of memory.** Facts about a person (semantic memory), what happened before (episodic memory, often whole past
threads summarised) and rules learned for the job (procedural memory, like a prompt improved over time) can all live in
a store, in different namespaces.

**Notes that the model keeps itself.** Your graph remembers one fact, the language, and you chose it. A model can also keep a whole
list of facts, and correct it when something changes. The trick is to hand it the old list together with the new message, and to
ask for the **complete** list again:

```bash run
cd /workspace/12-stores && python - <<'PY'
from chat import InMemoryStore, model
from pydantic import BaseModel, Field

class Facts(BaseModel):
    """What the desk remembers about one citizen."""
    facts: list[str] = Field(description="short facts, one per entry")

KEEP = ("You keep the notes of a complaint desk about one citizen. Return the complete list again: keep what still holds, correct what "
        "has changed, and add what will matter in later conversations. Leave out what matters only today.")
store = InMemoryStore()
place = ("citizens", "98220")

def remember(message):
    item = store.get(place, "facts")
    known = item.value["facts"] if item else []
    new = model().with_structured_output(Facts).invoke([("system", KEEP), ("user", f"Notes: {known}\nNew message: {message}")])
    store.put(place, "facts", {"facts": new.facts})
    print(">", message)
    print(" ", new.facts)

remember("Sunita Pawar here, 14 Tilak Nagar. No water since Monday. Please call after 6, I work during the day.")
remember("Good morning! Any news about the crew?")
remember("I have a new job and work at night now. Please call before noon.")
PY
```

```text
> Sunita Pawar here, 14 Tilak Nagar. No water since Monday. Please call after 6, I work during the day.
  ["Citizen's name is Sunita Pawar.", "Citizen's address is 14 Tilak Nagar.", 'Citizen reports having no water since Monday.', 'Citizen prefers calls after 6 p.m. because she works during the day.']
> Good morning! Any news about the crew?
  ["Citizen's name is Sunita Pawar.", "Citizen's address is 14 Tilak Nagar.", 'Citizen prefers calls after 6 p.m. because she works during the day.']
> I have a new job and work at night now. Please call before noon.
  ["Citizen's name is Sunita Pawar.", "Citizen's address is 14 Tilak Nagar.", 'Citizen prefers calls before noon because she works at night.']
```

Look at what changes from list to list. "No water since Monday" belongs to this complaint, not to the person. The model noted it all the
same, and threw it out with the next message. And the third message did not add a second time to call, it **corrected** the old one. We
ran it fifteen times. In eight runs the outage was not noted at all, in seven it went as here. At the end, all fifteen lists had the
same three facts, with the new time.

This is a **profile**: one entry that is written anew every time. Its weak side is that every fact passes through the model again and
again, so a long profile can lose one on the way. The other form is a **collection**: every fact gets an entry of its own, as the
crew notes have, and `search` finds the ones that fit. There nothing gets lost, but an old fact and its correction can lie side by side,
until somebody deletes the old one.

**When to write them.** Keeping the notes costs one more model call for each message. Many systems do it after the reply is sent, or
once for each conversation, so the citizen does not wait.

**Privacy.** A store keeps personal data across conversations. Save only what you need, let people see and delete it,
and keep phone numbers and addresses out of logs.
:::

:::step{type=recap}
You can now:

- tell a thread's state apart from facts that outlive it;
- give a graph a store and a context schema, and reach both through `runtime`;
- save and read a person's facts by namespace and key;
- search a store by meaning with an embedding index;
- treat a saved preference as something the person can see and change;
- decide where each fact of a new desk belongs: in the thread, in the store, or in a question that waits for a person;
- let a model keep a list of facts about a person, and correct it ("Go deeper").

That ends Part 2. Next, chapter 13: an agent graph, built by hand.

:::photo{src="/lesson-images/langgraph/lg-12-notes.webp" alt="Handwritten notes titled Stores, facts that outlive a thread: a store keeps JSON values under a namespace and a key, shared by every thread, and nodes reach it through runtime.store while runtime.context says whose run it is; ask for Marathi, put under citizens 98220 profile, a new thread from the same phone, get Marathi, reply in Marathi; a bare string value gives ValueError; use item.value, not item with brackets; with no profile yet, check for None; search embeds the JSON and scored 0.59, with fields text 0.63" ai="true"}
One page of notes for this chapter.
:::
:::
