:::step{type=story title="The manager says yes"}
Navin can now book cold storage with a `book_storage` tool. That tool does something real: it takes space in the co-op's cold
store. The member has to pay for it, and other members cannot use it. In the co-op's rule book, bookings of more than 50 crates
need the manager's approval. And in the first weeks the manager wants to see **every** booking.

So the agent must **pause** before it books. It shows the manager what it wants to do, and waits, perhaps for hours, until the
manager approves it, changes it, or says no. Then it goes on from exactly where it stopped. "Human in the loop" is the name for
this: a person takes part in a decision that the program would otherwise make alone. LangChain's `HumanInTheLoopMiddleware` does
the pausing. The **checkpointer** of chapter 15, which saves a thread's state after every step, does the remembering.

:::mission
Make every booking wait for the manager, then resume the paused run with the manager's decision: approve, edit or
reject.
:::
:::

:::step{type=history title="Two people for every important decision"}
:::before{title="One person, full control"}
When the clerk who writes a payment can also approve it, a mistake or a fraud goes unnoticed until the books are
checked, perhaps weeks later.
:::

Banks answered with the **maker-checker** (or "four eyes") principle: one person prepares a transaction, a second
approves it before it takes effect. It became standard in banking and in any system that moves money or changes records.
AI agents brought the same question back: an agent can prepare a booking, a payment or an email in a second, but should
it send it alone? In **2024** LangGraph added **interrupts**, a way for a run to stop, save its whole state and wait for a
person, and LangChain 1.0's `HumanInTheLoopMiddleware` (**2025**) made it one line for tool calls.

:::solved
**The agent prepares, a person decides.** Nothing irreversible happens without a human looking at it first.
:::

:::timeline
- **Banking** Maker-checker: one prepares, another approves.
- **2024** Interrupts in LangGraph.
- **2025** Human-in-the-loop middleware in LangChain 1.0.
:::

Banks applied the same idea to their vaults: many were built for **dual control**, two keys or two combinations held
by two people, so that no one person could open them alone. A booking that waits for the manager is the same idea in
software. Below, an old vault lock and its two keys from a bank in Saint Paul, Minnesota, in use from the bank's
founding in 1856 until a new building opened in 1885.

