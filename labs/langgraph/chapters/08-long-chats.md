:::step{type=story title="Forty messages about one tap"}
Some complaints are long conversations. Sunita Pawar writes her name and address, asks whether the whole area is dry,
reports what the neighbours saw, asks for a tanker in the evening, mentions the dripping meter. Some citizens write
forty messages over a week about one tap.

With the checkpointer of chapter 7, every message stays in the thread, and every turn sends **all of them** to the model.
The bill grows with every message (you pay for every token sent, every time), answers get slower, and a long enough
thread no longer fits in the model's context window at all.

Two fixes are standard. **Trimming** sends the model only the last few messages: cheap and simple, but the model forgets
whatever was said before them. **Summarising** folds old messages into a short summary that travels with the thread:
one extra model call now and then, and the important facts stay.

:::mission
Trim what the model sees to the last four messages, then build the other way: a node that folds old messages into a
summary and removes them. Send the same six messages to both and compare.
:::
:::

:::step{type=history title="Windows that grew, and costs that stayed"}
:::before{title="Paying by the word"}
Telegrams were charged by the word, so people learned to write "ARRIVING TUESDAY STOP" instead of a letter. Every
message to a model is charged the same way, by the token, on every turn.
:::

Context windows grew fast: **2,048** tokens for GPT-3 (**2020**), **8,192** and **32,768** for GPT-4 (**March 2023**),
**128,000** for GPT-4 Turbo (**November 2023**), a million for Gemini 1.5 (**February 2024**). The model behind this lab,
gpt-6-luna, also takes about a million. Size did not make the problem go away. Each token is still paid for on every turn, and the paper **"Lost in the Middle"** (Liu and others,
**2023**) showed that models use facts at the start and end of a long context much better than facts in the middle.
Keeping the context short and relevant is still the job of the program around the model.

:::solved
**Bounded cost per turn.** A thread can last for weeks while each turn sends the model a small, chosen context.
:::

:::timeline
- **2020** GPT-3: 2,048 tokens.
- **2023** GPT-4: up to 32,768; then 128,000. "Lost in the Middle".
- **2024** One million tokens.
:::

In India, telegrams were sent from offices like this one and charged by the word until the service closed on 15 July 2013. Senders learned to say everything important in very few words, which is what a summary does for a model.

