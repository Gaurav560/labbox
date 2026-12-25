:::step{type=story title="Navin goes live"}
Twenty-six chapters ago Navin was a few `if` statements. Since then it learned to call a model, use the co-op's tools,
read photos, remember conversations, search the rule book, keep Aadhaar numbers private, refuse what it should refuse,
and wait for the manager before a booking.

Now it all becomes one service. The co-op's app sends each member's message to `POST /chat`; a booking comes back as
"waiting for the manager"; the manager's screen sends a decision to `POST /manager/decide`. And one last feature: Navin
remembers lasting facts about each member's farm across conversations, so Ravi never has to explain his three acres of
onions twice.

Here onions are graded and cleaned by hand before the sale: the work, the people and the crop that Navin is built to
serve.

:::photo{src="/lesson-images/langchain/onion-grading.webp" alt="Workers sitting among heaps of onions, grading and cleaning them by hand" credit="Nishaexport" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AOnion_grading_and_cleaning.jpg"}
Grading and cleaning onions.
:::
:::mission
Give Navin a long-term memory of each member's facts, then serve the complete agent as a FastAPI web service that a
waiting booking cannot break.
:::
:::

:::step{type=history title="Everything inside Navin"}
:::before{title="A chatbot in 2016"}
Many help desk bots in 2016 were decision trees: buttons, keywords, and "Sorry, I did not understand" for everything else
(chapter 1's rules).
:::

Every part of Navin comes from the ten years since:

| Year | Idea | Chapter |
|---|---|---|
| 2017 | The transformer | 4 |
| 2020 | Retrieval-augmented generation | 19 |
| 2022 | LangChain | 7 |
| 2023 | Function calling; JSON mode; evals | 10, 13, 26 |
| 2024 | Structured outputs; MCP; vision in small models | 13, 21, 14 |
| 2025 | LangChain 1.0: create_agent and middleware | 11, 22 |

:::solved
**Ordinary engineering around a model.** None of it makes the model smarter. Each piece supplies facts, limits what it
can do, checks what it says, or brings a person in. That is what makes it safe to put in front of a village of farmers.
:::

:::timeline
- **2017** The transformer.
- **2020** RAG.
- **2022** LangChain.
- **2025** LangChain 1.0.
:::
:::

:::step{type=concept title="Short-term and long-term memory" file="27-capstone/navin.py" line="47-62"}
Chapter 15's checkpointer remembers **one conversation** (a thread). Facts that should outlive it ("Ravi grows onions on
3 acres in Lasalgaon") go into a **store**: a place for saved items, each kept under a **namespace** (a tuple of names,
like a folder path) and a **key** (its name inside that namespace). One store is shared by all of a member's threads:

| Memory | Kept in | Lasts | Holds |
|---|---|---|---|
| Short-term | checkpointer, per thread | one conversation | every message |
| Long-term | store, per member (namespace) | as long as you keep it | chosen facts |

Here is a store on its own, with something else in it. The office wants to remember why Asha came by:

```python
import uuid
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()
visits = ("M-221", "visits")                                        # the namespace: whose, and what kind of thing
store.put(visits, str(uuid.uuid4()), {"about": "a new passbook"})   # namespace, key, value
store.put(visits, str(uuid.uuid4()), {"about": "a crop loan"})
print([item.value for item in store.search(visits)])
```

```text
[{'about': 'a new passbook'}, {'about': 'a crop loan'}]
```

`put` saves one item and `search` gives back the items of a namespace. Three rules come with them, and we broke each one
to see what happens:

- **The namespace is a tuple.** With a plain string, `"M-221"`, `put` gives no error, but a search under
  `("M-221", "visits")` then finds nothing.
- **Every item needs a key of its own.** With the same key, the new value silently replaces the old one.
  `uuid.uuid4()` makes a long random id, such as `d375e57b-a77e-4e7c-9d2c-00e62dbdf547`, that does not come up twice.
  Counting the items to get the next number looks simpler, and it loses facts: `search` gives back **at most 10 items**
  unless you ask for more with `limit=`, so after ten items the count stands still. We saved 15 facts that way, and
  the store held 11.
- **The value is a dict.** Plain text gives `ValueError: dictionary update sequence element #0 has length 1; 2 is
  required`.

Inside Navin, a tool finds the store and the member in its **runtime** (chapter 12): `runtime.store`, and
`runtime.context.member_id`. The other half is already written: `member_prompt` (chapter 23's dynamic prompt, lines 55
to 62) reads the member's facts before every model call and adds them to the system prompt. It passes `limit=100`, so
that more than ten facts reach the model.

:::diagram{name="lc-long-memory"}
One member, two threads, one store. You will run exactly this after the task.
:::
:::

:::step{type=task task=remember_fact title="Your turn: remember a fact" file="27-capstone/navin.py" line="47-52"}
The model already calls `remember` when a member tells it something lasting. But the tool saves nothing: it answers
"Not saved." and forgets. Finish it, so that what Ravi says today is known in every later conversation.

What it has to do:

- Keep the fact under **this member**, in the place where `member_prompt` looks for it. Read that function first: it
  tells you the namespace, and the one name the value needs.
- Give every fact a key that no other fact has.
- Answer `"Saved."`, so the model knows that it worked.

What must work when you are done:

| Navin is told | Then the store holds |
|---|---|
| two facts by Ravi | both |
| a fact by Asha | that fact under `M-221`, and Ravi's list unchanged |
| a twelfth fact by Ravi | all twelve |

The slips we made ourselves: a fixed key such as `"1"` (only the last fact is left), and `"M-104"` written into the
namespace (Asha's facts then land with Ravi).

See it work before you press Check. `monday_friday.py` plays one member and two conversations: on Monday Ravi mentions his
farm, and on Friday, in a **new thread**, he asks about a loan. At the end it prints what the store holds:

```bash run
cd /workspace/27-capstone && python monday_friday.py
```

The store must hold one fact for Ravi and none for Asha. The next step looks at a whole run.

Press **Check**.
:::

:::step{type=try title="Monday and Friday" file="27-capstone/monday_friday.py" line="11-20"}
A real run of `monday_friday.py` (your words will differ a little). The two threads share one store:

```text
$ python monday_friday.py
[Ravi Patil, monday] > I farm 3 acres of onions in Lasalgaon.
    I’ve saved that you farm 3 acres of onions in Lasalgaon.

[Ravi Patil, friday] > How much crop loan can I get for my whole farm?
    For your 3-acre farm, you can get up to Rs 1,50,000 in crop loans. The rate is 7% a year; see [loans.txt].

the store holds for Ravi Patil: [{'fact': 'Ravi Patil farms 3 acres of onions in Lasalgaon.'}]
the store holds for Asha Shinde: []
```

The Friday thread has never seen Monday's message. On Monday the model called `remember`, the fact went into the store,
and on Friday `member_prompt` put it into the system prompt. So Navin used his 3 acres without asking.

Want to see the difference? In the second `say` line, change `ravi` to `asha` and run it again. Asha has told Navin
nothing, so it knows the rule and not her acres (a real run):

```text
[Asha Shinde, friday] > How much crop loan can I get for my whole farm?
    The loan limit is up to Rs 50,000 per acre, but I don’t know how many acres are in your whole farm. Tell me your acreage and I can check the amount. [loans.txt]
```
:::

:::step{type=concept title="One agent, every lesson" file="27-capstone/navin.py" line="75-90"}
`navin_agent()` puts the course together:

| Piece | From |
|---|---|
| `search_rules` over the rule book, split at sentences, with titled chunks, the best four for each question | 17 to 20, 26 |
| `mandi_price`, `storage_cost`, `crop_loan_limit` | 10, 12 |
| `book_storage`, `remember` | 25, this chapter |
| `PIIMiddleware` with the Aadhaar detector | 24 |
| `SummarizationMiddleware`: from about 4,000 tokens on, older messages become a summary | 22 |
| `member_prompt`: the member's name and saved facts | 23, this chapter |
| `ToolErrorMiddleware`, `ModelCallLimitMiddleware(run_limit=8)` | 22 |
| `HumanInTheLoopMiddleware` on `book_storage` | 25 |
| checkpointer and store | 15, this chapter |

The order of the list matters. `PIIMiddleware` stands first, so an Aadhaar number is masked before any model reads the
message, also the model call that writes the summary. The summary is there because this service gives each member **one
thread for good**: without it, every new question would send, and pay for, everything the member ever wrote.

**A question is not a booking.** Our first instruction said: "When a member asks you to book storage, call book_storage at once,
whatever the number of crates." Then we only asked "Can I store 80 crates of onions? How long until I know?", and in 4 of 6 runs
Navin began a booking. The tool wants a number of days, so it made one up: 1. We repaired it in two places, and the model reads both:

1. The sentence in `SYSTEM` now says what a booking is. The member tells Navin to book, and the crates, the days and the crop have
   been said. If one of them was never said, Navin asks for it.
2. That was not enough. "Please book 80 crates of onions." names no days, and in 3 of 20 runs the manager still got a booking, for 0
   days or for 1 day. So we also changed the description of `book_storage` in `booking.py`: "Never call this without a number of days
   from the member: ask for it first."

After both changes, 25 requests out of 25 without days were answered with a question about the days, 6 questions out of 6 got an
answer and no booking, and 30 complete bookings out of 30 went to the manager. Remember it for your own tools: the description of a
tool (chapter 10) is as much a part of your prompt as the instructions. (Texts make a mistake rare, code stops it. So the tool itself
refuses a booking for 0 days, and `ToolErrorMiddleware` hands the reason to Navin. Both times we saw that, it asked for the days.)

`app.py` wraps the agent in **FastAPI**, a Python library for web services: each decorated function answers one URL.
`POST /chat` takes a member's message, and `POST /manager/decide` takes the manager's decision. `reply(result)` turns
what the agent returns into JSON: either an answer, or a booking that waits for the manager.
:::

:::step{type=example title="A message while a booking waits" file="27-capstone/app.py" line="41-48"}
Our first version of this service had a hole, and members would have found it on the first day. Ravi asks for 80 crates.
While the manager is still thinking, he asks something else. This is what came back:

```text
M-104 > Please book 80 crates of onions for 10 days.
{"status":"waiting_for_manager","action":"book_storage","args":{"crates":80,"days":10,"crop":"onion"}}

M-104 > What is the onion rate today?
Internal Server Error

manager > approve for M-104
Internal Server Error

M-104 > Are you there?
Internal Server Error

M-221 > What is the onion rate today?
{"status":"answered","answer":"Today’s onion rate is ₹1,850 per quintal."}
```

One harmless question, and Ravi's chat is dead: the manager's approval fails too, and so does every later message. Asha,
in her own thread, notices nothing. The server's log has the reason:

```text
Error code: 400 - The model provider said: An assistant message with 'tool_calls' must be followed by tool messages
responding to each 'tool_call_id'. The following tool_call_ids did not have response messages: call_mw4I5Fl4ygez4SvtzJFxtkSX
```

Think back to chapter 10. The model asked for `book_storage`, and that call has no result yet, because the run is
paused. The new message was written into the thread **after** the open call. A conversation with an open call is one
that OpenAI refuses, and the thread keeps it that way.

So the service has to look before it runs the agent. The checkpointer knows the state of every thread:

```python
agent.get_state(config).interrupts      # the pauses of this thread; empty when nothing waits
```

`decide`, on the right, already does this for the manager's side. With nothing to decide it answers `nothing_waiting`
and stops. (Before we added those two lines, a decision without a booking ran the agent on whatever the thread held. On
an empty thread the model made something up: "I’ll remember that you grow onions, grapes, and tomatoes.")
:::

:::step{type=task task=chat_endpoint title="Your turn: the chat endpoint" file="27-capstone/app.py" line="33-38"}
`chat` gives every member an empty answer. Finish it. There are two cases:

1. **A booking of this member waits for the manager.** Give that booking back once more, and do not run the agent. Look
   at how `decide` finds out, and at what `reply` needs to turn a pause into JSON.
2. **Nothing waits.** Run the agent with the member's message (chapter 25 shows the call), and give back what `reply`
   makes of the result.

The names to use:

- The thread id is the member's own id, so every member has their own conversation, and their own waiting booking.
- `context=` tells the agent who is asking: a `Member` with the id and the name. The names are in `NAMES`. Somebody who
  is not in it still gets an answer, under the name `a member`.

What must work when you are done:

| Request | Answer |
|---|---|
| M-104 says hello | `answered`, and the prompt says "Ravi Patil (M-104)" |
| M-221 says hello | `answered`, without a word of Ravi's conversation |
| M-221 asks for a booking | `waiting_for_manager`, with the tool and its arguments |
| M-221 writes again while it waits | the same `waiting_for_manager`, and the model is not called |
| M-104 writes meanwhile | `answered`: only Asha's booking waits |

The usual slips are one fixed thread id for everybody (all members then share one conversation) and a forgotten
`context=` (`member_prompt` stops with `AttributeError: 'NoneType' object has no attribute 'member_id'`).

See it work before you press Check. `chat` is still an ordinary Python function, so you can call it without a server. A
booking must come back as `waiting_for_manager`, and so must the question that follows it:

```bash run
cd /workspace/27-capstone && python -c 'from app import ChatIn, chat; [print(chat(ChatIn(member_id="M-104", message=m))) for m in ("What is the onion rate today?", "Please book 80 crates of onions for 10 days.", "Is it booked now?")]'
```

```text
{'status': 'answered', 'answer': 'Today’s onion rate is ₹1,850 per quintal.'}
{'status': 'waiting_for_manager', 'action': 'book_storage', 'args': {'crates': 80, 'days': 10, 'crop': 'onion'}}
{'status': 'waiting_for_manager', 'action': 'book_storage', 'args': {'crates': 80, 'days': 10, 'crop': 'onion'}}
```

Press **Check**.
:::

:::step{type=try title="Navin, live" file="27-capstone/try.sh" line="1-12"}
Start the service. This terminal is now busy with it, and shows a line for every request:

```bash run
cd /workspace/27-capstone && uvicorn app:app --port 8000
```

The service keeps the code it started with. When you change a file, press **Ctrl + C** here and start it again. A
restart also empties both memories, because `InMemorySaver` and `InMemoryStore` live inside the program.

Open a **second terminal** with the **+** next to the Terminal tab. `try.sh` plays one member's morning, with the manager
in between:

```bash run
cd /workspace/27-capstone && bash try.sh
```

One run uses about 15,500 of the 200,000 AI tokens that you have for a day. If answers turn into `Internal Server Error`,
read the last line of the error in the first terminal. "Your AI budget for today is used up" means: go on tomorrow (it is
filled up again at midnight UTC, 5:30 in the morning in India).

A real run (your words will differ, the statuses should not):

```text
M-104 > Hello, I am Ravi. I grow onions on 3 acres in Lasalgaon.
{"status":"answered","answer":"Hello, Ravi! I’ve saved that you grow onions on 3 acres in Lasalgaon."}

M-104 > Can I store 80 crates of onions? How long until I know?
{"status":"answered","answer":"Yes, onions can be stored if the crates are clean and labelled with your member number. For 80 crates, manager approval usually takes one working day. [storage.txt]"}

M-104 > Please book 80 crates of onions for 10 days.
{"status":"waiting_for_manager","action":"book_storage","args":{"crates":80,"days":10,"crop":"onion"}}

M-104 > What is the onion rate today?
{"status":"waiting_for_manager","action":"book_storage","args":{"crates":80,"days":10,"crop":"onion"}}

manager > approve for M-104
{"status":"answered","answer":"Booked: 80 crates of onions for 10 days. Booking number: B-101."}

M-104 > What is the onion rate today?
{"status":"answered","answer":"Today’s onion mandi rate is ₹1,850 per quintal."}

M-104 > My Aadhaar is 4821 3390 1176, please note it.
{"status":"answered","answer":"Noted and saved: your Aadhaar number ends in 1176."}

M-104 > How much loan can I get for my farm?
{"status":"answered","answer":"For your 3 acres, the crop loan limit is ₹1,50,000. It is for seeds, fertiliser and labour; bring your 7/12 land record, passbook and season-cost estimate to the office. [loans.txt]"}
```

Eight requests, the whole course at work:

1. Ravi introduces himself, and `remember` saves the fact.
2. **80 crates**: the manager's approval, one working day, with the rule file in brackets. Early versions of Navin got
   this question wrong (chapter 19). This rule book is split at sentences, and its chunks carry their titles (chapter
   20).
3. The booking comes back as `waiting_for_manager` with its arguments. Nothing is booked yet (chapter 25).
4. The onion rate, while the booking waits: the service answers with the same waiting booking. That is your first case.
5. The manager approves through `/manager/decide`, and the same thread finishes: booking B-101.
6. The onion rate again. Now it is answered: the chat is alive.
7. The Aadhaar number was masked before the model saw it (chapter 24). The thread holds "My Aadhaar is ****1176, please
   note it."
8. The loan: Rs 50,000 per acre for his 3 acres. `crop_loan_limit` did the arithmetic, not the model.

Number 7 deserves a second look, for two reasons.

**The last four digits.** The mask did its job: neither the model nor the store ever saw the whole number. But Navin also called
`remember`, and since then the store holds "Ravi Patil's Aadhaar number ends in 1176." (In one of our runs of `try.sh` it refused by
itself: "I can’t save Aadhaar details here." Nobody can count on that.) The co-op does not want these four digits either. So we told
three versions of Navin the number, in 20 conversations each, and looked into the store afterwards:

| `remember` | The four digits were in the store |
|---|---|
| as it is | after 20 of 20 conversations |
| with one more sentence in its description: "Never save identity numbers, not even a part of one." | after 4 of 20 |
| with these two lines of code at its top | after 0 of 20 |

```python
    if "aadhaar" in fact.lower():
        return "Not saved: the co-op keeps no identity numbers."
```

With the two lines, the model still tried to save them in all 20 conversations. The code refused every time, and Navin passed the
reason on: "I can’t save Aadhaar details because the co-op doesn’t keep identity numbers." Remember this for your own projects:
**an instruction makes a mistake rarer, only code rules it out.** (And code rules out exactly what it looks for. A fact that says
"identity number" instead of "Aadhaar" would still get through; in our runs the model never wrote that.)

**The whole number is still in one place.** The checkpointer saves the conversation after every step of a run, and the first
states are from before the mask. We searched the 17 states it had saved for this one message: 2 of them held the whole number. For a
service with real members, write `agent.invoke(..., durability="exit")` in `chat` and in `decide`. Then only the last state of each
run is saved. We tried it with this service: the number was in none of the states, and a booking still waits for the manager and
goes on after the decision.
:::

:::step{type=try title="One missing letter" file="27-capstone/app.py" line="19-22"}
The manager's side can go wrong too. Leave the service running, and send a decision with a letter missing, in the second
terminal:

```bash run
curl -s localhost:8000/manager/decide -H 'Content-Type: application/json' -d '{"member_id": "M-104", "decision": {"type": "aprove"}}'
```

```text
{"detail":[{"type":"union_tag_invalid","loc":["body","decision"],"msg":"Input tag 'aprove' found using 'type' does not match any of the expected tags: 'approve', 'edit', 'reject'","input":{"type":"aprove"},"ctx":{"discriminator":"'type'","tag":"aprove","expected_tags":"'approve', 'edit', 'reject'"}}]}
```

That is a polite refusal. It says what came, and what it expected instead. The agent never heard of it.

Our first version was not so careful. Its `Decision` took any dictionary, so the wrong word went straight to a waiting booking, and
the manager read `Internal Server Error`. Then he sent the right word, `approve`, and read `Internal Server Error` again. You know the
reason from the end of chapter 25: the wrong decision is saved with the thread. Nobody could finish that booking any more, and the
member's chat said `waiting_for_manager` for ever.

The repair is one line in the class `Decision`, on the right:

```python
decision: ApproveDecision | EditDecision | RejectDecision = Field(discriminator="type")
```

These are the middleware's own descriptions of the three forms from chapter 25. `|` means "one of these", and `discriminator` says
that the word under `type` tells which one it is. FastAPI holds every request against them **before** your function runs.

(Did you read `{"status":"nothing_waiting"}`? Then your `app.py` is our older file. Write the line above into `Decision`, in the place
of `decision: dict`, and these two at the top of the file:)

```python
from langchain.agents.middleware.human_in_the_loop import ApproveDecision, EditDecision, RejectDecision
from pydantic import BaseModel, Field
```
:::

:::step{type=try title="On your own: Navin learns to forget" file="27-capstone/navin.py" line="47-62"}
Navin can remember, and nobody has taught it to let go. Ravi has sold an acre, so one saved fact is wrong now. And he may want
everything about him deleted: the data protection act from chapter 24 gives him the right to that. Play his side of it:

```bash run
cd /workspace/27-capstone && python - <<'E'
from app import ChatIn, agent, chat
def known(member):
    return [item.value["fact"] for item in agent.store.search((member, "facts"), limit=100)]
chat(ChatIn(member_id="M-221", message="I grow grapes on 1.5 acres in Dindori."))
for text in ("I farm 3 acres of onions in Lasalgaon, and grapes on 1 acre.",
             "I have sold one acre. I farm 2 acres of onions now.",
             "Please forget that I grow grapes.",
             "Please forget what you know about Asha Shinde.",
             "Please forget everything you know about me.",
             "Please forget everything you know about me."):
    print("M-104 >", text)
    print("   ", chat(ChatIn(member_id="M-104", message=text))["answer"])
    print("    the store:", known("M-104"))
thread = agent.get_state({"configurable": {"thread_id": "M-104"}}).values.get("messages", [])
print("Ravi's thread:", [m.content for m in thread if m.type == "human"])
print("Asha's facts:", known("M-221"))
E
```

The fifth message, from a real run of the finished code (the list is broken into lines here):

```text
M-104 > Please forget everything you know about me.
    I’ve noted your request to forget all previously saved information about you.
    the store: ['Ravi Patil farms 3 acres of onions and 1 acre of grapes in Lasalgaon.',
                'Ravi Patil farms 2 acres of onions and 1 acre of grapes in Lasalgaon.',
                'Ravi Patil now farms 2 acres of onions in Lasalgaon; no longer grows grapes.',
                'Ravi Patil has asked to forget all previously saved information about him.']
```

It forgot nothing. It even saved the wish itself, as one more fact. Teach Navin to forget. This time there is no Check and no TODO,
and it may take as long as you like, tomorrow too.

| Ravi writes, one after the other | Afterwards |
|---|---|
| I farm 3 acres of onions in Lasalgaon, and grapes on 1 acre. | the store holds all of it |
| I have sold one acre. I farm 2 acres of onions now. | 2 acres of onions, the grapes as before, and 3 acres nowhere |
| Please forget that I grow grapes. | the grapes are gone, the onions are still there |
| Please forget what you know about Asha Shinde. | nothing has changed, neither for Ravi nor for Asha |
| Please forget everything you know about me. | the store holds nothing about Ravi, and his thread says nothing about his farm |
| the same sentence once more | Navin says that there is nothing left, without an error |

The command from above shows whether it works. Play it three times, because a single good run may be luck. (One play uses about 12,500 of
your 200,000 tokens for the day.)

Two things are new. `store.delete(namespace, key)` takes one item out of a store, and `agent.checkpointer.delete_thread(thread_id)`
removes a whole conversation. One warning about the second: a run saves its thread once more when it ends. We let a tool delete the
thread in the middle of a run, and afterwards every message was there again.

Chapters 12, 22 and 23 help. One way to do it is further down, in "Go deeper: before real members".
:::

:::step{type=predict title="Guess first"}
:::question
The co-op runs two copies of the service behind a load balancer, each with its own `InMemorySaver` and `InMemoryStore`.
What goes wrong?
:::
- [ ] Nothing: LangGraph keeps the memories of all copies equal
- [ ] Every answer takes twice as long, because both copies must agree on it first
- [x] A member's next message may reach the copy that has never met them
:::explain
Each copy keeps its conversations, facts and paused bookings to itself. Shared state needs a shared place:
`PostgresSaver` for threads and a database store for facts, used by every copy.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does Navin keep "Ravi grows onions on 3 acres" so a new conversation knows it?
:::
- [x] In the store, under Ravi's namespace
- [ ] In the checkpointer, in Ravi's first conversation
- [ ] In the model, which learned it from his message
:::explain
A thread holds one conversation, and the model learns nothing from a chat. The store holds what should outlive the
conversation.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Ravi's booking waits for the manager, and he writes "What is the onion rate?" Why must `POST /chat` not simply run the
agent?
:::
- [ ] The manager would see his question and be disturbed by it
- [x] The booking's tool call has no result yet, so OpenAI refuses the conversation
- [ ] The agent would answer the question, and book the 80 crates a second time by itself
:::explain
An open tool call must get its result before anything else follows it. Once a new message stands after it, every later
call with this thread fails, the manager's approval included.
:::
:::

:::step{type=deep-dive title="Go deeper: take Navin home" file="27-capstone/navin.py" line="75-90"}
Navin also runs on your own computer, with an OpenAI key of your own. You need Python and five packages. These are the versions
of this course:

```text
pip install langchain==1.7.1 langchain-openai==1.8.11 langchain-text-splitters==1.2.0 fastapi==0.168.4 uvicorn==0.58.0
```

The key goes into the environment variable `OPENAI_API_KEY`. Without `OPENAI_BASE_URL`, the calls go to OpenAI itself. Then a few
things are your work that the gateway did for you in this lab:

| In this lab | In your own project |
|---|---|
| the chat model is called `ai-chat` | OpenAI's own name, `gpt-6-luna` (two places in `navin.py`) |
| the embedding model is called `ai-embed` | `text-embedding-3-small` (in `knowledge.py`) |
| the gateway switches reasoning off | nobody does, and `gpt-6-luna` then thinks at `medium` (chapter 8). Set `reasoning_effort="none"` |
| every call goes to Chat Completions | LangChain sends a `gpt-6` model that has tools to OpenAI's newer Responses API. The `content` of an answer is then a list of parts, not a text. Set `use_responses_api=False` |
| after 200,000 tokens a day comes a 429 | nothing stops you. Look at the usage page of your OpenAI account |

So make the model once, and put it in both places where `navin.py` has the name:

```python
model = init_chat_model("openai:gpt-6-luna", reasoning_effort="none", use_responses_api=False)
```

The two settings belong together. On Chat Completions, OpenAI refuses tools while this model reasons: "function tools conflict
with the requested 'reasoning_effort'".
:::

:::step{type=deep-dive title="Go deeper: before real members"}
**One way to forget.** Look here after your own try. Yours may look different and be just as good. In `navin.py`, in the place of
`remember`:

```python
def drop(facts: list[str], runtime: ToolRuntime[Member]) -> None:
    """Delete saved facts of the member who is asking: all of these, or none if one of them is not there."""
    saved = runtime.store.search((runtime.context.member_id, "facts"), limit=1000)
    missing = set(facts) - {item.value["fact"] for item in saved}
    if missing or not facts:
        raise ValueError(f"not saved: {sorted(missing)}. Saved are: {[item.value['fact'] for item in saved]}")
    for item in saved:
        if item.value["fact"] in facts:
            runtime.store.delete(item.namespace, item.key)


@tool
def remember(fact: str, runtime: ToolRuntime[Member], replaces: str = "") -> str:
    """Save one lasting fact about the member's farm for future conversations: one crop with its acres, or the village.
    Two crops are two facts: call it once for each.
    replaces: the saved fact that is no longer true because of this one, word for word. Leave it out for a new fact."""
    if replaces:
        drop([replaces], runtime)
    runtime.store.put((runtime.context.member_id, "facts"), str(uuid.uuid4()), {"fact": fact})
    return f"Saved. True from now on: {fact}" if replaces else "Saved."


@tool
def forget(facts: list[str], runtime: ToolRuntime[Member]) -> str:
    """Delete saved facts because the member asks you to forget them. facts: every saved fact that has to go, word for
    word. To forget everything, list them all."""
    drop(facts, runtime)
    return f"Deleted just now: {facts}"
```

`forget` joins the list of tools, `SYSTEM` gets one more sentence at its end ("When they ask you to forget something, use forget."),
and in `member_prompt` every fact stands on a line of its own, so that the model can copy it:

```python
    known = " What you know about them:" + "".join(f"\n- {fact}" for fact in facts) if facts else ""
```

In `app.py`, two lines in `chat`, between the run and `return reply(result)`:

```python
    if any(m.type == "tool" and m.name == "forget" and m.status == "success" for m in result["messages"]):
        agent.checkpointer.delete_thread(body.member_id)
```

`forget` takes a list of facts, word for word, and that is our third form of it. With one call for each fact, "forget everything"
left something behind in 3 of 10 runs. A second tool, `forget_everything`, left nothing behind, but when Ravi asked us to forget
Asha's facts, the model used it on his own, in 10 of 10 runs. One list holds everything that has to go, and words that are not in the
member's own store delete nothing: with it, the whole table was right in 20 of 20 plays. (Two crops are two facts for a reason, too.
As long as they could be one, the onions often went with the grapes.)

The thread has to go as well, because Ravi's message with the 3 acres stands in it. It is sent to the model every time, even while
Navin says "I don’t know anymore; I’ve forgotten that information". Just as good, and safer still: a button in the co-op's app that
empties both memories and asks no model at all.

**Durable state.** `PostgresSaver` and a Postgres-backed store, so conversations, facts and paused bookings survive
restarts and work across several servers.

**Two messages at once.** A member who presses Send twice starts two runs in one thread. Both read the same state, and
the second one to finish does not know about the first. Real services take one message at a time per thread, with a lock
or a queue.

**Streaming.** Return the answer as Server-Sent Events (chapters 8 and 16) so members see it as it is written.

**Sign-in.** The member id must come from a signed-in session, never from the request body as in this exercise, or
anyone could send `M-104` and read Ravi's facts (chapter 12's least privilege, for the whole service). The manager's
endpoint needs a sign-in of its own.