:::photo{src="/lesson-images/langchain/vault-lock.webp" alt="An old brass bank vault lock mechanism with two large keys beside it" credit="Minnesota Historical Society" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3AGerman_American_Bank_vault_lock.jpg"}
The vault lock and two keys of the National German American Bank, Saint Paul (in use 1856 to 1885).
:::
:::

:::step{type=concept title="A booking that nobody saw" file="25-human-in-the-loop/one_booking.py" line="5-12"}
`one_booking.py` is finished. It asks Navin for one booking, and then it looks whether the run waits for anybody:

```bash run
cd /workspace/25-human-in-the-loop && python one_booking.py
```

A real run, before your change:

```text
The run did not wait. Navin says: Your booking is confirmed: 80 crates of onions for 10 days. Booking number: B-101.
bookings made: [{'crates': 80, 'days': 10, 'crop': 'onion'}]
```

80 crates are booked, and the manager knows nothing about it. And yet the instructions in `SYSTEM` say that the app asks the manager
first, and the tool itself answers "Approved by the manager and booked". Neither of the two is true yet.

**A sentence in a prompt stops nobody.** The model only asks for a tool, and the app runs it. So it is the app that has to wait.
:::

:::step{type=concept title="Pausing a run" file="25-human-in-the-loop/bus_refund.py" line="22-29"}
The bus stand has a helper that can pay money back. Its tool `refund` does something real too, so a person decides first: the clerk
at the counter. `bus_refund.py` is finished. This is the part that makes the run wait:

```python
agent = create_agent("openai:ai-chat", tools=[refund], system_prompt=PROMPT, checkpointer=InMemorySaver(),
                     middleware=[HumanInTheLoopMiddleware(interrupt_on={"refund": {"allowed_decisions": ["approve", "reject"]}})])
```

`interrupt_on` is a dictionary. It says **at which tool** the run should wait, by the tool's name, and **which decisions** a person
may make there.

```bash run
cd /workspace/25-human-in-the-loop && python bus_refund.py
```

```text
waiting for the clerk: refund {'ticket': '417', 'rupees': 60}
the clerk may answer:  ['approve', 'reject']
```

What happened, one after the other:

1. A passenger wants the Rs 60 for ticket 417 back, and the model asks for `refund`.
2. The middleware knows this name. It stops the run **before the tool runs**. No money was paid: the tool would have printed a line.
3. The checkpointer keeps the conversation under its thread id, with the call that waits at its end. That is why this agent needs a
   checkpointer. We tried it without one. The run stopped as well, but nothing could make it go on: `RuntimeError: Cannot use
   Command(resume=...) without checkpointer`.
4. `invoke` comes back at once. Its result has one key more than usual, `"__interrupt__"`, a list of pauses. The program reads the
   first one:

```python
pause = result["__interrupt__"][0].value
```

`pause` is a dictionary with two lists. Under `"action_requests"` stands what the model wants to do, with the name of the tool and
its arguments. Under `"review_configs"` stand the decisions that are allowed. A real app would show both to the clerk, with a button
for each decision.

A tool that is not in `interrupt_on` runs at once, as before.
:::

:::step{type=task task=approval_middleware title="Your turn: every booking waits" file="25-human-in-the-loop/agent.py" line="13-20"}
Make the agent of `booking_agent()` wait in the same way:

| The model asks for | What should happen |
|---|---|
| `book_storage`, for any number of crates | the run waits, and nothing is booked yet. The manager may `"approve"`, `"edit"` or `"reject"` |
| `mandi_price` or `storage_cost` | the tool runs at once, as before |

`"edit"` is new: with it the manager can change the numbers of a booking. The next step shows how.

The usual slip is a misspelled tool name, and it is a dangerous one. We tried `"book-storage"`, with a dash. There was no error and
no pause, and the booking was made without the manager. The name has to be exactly the tool's name.

See it work before you press Check:

```bash run
cd /workspace/25-human-in-the-loop && python one_booking.py
```

After your change the run waits, and nothing is booked:

```text
The run waits. The manager reads: book_storage {'crates': 80, 'days': 10, 'crop': 'onion'}
bookings made: []
```

Press **Check**.
:::

:::step{type=concept title="Going on with a decision" file="25-human-in-the-loop/bus_refund.py" line="31-35"}
The clerk has read the request and decides. Now the run has to go on where it stopped. For that you call `invoke` again, with the
**same thread id**. But you do not give it a new message. You give it a `Command`:

```python
decision = {"type": "approve"}
agent.invoke(Command(resume={"decisions": [decision]}), thread)
```

`resume` means: go on. Under `"decisions"` stands a **list**, because a model can ask for two bookings in one answer, and then each
of them needs its own decision. Here it is one.

Be the clerk. Say yes once, and no once:

```bash run
cd /workspace/25-human-in-the-loop && python bus_refund.py approve
```

```text
waiting for the clerk: refund {'ticket': '417', 'rupees': 60}
the clerk may answer:  ['approve', 'reject']
(the tool runs and pays Rs 60)
the passenger reads:   Your Rs 60 refund for ticket 417 has been paid.
```

```bash run
cd /workspace/25-human-in-the-loop && python bus_refund.py reject
```

```text
waiting for the clerk: refund {'ticket': '417', 'rupees': 60}
the clerk may answer:  ['approve', 'reject']
the passenger reads:   I’m unable to refund the Rs 60 because the bus arrived, though it was 40 minutes late.
```

(The last lines will differ from run to run.) After the yes, the tool ran and paid. After the no, its line is missing: it did not run.
In the place of its result the model read the clerk's reason, and told the passenger.

These are the three decisions:

| Decision | What it looks like | What happens |
|---|---|---|
| approve | `{"type": "approve"}` | the tool runs as the model asked |
| edit | `{"type": "edit", "edited_action": {"name": "refund", "args": {"ticket": "417", "rupees": 40}}}` | the tool runs with the person's numbers, and the model reads a note about the change |
| reject | `{"type": "reject", "message": "The bus came, but forty minutes late."}` | the tool does not run, and the model reads the reason |

:::diagram{name="lc-human-loop"}
Ravi's booking in this chapter's `main.py`. The run stops before the tool, the manager changes the number, and the same thread goes
on. (Navin's words at the end differ from run to run.)
:::
:::

:::step{type=task task=resume_decision title="Your turn: the manager decides" file="25-human-in-the-loop/agent.py" line="23-26"}
`manager_decides(agent, thread_id, decision)` gives back `None`, so a paused booking would wait for ever. Make the paused run of this
thread go on with the decision, and give back what `invoke` gives back:

| The booking that waits | `decision` | Afterwards |
|---|---|---|
| 80 crates of onions | an `"edit"` with 50 crates | 50 crates are booked |
| 20 crates of tomatoes | an `"approve"` | 20 crates are booked |
| 300 crates of grapes | a `"reject"` with a reason | nothing is booked, and Navin tells the member why |

`decision` is already a finished dictionary, in one of the three forms from the table above. Your function only has to pass it on.
Call `invoke` once for each decision: every run costs money.

Two usual slips, both tried. If you give the decision to `resume` as it is, the run stops with `KeyError: 'decisions'`. And with
another thread id than the one your function gets, there is no error at all: we got an empty answer, and the booking still waited.

See it work before you press Check. `main.py` plays the manager for all three bookings:

```bash run
cd /workspace/25-human-in-the-loop && python main.py
```

Press **Check**.
:::

:::step{type=try title="Edit, approve, reject"}
A real run (Navin's words will differ, the pauses and the bookings will not):

```text
$ python main.py
[M-104] > Please book 80 crates of onions for 10 days.
  paused, waiting for the manager: book_storage {'crates': 80, 'days': 10, 'crop': 'onion'}
  the manager decides: edit
  The manager approved and booked 50 crates of onions for 10 days. Booking number: B-101.

[M-221] > Book 20 crates of tomatoes for 5 days, please.
  paused, waiting for the manager: book_storage {'crates': 20, 'days': 5, 'crop': 'tomato'}
  the manager decides: approve
  Your booking is confirmed: 20 crates of tomatoes for 5 days. Booking number: B-102.

[M-305] > Book 300 crates of grapes for 2 days.
  paused, waiting for the manager: book_storage {'crates': 300, 'days': 2, 'crop': 'grapes'}
  the manager decides: reject
  I couldn’t book the grapes: the grape chamber is full this week.

bookings made: [{'crates': 50, 'days': 10, 'crop': 'onion'}, {'crates': 20, 'days': 5, 'crop': 'tomato'}]
```

Three members, three decisions. Every run stopped before anything was booked.

- **M-104** asked for 80 crates, and the manager changed that to 50. The model's own message still holds its call for 80. So the
  middleware writes a note in front of the tool's result: "Note: a human reviewer replaced this tool call before it ran. [...] Do not
  re-issue your original call. Executed instead: book_storage with arguments {"crates": 50, "days": 10, "crop": "onion"}." That is why
  Navin speaks of 50 crates.
- **M-221** got the 20 crates as asked.
- **M-305** got nothing. The model read: "User rejected the tool call for `book_storage` with reason: The grape chamber is full this
  week." And Navin passed the reason on.

`bookings made` is the proof: two bookings, and the edited one has 50 crates.
:::

:::step{type=example title="What the model sees of a pause" file="25-human-in-the-loop/booking.py" line="7-11"}
Nothing. The model reads its own call, and after it the tool's result. An hour or a day in between leaves no trace.

We learned that from our first version. In its instructions stood "the manager approves every booking", and the tool answered "Booked
20 crates of tomato for 5 days, number B-102." The manager approved the 20 crates, the tool booked them, and this is what the member
read:

```text
Your request for 20 crates of tomatoes for 5 days has been sent for manager approval. Booking reference: B-102.
```

In four runs out of four the member was told that the manager still had to decide. The model did nothing foolish. It knew that the
manager approves every booking, and nothing it could read said that this had already happened.

So we changed both texts. The tool now answers "Approved by the manager and booked: ...", and `SYSTEM` says that the manager has
already said yes when `book_storage` answers. After that, ten runs out of ten told the member that the booking is confirmed. (If your
`booking.py` still answers "Booked ...", you have our older file, and you can see the old mistake for yourself.)

**The same is true for the reason of a rejection.** "The grape chamber is full this week." is all that Navin knows, and all that the
member heard, in five runs out of five. Then we wrote a longer reason: "The grape chamber is full this week. Tell the member to call the
office on Monday to book for next week." Now five answers out of five ended with "Please call the office on Monday to book for next
week." So a good reason also answers the member's next question: and what can I do now?
:::

:::step{type=predict title="Guess first"}
:::question
The server restarts while a booking waits for the manager. The checkpointer is an `InMemorySaver`. What happens to the booking?
:::
- [x] It is gone, because the paused run was kept only in the server's memory
- [ ] It still waits, because a checkpointer saves every step of a run
- [ ] It is made at once, because nobody is there who could say no
:::explain
`InMemorySaver` keeps everything in the memory of the program, as its name says. A pause of hours needs a checkpointer with a
database, such as `PostgresSaver`. With it, the run can go on after a restart.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
When exactly does the run stop?
:::
- [ ] Before the model is asked, so that a refused booking costs nothing
- [x] After the model asked for `book_storage`, before the tool runs
- [ ] After the booking is made, so that the manager can take it back
:::explain
The model has said what it wants to do, and nothing has happened yet. That is the one moment in which a person sees the whole plan and
can still change it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The manager changes 80 crates to 50. Why does the model get a note about it?
:::
- [ ] So that it can ask the member whether 50 crates are enough for him
- [ ] So that it remembers for the next booking that 50 is the limit
- [x] So that it speaks of 50 crates, and does not book 80 again
:::explain
In the model's own message still stands the call for 80 crates. The note says which call really ran, and "Do not re-issue your original
call."
:::
:::

:::step{type=deep-dive title="Go deeper: people in the loop"}
**Wait only where it matters.** The co-op's real rule speaks of more than 50 crates. The settings of a tool can also hold a function,
under the name `"when"`. It looks at the call, and says whether the run has to wait:

```python
{"book_storage": {"allowed_decisions": ["approve", "edit", "reject"],
                  "when": lambda request: request.tool_call["args"]["crates"] > 50}}
```

We tried it: 20 crates were booked at once, and 80 crates waited.

**A fourth decision.** `{"type": "respond", "message": "..."}` skips the tool, and the person's message takes the place of its
result. That is useful when the manager knows the answer already.

**A real approval screen.** The pause is plain data. An app shows it to the manager, and sends the decision back with the thread id.
Chapter 27 does this over HTTP.

**Several calls at once.** If the model asks for two bookings in one answer, `"action_requests"` holds two of them, and `"decisions"`
needs two decisions, in the same order.

**A wrong decision is kept.** We sent `{"type": "yes"}` to a waiting booking, and the run stopped with a `ValueError`: 'yes' is not
an allowed decision. Then we sent the right one, `{"type": "approve"}`, and got the same `ValueError` about 'yes' once more. The
checkpointer had saved the first answer with the thread, and this booking could never be finished. So a real app checks a decision
**before** it goes on with the run. Chapter 27 does that too.

The middleware can also check for you. With `interrupt_mode="per_call"` every call gets a pause of its own, and a decision is checked
before it is saved. The authors of LangChain plan to make this the normal way in the next big version.
:::

:::step{type=recap}
You can now:

- pause an agent before chosen tools with `HumanInTheLoopMiddleware`, with the tool's exact name;
- read in `"__interrupt__"` what waits for a person;
- let the paused thread go on with approve, edit or reject;
- say what the model sees of a pause, and what it does not;
- explain why a checkpointer is required, and when it must be a database.

Next, chapter 26: testing Navin, with a golden set and a second model as judge.

:::photo{src="/lesson-images/langchain/lc-25-notes.webp" alt="Handwritten notes about a person in the loop: HumanInTheLoopMiddleware pauses before a listed tool runs. The checkpointer keeps the paused thread. Resume the same thread with Command(resume=...). The manager can approve, edit or reject. A misspelled tool name means no pause at all. A reject message that says what to do left less to invent." ai="true"}
One page of notes for this chapter. (Its last line is about an older model, which added advice of its own to a short reason. The
new one does not do that. A reason with a next step is still the kinder one.)
:::
:::
