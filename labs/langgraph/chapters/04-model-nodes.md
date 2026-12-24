:::step{type=story title="Complaints the rules cannot read"}
Harsh's keyword rules work for "brown water" and "no water". Real complaints are messier: "Tap water in Tilak Nagar
smells like sewage, my children drank it." "pani nahi aaya aaj gandhi chowk mein." "Why is my bill Rs 2,400 this month?"
No list of keywords covers every way people write, in every language they mix.

This is where a model earns its place in a graph: one **node** that reads the complaint and returns its kind and its street
as a checked object, and another that writes the first reply. Everything else stays in Python: how serious a kind of complaint
is, the promised hours, the routing, the zones. A node that calls a model is still just a function: state in, update out.

:::mission
Write a triage node that turns a complaint into a structured `Triage` with a model, and a reply node that writes a
first reply promising only the time Python computed.
:::
:::

:::step{type=history title="From spam filters to models that read anything"}
:::before{title="Classifiers trained for one job"}
Text classification used to mean training a model for each task, on thousands of labelled examples: one for spam, one
for sentiment, one for each kind of complaint.
:::

In **2002** Paul Graham's essay **"A Plan for Spam"** popularised Bayesian spam filters: count which words appear in
spam and in normal mail, and score each new message. They worked well, for spam only. In **2020** the GPT-3 paper,
"Language Models are Few-Shot Learners", showed one large model doing new classification tasks from a description and a
few examples, with no training. Since **2024** structured outputs (chapter 13 of the LangChain course) make such a
model return exactly the fields a program needs.

:::solved
**One model, any wording, a fixed shape.** Classification without training data, returned as an object the graph can
route on.
:::

:::timeline
- **2002** "A Plan for Spam": Bayesian filters.
- **2020** GPT-3: tasks from a description.
- **2024** Structured outputs.
:::

Before any program classified text, people did: clerks read every address and dropped each letter into the right bag, a routing decision made thousands of times a day.