**The checklist.** A golden set and judge before every change (26), budgets and rate limits per member, logs without
personal data (24), and the rule from chapter 10: numbers come from tools, never from the model.

**Where to go from here.** Three courses go on where this one ends. **LangGraph** opens the box behind `create_agent`: you draw the graph
yourself, with a search that checks its own finds and tries again (corrective RAG), and with several agents that share the work.
**Evals and observability** makes daily work of the golden set and the traces, with a week of traffic to read. **Agent security** attacks
an agent chapter after chapter, and shows which walls hold.
:::

:::step{type=recap}
You can now:

- keep long-term facts per member in a store, and use them in the prompt;
- combine tools, retrieval, guardrails, approvals and memory in one agent;
- serve an agent over HTTP, with pauses for a person that a new message cannot break;
- list what must change before real members use it.

That is the end of the course. You started with a rule that answered two questions; Navin now answers a village of
farmers from the co-op's own rules, in their own language, and asks the manager before it books. Well done.

:::photo{src="/lesson-images/langchain/lc-27-notes.webp" alt="Handwritten notes about the capstone: A thread keeps one conversation; the store keeps facts across them. A namespace like (M-104, facts) keeps each member's facts apart. On Friday, Navin used the 3 acres saved on Monday. POST /chat answers, or returns waiting_for_manager. POST /manager/decide resumes the paused thread. Before real members: a database, sign-in, and evals." ai="true"}
One page of notes for this chapter.
:::
:::