:::photo{src="/lesson-images/langgraph/telegraph.webp" alt="A tall red brick colonial building with white columns and balconies, with a blue sign reading Central Telegraph Office at the gate" credit="Biswarup Ganguly" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Central_Telegraph_Office_-_Red_Cross_Place_-_Kolkata_2011-12-18_0166.JPG"}
The Central Telegraph Office in Kolkata, 2011.
:::
:::

:::step{type=concept title="Trimming: the model sees the end of the chat" file="08-long-chats/chat.py" line="27-35"}
`trim_messages` cuts a list of messages down to a budget. We tried it on a chat of seven messages, `h1 r1 h2 r2 h3 r3 h4`
(h for a citizen's message, r for a reply), with a budget of two:

```python
trim_messages(chat, strategy="last", token_counter=len, max_tokens=2)
```

It kept `['r3', 'h4']`: the last two messages, and the first of them is a reply whose question is gone.

- `strategy="last"` keeps the end of the conversation.
- `token_counter=len` counts **messages** instead of tokens, so `max_tokens=2` means two messages. For a budget in tokens,
  write `token_counter="approximate"`: it estimates them from the length of the texts.
- One more argument, `start_on="human"`, makes the kept part begin with a citizen's message, never with a cut-off reply.
  That rule wins over the count. With it, the same call kept only `['h4']`. With a budget of four it kept
  `['h3', 'r3', 'h4']`, three messages, because the fourth from the end is a reply.

The state still holds every message (the checkpointer saves them all); only what is **sent** to the model is cut.
:::

:::step{type=task task=trim_history title="Your turn: send only recent messages" file="08-long-chats/chat.py" line="27-31"}
**The goal:** the model gets only the end of a long chat, so a turn costs the same after a week as on the first day.

Finish `recent(messages)`. It returns the last messages, `KEEP` at most, and the first of them is always a citizen's
message. `trim_messages` is already imported, and the step above shows its arguments.

**It works when** a chat of ten messages is cut to its last four, and a chat of seven to its last three.

The usual slip: `strategy="first"`. It keeps the **start** of the chat, so the citizen's newest message is the one cut
off. We tried it on seven messages: it kept the first four, and the last question never reached the model. (Leaving
out `token_counter` is an error at once: `TypeError: trim_messages() missing 1 required keyword-only argument:
'token_counter'`.)

Try your function on the seven messages of the step above:

```bash run
cd /workspace/08-long-chats && python - <<'EOF'
from langchain.messages import AIMessage, HumanMessage

from chat import recent

chat = [HumanMessage("h1"), AIMessage("r1"), HumanMessage("h2"), AIMessage("r2"),
        HumanMessage("h3"), AIMessage("r3"), HumanMessage("h4")]
print([m.content for m in recent(chat)])
EOF
```

```text
['h3', 'r3', 'h4']
```

Press **Check**.
:::

:::step{type=concept title="Summarising: old messages become a paragraph" file="08-long-chats/chat.py" line="45-56"}
The summarising graph has a second node and a conditional edge:

```python
graph.add_conditional_edges("respond", needs_summary, ["summarise", END])   # more than 6 messages: summarise
```

`summarise` asks the model for a summary of every message except the last two (with the summary so far, so nothing
earlier is lost). `respond` puts that summary into its system message on every later turn. The old messages themselves
must leave the state, or nothing is saved.

How does a node remove something from a list that only grows? With a `RemoveMessage`. The `add_messages` reducer reads it
as "delete the message with this id". This small node drops the greeting at the start of a chat:

```python
def drop_greeting(state: Chat) -> dict:
    first = state["messages"][0]
    return {"note": "greeting removed", "messages": [RemoveMessage(id=first.id)]}
```

We sent it the three messages "Hello!", "My tap drips." and "Lane 4, house 9.". Afterwards the state held two:

```text
['My tap drips.', 'Lane 4, house 9.']
```

Every message has an `id`. LangGraph gives it one when it enters the state.
:::

:::step{type=task task=summarise_old title="Your turn: fold old messages into a summary" file="08-long-chats/chat.py" line="49-56"}
**The goal:** the old part of a chat becomes a short summary, and its messages leave the state.

Most of `summarise(state)` is prepared. `old` holds every message except the last two. `transcript` is the same messages as
text. `prompt` is the instruction, with the summary so far already in it. Two things are missing:

- ask the model for the new summary, with `prompt` as its instruction and `transcript` as the text to read;
- return an update with two keys: `summary`, the text the model wrote, and `messages`, which removes every message in
  `old`.

**It works when** a chat of eight messages ends with a summary and its last two messages.

The usual slip: removing every message in the state instead of those in `old`. We tried it: after four turns the state
held **no** messages, not even the answer just written.

Run both versions of Harsh on the same six messages (13 model calls, about 20 seconds):

```bash run
cd /workspace/08-long-chats && python main.py
```

Look at the last answer of each half. After `=== trimmed` Harsh no longer knows the house number. After `=== summarised` he should
still know the whole address and the time.

Press **Check**.
:::

:::step{type=try title="The same six messages, two memories"}
```bash run
cd /workspace/08-long-chats && python main.py
```

One of our runs. Harsh's words will differ in yours, and the numbers a little too. In every run of ours, the trimmed Harsh had
lost the house number at the end, and the summarised one read back the whole address:

```text
=== trimmed
> Hello, this is Sunita Pawar, 14 Tilak Nagar, lane 3. No water since Monday.
  Hello Sunita, I’m sorry there’s been no water at 14 Tilak Nagar, lane 3 since Monday. Please share your phone number so I can register the complaint.  [90 tokens in, 2 kept]
> Is it the whole area or only our lane?
  I don’t know yet whether the outage affects the whole area or only lane 3. Are your nearby lanes also without water?  [147 tokens in, 4 kept]
> The neighbours say a tanker came yesterday, but not to lane 3.
  Thanks for letting me know. I’ll note that lane 3 was missed; what is your house number so we can follow up?  [127 tokens in, 6 kept]
> Can the tanker come after 6 in the evening? I work during the day.
  I can’t confirm evening tanker timings yet. I’ll note that you’re unavailable during the day; please share your house number so we can check whether a visit after 6 can be arranged.  [135 tokens in, 8 kept]
> One more thing: the meter outside is also dripping.
  I’ll add the dripping meter to your complaint. Please share your house number so we can check the tanker visit after 6 and arrange a meter inspection.  [143 tokens in, 10 kept]
> Please read back my address and the time I asked for.
  I don’t have your address or the time you requested in this chat. Please send them again so I can confirm.  [130 tokens in, 12 kept]
=== summarised
> Hello, this is Sunita Pawar, 14 Tilak Nagar, lane 3. No water since Monday.
  Hello Sunita, I’m sorry there’s been no water at 14 Tilak Nagar, lane 3 since Monday. Please share your phone number so I can register the complaint.  [90 tokens in, 2 kept]
> Is it the whole area or only our lane?
  I don’t know yet whether the outage affects the whole area or only lane 3. I’ll need to check with the water supply team.  [147 tokens in, 4 kept]
> The neighbours say a tanker came yesterday, but not to lane 3.
  Thanks for letting me know, Sunita. I’ll note that the tanker came yesterday but missed lane 3; please share your phone number so we can follow up.  [201 tokens in, 6 kept]
> Can the tanker come after 6 in the evening? I work during the day.
  I’ll note your request for the tanker to come after 6 pm at 14 Tilak Nagar, lane 3. Please share your phone number so we can confirm the timing with the team.  [262 tokens in, 2 kept]
> One more thing: the meter outside is also dripping.
  I’ll add the dripping meter to your complaint along with the water outage and tanker request. Please share your phone number so we can register and follow up on all three issues.  [218 tokens in, 4 kept]
> Please read back my address and the time I asked for.
  Your address is 14 Tilak Nagar, lane 3, and you asked for the tanker to come after 6 pm.  [275 tokens in, 6 kept]
summary: Sunita Pawar of 14 Tilak Nagar, lane 3, reports no water since Monday. She asked whether the outage affects the whole area or only her lane; neighbours said a tanker came yesterday but did not serve lane 3. She was asked to provide her phone number so the complaint could be registered and followed up.
```

:::diagram{name="lg-summary"}
The same run as a drawing: the tokens of every turn, and how many messages each state kept.
:::

**Trimmed:** the tokens sent stay flat, between 127 and 147 a turn after the first, however long the chat gets, while the
state keeps all 12 messages. But from turn 3 on Harsh asks for the house number, three times in a row, although Sunita wrote
it in her very first message. That message is no longer among the last four, so the model cannot see it. And the last
question fails: it asks her to send everything again.

(In your run he may still know the time, or the lane. Sunita's messages about them are cut off too, but Harsh's own reply in turn 5
sometimes repeats a part, such as "a tanker after 6 pm", and that reply is still among the last four. In seven more runs he knew the
time five times, and the house number never. What a trimmed chat remembers is partly luck.)

**Summarised:** after turn 4 the chat had 8 messages, more than 6, so `summarise` folded the first six into the summary
and removed them ("2 kept"). The final answer reads back the address and the 6 pm request correctly: the address came
from the summary, the time from a message still in the state. The cost is higher per turn here (up to 275 tokens) plus
one extra model call for each summary, and it stays bounded as the chat grows.

Which one is right depends on the chat. For a complaint desk, losing the address is worse than a few tokens.
:::

:::step{type=predict title="Guess first"}
:::question
In the trimmed graph, how many messages does the **state** hold after 20 turns?
:::
- [ ] 4, because KEEP is the most that the graph ever holds
- [ ] 20, because every turn adds one message to the thread
- [x] 40, because trimming changes only what is sent
:::explain
Every turn adds two messages, the citizen's and the reply. `recent` is called inside the node, on its way to the model; the
checkpointer still saves every message. To shrink the state itself, remove messages, as `summarise` does.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why `start_on="human"` when trimming?
:::
- [x] So the kept part never starts with a cut-off reply
- [ ] Because trim_messages does not run without that argument
- [ ] So that only the citizen's messages are sent to the model
:::explain
A reply without its question confuses the model, and some providers refuse a chat that starts with a tool result.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `RemoveMessage(id=m.id)` do inside an update?
:::
- [ ] It hides the message from the model, but the state keeps it
- [x] It makes the reducer delete that message from the state
- [ ] It sends the citizen a note that the message was deleted
:::explain
`add_messages` appends new messages, replaces ones with the same id, and deletes ones named by `RemoveMessage`.
:::
:::

:::step{type=deep-dive title="Go deeper: long chats in practice"}
**A budget in tokens.** With `token_counter="approximate"` and `max_tokens=2000`, the kept part has at most about 2,000
tokens. The chat model itself can be the counter too, `token_counter=model`. Then a real tokenizer counts, but LangChain
has to know the model by its name. In this lab it does not, because `ai-chat` is a name that only the lab uses. We tried it:
`NotImplementedError: get_num_tokens_from_messages() is not presently implemented for model ai-chat`. We also counted one
chat of five short messages both ways: 63 tokens by the estimate, 71 by the tokenizer that LangChain takes for gpt-6-luna.

**What a summary can lose.** A summary is written by a model, so it can drop or bend a fact. We compared the four summaries
of our runs with Sunita's messages, line by line, and every fact in them was right. That is how you check, and it is no
guarantee for the next chat. Keep the facts the desk depends on (address, phone, ticket number) in their own state fields,
set by code, not only in a summary.

**Middleware.** In `create_agent` (the LangChain course), `SummarizationMiddleware` does the same job; in your own
graphs, you decide where summarising runs.
:::

:::step{type=recap}
You can now:

- explain why long threads cost more on every turn;
- trim what the model sees with `trim_messages`, while the state keeps everything;
- fold old messages into a summary and remove them with `RemoveMessage`;
- choose between the two after seeing what each one forgets.

Next, chapter 9: durable execution, so a job that crashes continues where it stopped.

:::photo{src="/lesson-images/langgraph/lg-08-notes.webp" alt="Handwritten notes titled Long chats, trim what the model sees or summarise: every turn pays for every message sent, trimming sends only the last few messages, summarising folds old messages into a short summary and removes them; 6 messages from Sunita, trimmed to the last 4, summarised with old ones folded, read back my address, only the summary knew; trimmed used 84 to 129 tokens a turn and kept 12 messages; summarised used up to 234 tokens and kept 6; start_on human can keep 3, not 4; summaries bend facts, so keep the address in its own field" ai="true"}
One page of notes for this chapter. Its token counts come from an earlier run with another model.
:::
:::