:::photo{src="/lesson-images/langgraph/sorting.webp" alt="A long post office sorting room with clerks standing at wooden pigeonhole racks and rows of open canvas mail bags hanging in frames" credit="Archives New Zealand" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:General_Post_Office_mail_sorting_room,_Wellington_c.1900s.jpg"}
The mail sorting room of the General Post Office in Wellington, around 1900.
:::
:::

:::step{type=concept title="A model call inside a node" file="04-model-nodes/graph.py" line="17-38"}
A node may call a model. It stays a plain function: it reads the state and returns an update. Here is one from another
desk, which reads the messages citizens leave and notes who wrote and when to call back:

```python
class Caller(BaseModel):
    """Who wrote, and when to call back."""
    name: str
    call_after: str = Field(description="the time to call back, or an empty string")

def read_caller(state: Message) -> dict:
    reader = model().with_structured_output(Caller)      # a model that answers with a Caller object
    caller = reader.invoke([SystemMessage(READ), HumanMessage(state["text"])])
    return caller.model_dump()                           # the object as a plain dict: the update
```

We ran it on "Meena Joshi here, please ring me after six in the evening." and "This is Ramesh from lane 4, the tap is dry
again.":

```text
{'name': 'Meena Joshi', 'call_after': 'after 6 PM'}
{'name': 'Ramesh', 'call_after': ''}
```

You know these calls from the LangChain course. The two messages have different jobs: the `SystemMessage` holds the
instruction, the `HumanMessage` holds the text to read. `with_structured_output` makes sure that the answer has the
fields of the class.

In this file the class is `Triage`. It is a Pydantic model: a class whose fields are checked when an object is made. It
limits `kind` to the board's five words with `Literal` (from `typing`: "only these exact values"), so the router of chapter 3
always gets a name it knows.

`Triage` has no field for the severity, and that is on purpose. How serious a kind of complaint is, the board has decided long
ago: dirty water is always urgent. The promised hours hang on that. So the rule stands in Python, in the table `SEVERITY`, and
the model does only what a table cannot do: it reads.

`model()` builds the chat model when the node runs, not when the file is imported, so the checks can point it at their
fake server, and a long-running graph always uses the current settings.

The name `ai-chat` belongs to this lab. Behind it is OpenAI's `gpt-6-luna`. This model can think before it answers, which is called
**reasoning**, and the lab switches that off. In a project of your own nobody does it for you. The model then reasons at `medium`, and
OpenAI refuses `temperature=0`. Over the interface of this course, Chat Completions, it refuses tools too (chapter 13). The end of
chapter 24 has the line that you need there.

:::diagram{name="lg-model-node"}
One real run: two model calls, and the promise between them made by Python. Your token counts will differ a little.
:::
:::

:::step{type=task task=triage_node title="Your turn: the triage node" file="04-model-nodes/graph.py" line="35-38"}
**The goal:** a complaint in any words becomes a kind, a severity and a street that the graph can work with.

Finish `triage(state)`:

- ask the model with the instruction in `TRIAGE`, and with the complaint, `state["text"]`, as the human message;
- let it answer in the shape of the class `Triage`;
- return an update with three keys: `kind` and `street` from the model's answer, and `severity` from the table `SEVERITY`, for
  this kind.

**It works when** "Water smells in Tilak Nagar" gives something like
`{'kind': 'dirty_water', 'severity': 'urgent', 'street': 'Tilak Nagar'}`.

The usual slip: forgetting `.with_structured_output(Triage)`. The model then returns an ordinary message, which has a `content` but
no `kind`. We tried it: `AttributeError: 'AIMessage' object has no attribute 'kind'`.

Run it. The first line under each complaint is your triage. The reply is still missing, that is the next task:

```bash run
cd /workspace/04-model-nodes && python main.py
```

Press **Check**.
:::

:::step{type=concept title="What the model may promise" file="04-model-nodes/graph.py" line="41-46"}
The reply node gives the model **facts** (the complaint, its kind, the street, and the response time Python looked up
from the severity) and the `REPLY` instruction: "Promise only the response time you are given, nothing else."

The model writes the sentence, and Python decides the promise. One word of it still comes from a model: the kind. If the triage
takes brown water for a billing question, the table gives 72 hours, and no table can notice that. So the promise is as good as the
reading. Keep the list of kinds short and clear, and look at the triage of real complaints from time to time.

Is the limit in `REPLY` really needed? We asked the same model for "a
short, kind first reply", without facts and without the limit. To the parent in Tilak Nagar it wrote: "We’ll treat this
as urgent and arrange an inspection in Tilak Nagar." Nobody had ordered an inspection. The citizen would wait for it, and
the board would have to keep a promise that a model made up.

For a reply you need text, not an object, so this node calls `model().invoke([...])` without structured output. The
result is an `AIMessage`. Its text is in `.content`; the rest of the object holds details such as token counts. We asked
for six words at most about "Meena Joshi here, the tap in my kitchen drips all night, please send someone.", and
`answer.content` was:

```text
Request for kitchen tap repair.
```
:::

:::step{type=task task=reply_node title="Your turn: the reply node" file="04-model-nodes/graph.py" line="41-46"}
**The goal:** a kind first reply that promises only what Python computed.

Finish `draft_reply(state)`. The text `facts` is already built for you: the complaint, its kind, the street, and the
response time.

- Ask the model with the instruction in `REPLY`, and with `facts` as the human message;
- return the text of its answer under the key `reply`.

The usual slip: putting the whole answer into the state, without `.content`. Nothing fails, but the state then holds an
`AIMessage` object, and it prints as `content='Dear Citizen, thank you.' additional_kwargs=...` instead of the text.

Run it again. Every complaint now has a reply:

```bash run
cd /workspace/04-model-nodes && python main.py
```

Press **Check**.
:::

:::step{type=try title="Read the four answers like a citizen"}
This is one of our runs. The model's words differ a little from run to run, so yours are not exactly these:

```text
> Tap water in Tilak Nagar smells like sewage, my children drank it.
  dirty_water, urgent, street 'Tilak Nagar'
  I’m sorry the water in Tilak Nagar smells like sewage, especially after your children drank it. The Ujjwal Nagar Water Board will respond within 4 hours.

> Since 3 days no water in the upper floors of Station Road society.
  no_water, high, street 'Station Road society'
  I’m sorry the upper floors of Station Road society have been without water for three days. We’ll respond to your complaint within 24 hours.

> Why is my bill Rs 2,400 this month? Usually it is Rs 600.
  billing, normal, street ''
  I’m sorry your bill has jumped from Rs 600 to Rs 2,400. We’ll review the billing concern and respond within 72 hours.

> pani nahi aaya aaj gandhi chowk mein
  no_water, high, street 'Gandhi Chowk'
  Namaste, Gandhi Chowk mein aaj paani na aane ki shikayat ke liye humein khed hai. Hum aapko 24 ghante ke andar jawab denge.
```

(Each triage call was about 155 tokens in and 19 out, each reply about 90 in and 37 out.)

All four were triaged correctly, including "pani nahi aaya aaj gandhi chowk mein", which is Hindi in English letters:
"the water did not come today in Gandhi Chowk". Look at its reply: the model answered in the citizen's own language,
although nobody had asked it to. The billing complaint has no street, and the model returned an empty string instead of
inventing one. Each reply promised exactly the hours Python gave it.

Two things here are not good enough yet.

**The street.** The model wrote `Station Road society`, as the citizen did. The board's map in chapter 3 knows only
`station road`, so a lookup would fail. The schema checks the shape of an answer, not whether the map knows the street.
After a model has read the complaint you still need the loop of chapter 3, or a question to the citizen.

**The first reply.** Read it as the parent who wrote the complaint: "my children drank it", and the answer is that the
board will respond within 4 hours. It says nothing about not drinking the water, or about seeing a doctor. The model
followed its instruction perfectly. The instruction was incomplete: "promise only the response time you are given, nothing
else". In our test without that limit the same model did write "Please stop using the tap water for drinking or cooking",
in the same reply that announced an inspection nobody had ordered.

For urgent health complaints the board needs fixed advice in the reply, written by people and added by Python, not left
to the model. That is a graph change (a separate node for health replies), and exactly the kind of decision this course
keeps in code.
:::

:::step{type=try title="Messages that do not fit the shape" file="04-model-nodes/mine.py" line="6-7"}
The four complaints were friendly to us: each had one problem, and each was a complaint. `mine.py` takes a message that you type.
Here is one with **two** problems:

```bash run
cd /workspace/04-model-nodes && python mine.py "The water in Old Market is brown, and my bill is Rs 2,400 instead of Rs 600."
```

```text
dirty_water, urgent, street 'Old Market'
I’m sorry you’re dealing with brown water in Old Market and an unexpectedly high bill. We’ll respond within 4 hours.
```

The reply sounds as if both problems were in good hands. But look at the ticket: its kind is `dirty_water`, and that is all. The
billing office will never hear of the bill. It happened in all of our six runs, and the model did nothing wrong: `kind` has room for
one word. **What the shape cannot hold is lost, without an error.** You could make it a list of kinds and start one ticket for each of
them: chapter 6 shows how to start several of a kind. In chapter 17 a message like this one reaches both offices.

And this one is no complaint at all:

```bash run
python mine.py "Thank you, the water in Lake Road is clean again!"
```

```text
other, normal, street 'Lake Road'
Thank you for letting us know the water on Lake Road is clean again. We’ll review your message and respond within 72 hours.
```

A promise of 72 hours, for a word of thanks. `other` became the drawer for everything, and every kind gets a promise. A kind of its
own, `no_problem`, with an edge straight to `END`, would close the ticket.

Now write one yourself, in the language that you speak at home. We tried brown water in Hindi, Marathi and Tamil, all in English
letters, eight times each, and every triage was right:

```bash run
python mine.py "Nalala gadhul pani yet aahe, Shivaji Chowk."
```

Put your own words between the quotes. Then ask of the answer: is the kind right, is the street right, and did anything that you
wrote get lost?
:::

:::step{type=predict title="Guess first"}
:::question
The model returns `kind: "sewage"`, a word not in the `Literal`. What happens?
:::
- [ ] It is stored, and the router sends the ticket to repair_crew
- [x] Validation fails, so the word never reaches the state
- [ ] Pydantic changes it to the nearest allowed word, dirty_water
:::explain
We tried it: `Triage(kind="sewage", street="")` raises `ValidationError: 1 validation error for Triage, kind`. The schema is a gate
between the model and the graph: the graph never routes on a value it does not know. Chapter 9 shows how a node can be tried again.
For this error you have to name it there, with `retry_on=ValidationError`. Without the name LangGraph does not repeat it.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does Python compute when a repair crew will come, and not the model?
:::
- [ ] Because a model is not able to compare two numbers of hours
- [ ] Because asking the model for it would cost a second paid call
- [x] Because it is a promise, and promises come from the rules
:::explain
Facts and promises in code, wording in the model. A model writes text that sounds likely; the board has to keep what the
text promises.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What makes a model node different from a Python node, for the graph?
:::
- [x] Nothing: it is a function from state to update
- [ ] It has to be an async function, because a model is slow
- [ ] It needs its own kind of edge, which waits for the model
:::explain
That is why you can swap a rule for a model (or back) without touching the rest of the graph.
:::
:::

:::step{type=deep-dive title="Go deeper: models in graphs"}
**Cost per node.** Every model node is a paid call on every run. Using rules for the easy cases and a model only for the
rest (with a conditional edge) cuts the bill.

**When the model does not answer.** A model is a service on another computer: sometimes it is busy, slow or gone. `add_node` has
settings for that: `retry_policy` tries a node again, `timeout` limits how long it may take, and `error_handler` names another way.
Chapter 9 uses all three.

**Fixed wording for safety.** Advice that must be exact (health warnings, legal text) belongs in templates filled by
Python, as the try step showed.
:::

:::step{type=recap}
You can now:

- put a model call inside a node and return its result as an update;
- turn free text into a structured, checked object for routing, and look up what follows from it in Python;
- give a model facts and limit what it may promise;
- spot a perfectly obeyed but incomplete instruction, and move that decision into the graph;
- see what a shape has no room for, before a citizen's second problem gets lost in it.

Next, chapter 5: the five workflow patterns, with parallel branches and an evaluator loop.

:::photo{src="/lesson-images/langgraph/lg-04-notes.webp" alt="Handwritten notes titled Model nodes, the model writes words and Python makes promises: a node that calls a model is still a function, state in and update out, and structured output turns free text into a checked object the graph can route on; complaint text, triage where the model returns Triage, Python looks up the hours, draft_reply where the model writes, a reply with the right promise; Hindi in English letters was triaged right; with no structured output, KeyError kind; with no .content, a whole message in the state; critical fails the Literal check" ai="true"}
One page of notes for this chapter. It was drawn when `Triage` still had a severity, chosen by the model. Today Python looks it up.
:::
:::
