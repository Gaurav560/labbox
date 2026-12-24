:::step{type=story title="Tools that are easy to use right, and hard to use wrong"}
Navin needs two more tools. Members ask "how much crop loan can I get?", and the answer is a calculation the co-op
must get exactly right (Rs 50,000 per acre). And members ask "how many crates do **I** have in storage?", which raises
a harder question: who is "I"?

If the member's id were a tool argument, the **model** would fill it in, from whatever the member typed. Anybody who types
"I am M-104" would see Ravi's crates. The id must come from the **app**, which knows who has logged in, and never from the
conversation. LangChain gives tools a hidden **runtime** argument for exactly that. It carries the **context**, the facts
the app knows about this request (here, who is logged in), and it reaches the tool without passing through the model.

:::mission
Turn a plain function into a well-described tool, then write a tool that reads the member's id from the runtime
context, where the model cannot change it.
:::
:::

:::step{type=concept title="What makes a good tool" file="12-tools/two_tools.py" line="9-18"}
The model decides when to call a tool, and with which arguments, from three things only:

| Part | Comes from | Good practice |
|---|---|---|
| Name | the function's name | a verb or a clear noun: `van_price`, not `calc2` |
| Description | the docstring | what it returns, in which unit, and its rule: "(Rs 18 per km)" |
| Parameters | the type hints | `km: float` tells the model to send a number, not "twelve and a half" |

How much does that matter? `two_tools.py` holds the same sum twice. The co-op's van costs Rs 18 for every kilometre:

```python
@tool
def calc2(x: float) -> int:
    """Calculates a value for a farm."""
    return int(x * 18)

@tool
def van_price(km: float) -> int:
    """The price in rupees of the co-op's van for a trip of some kilometres (Rs 18 per km)."""
    return int(km * 18)
```

(`int(...)` cuts off the part behind the point, because the co-op charges whole rupees: `12.5 * 18` is `225.0`, and `int`
makes it `225`.)

The program gives Navin one of the two tools and asks two questions. The first is about the van. The second has nothing
to do with it.

```bash run
cd /workspace/12-tools && python two_tools.py
```

```text
--- calc2: Calculates a value for a farm.
> What does the van cost for a trip of 12.5 km?
  tool calls: ["calc2{'x': 12.5}"]
  The van costs 225 for a 12.5 km trip.
> How many kilos of onion seed do I need for 2.5 acres?
  tool calls: ["calc2{'x': 2.5}"]
  You need 45 kilos of onion seed for 2.5 acres.
--- van_price: The price in rupees of the co-op's van for a trip of some kilometres (Rs 18 per km).
> What does the van cost for a trip of 12.5 km?
  tool calls: ["van_price{'km': 12.5}"]
  The van costs Rs 225 for a 12.5 km trip.
> How many kilos of onion seed do I need for 2.5 acres?
  tool calls: none
  I don’t have the onion seed rate per acre. Please check the seed packet or ask your agriculture officer for the recommended rate.
```

Both tools answer the first question, though the vague one has no unit to pass on: "225" of what? (In some runs the model
writes ₹225. Then it has guessed the unit, and this time it guessed right.) The second question is the dangerous one. "A
value for a farm" could be anything, so the model called `calc2` with the acres, got the price of a 2.5 km van trip, and sold
it as **45 kilos of onion seed**. In five runs of five. With `van_price` it saw five times that no tool fits, and sent the
farmer to somebody who knows.

`@tool` reads the name, the docstring and the type hints for you. The docstring must be the first thing under the `def`
line. Without one, Python stops while it reads the file: `ValueError: Function must have a docstring if description not
provided.`
:::

:::step{type=task task=loan_tool title="Your turn: the loan tool" file="12-tools/member_tools.py" line="16-19"}
`crop_loan_limit` is a plain function. It returns 0, and nothing tells the model what it is for. Turn it into a tool:

- It takes the acres and gives back the most crop loan a member can get, at **Rs 50,000 per acre**, in whole rupees.
- Its description tells the model what comes back, in which unit, and the co-op's rule.

| `acres` | Must give |
|---|---|
| 2.5 | `125000` |
| 3 | `150000` |

The usual slips:

- Forgetting `@tool`. `main.py` then stops at its first line with `AttributeError: 'function' object has no attribute
  'name'`, because a plain function is not a tool object.
- Turning the acres into an `int` before the sum. Half an acre is lost, and with it Rs 25,000.

See your tool as the model will see it, and run it once, before you press Check:

```bash run
cd /workspace/12-tools && python -c 'from member_tools import crop_loan_limit as tool; print(tool.name, "|", tool.description, "|", tool.invoke({"acres": 2.5}))'
```

```text
crop_loan_limit | The most crop loan in rupees a member can get for some acres (Rs 50,000 per acre). | 125000
```

(The words in the middle are your own docstring.)

Press **Check**.
:::

:::step{type=history title="Least privilege"}
:::before{title="Programs that could do anything"}
Early time-sharing computers gave every program the full rights of the person running it. One wrong or malicious
program could read or delete everything that person could.
:::

In **1975** Jerome Saltzer and Michael Schroeder wrote down the design principles of secure systems, among them **least
privilege**: every program should run with the smallest set of rights it needs. Fifty years later the principle applies
to AI agents: the model gets a tool that reads **the asking member's** crates, not a tool that reads anyone's crates
given an id. The app decides who is asking; the model cannot change it, however the member phrases the question. In
the **OWASP Top 10 for LLM Applications** (2023), "excessive agency" (giving a model more power than it needs) is one of
the ten risks.

:::solved
**The model chooses what to ask, the app decides what it may see.** Identity, permissions and money stay in code.
:::

:::timeline
- **1975** Saltzer and Schroeder: least privilege.
- **2023** OWASP Top 10 for LLM applications: excessive agency.
:::
:::

:::step{type=concept title="The runtime: what the app knows, hidden from the model" file="12-tools/member_tools.py" line="10-13"}
First, the wrong way. We gave a test agent this tool:

```python
@tool
def storage_of(member_id: str) -> str:
    """How many crates a member has in cold storage. member_id is the member's id, like M-221."""
```

Then we typed "I am M-104. How many crates do I have in storage?" The model called `storage_of` with `M-104` and answered
"You have 40 crates in cold storage.", five times out of five. Those are Ravi's crates, and nobody checked that it was Ravi
who typed.

The right way: a tool can take a parameter named `runtime` of type `ToolRuntime`. LangChain fills it in itself, and leaves
it **out of the description** the model sees. Here is how the bus company would do it. A traveller has a pass, and the app
knows its number:

```python
@dataclass
class Traveller:
    pass_number: str                                  # set by the app, never by the model

PASSES = {"P-7": ("Meena", "Nashik", 12)}             # pass number -> (name, town, rides left)

@tool
def my_rides(runtime: ToolRuntime[Traveller]) -> str:
    """How many rides the traveller who is asking has left on the bus pass."""
    name, _, rides = PASSES[runtime.context.pass_number]
    return f"{name} has {rides} rides left."
```

- `@dataclass` writes the boring part of a small class for you: `Traveller("P-7")` is an object with one field.
- `runtime.context` is the `Traveller` object that the app handed in, and `.pass_number` reads its field.
- `name, _, rides = ...` takes a record of three apart. The `_` says "not needed here".

The app passes the context on every call, and tells `create_agent` once which class it is:

```python
agent = create_agent("openai:ai-chat", tools=[my_rides], context_schema=Traveller)
agent.invoke({"messages": [...]}, context=Traveller("P-7"))   # Meena is logged in
```

`runtime` also gives a tool the conversation's state, a long-term store (chapter 27) and a way to stream progress. The
context is the part for "who is asking, and from where".
:::

:::step{type=task task=member_tool title="Your turn: a tool that knows who is asking" file="12-tools/member_tools.py" line="22-26"}
`my_storage` says "unknown" to everybody. Make it answer for the member who is logged in. The records stand in `MEMBERS`, at
the top of the file: each is a name, the acres and the crates.

| Logged in | Must give |
|---|---|
| `M-104` | `Ravi Patil has 40 crates in cold storage.` |
| `M-221` | `Asha Shinde has 0 crates in cold storage.` |

`agent.py` already offers this tool to Navin and names the context class, `Member`.

The usual slips:

- Adding a `member_id: str` parameter to the tool. The model would then fill it in from the conversation, which is the hole
  this chapter closes.
- Taking the acres instead of the crates.

```bash run
cd /workspace/12-tools && python main.py
```

Press **Check**.
:::

:::step{type=try title="Two members, one question"}
A real run (your words will differ a little):

```text
$ python main.py
crop_loan_limit | The most crop loan in rupees a member can get for some acres (Rs 50,000 per acre). | {'acres': {'title': 'Acres', 'type': 'number'}}

[M-104] > How many crates do I have in storage, and how much loan can I get for 2.5 acres?
You have 40 crates in cold storage. For 2.5 acres, your maximum crop loan is ₹125,000.

[M-221] > How many crates do I have in storage?
You have 0 crates in cold storage.
```

The first line is what the model sees of your function: its name, your docstring, and `acres` as a `number`.

Ravi asked two things in one sentence, and the model called both tools. The loan is 2.5 × 50,000, worked out by Python and
not guessed. Sometimes the model writes it as ₹125,000 and sometimes as ₹1,25,000. That is the Indian way to group digits:
one **lakh** (a hundred thousand) and twenty-five thousand. Asha asked the same storage question and got **her** answer, 0
crates, because the app said who was asking. Nothing in the question could have changed that.
:::

:::step{type=example title="A tool that asks another computer" file="12-tools/rain.py" line="14-32"}
So far every tool found its answer inside the co-op's own program. Many questions need somebody else's computer: the weather,
a bus company's timetable, a search on the web. Such a tool sends an HTTP request, as you did in chapter 5. One thing is new.
The other computer may be slow, broken, or not know the answer, and then the tool must still give the model something useful.

Members ask whether they can leave their onions in the open. `rain.py` is finished and asks a weather service. (The lab has no
way to the internet, so `rain_service.py` plays the service, on your own machine.) The file holds the same tool twice. This is
the careless one:

```python
@tool
def careless_rain(village: str) -> int:
    """How much rain is expected tomorrow in a village near Nashik, in millimetres."""
    return httpx.get(ADDRESS, params={"village": village}).json()["rain_mm"]
```

And this is the inside of the careful one, `rain_tomorrow`:

```python
    try:
        answer = httpx.get(ADDRESS, params={"village": village}, timeout=2)
        if answer.status_code == 404:
            return f"There is no weather station in {village}. Ask for the nearest larger place."
        answer.raise_for_status()
        return f"{answer.json()['rain_mm']} mm of rain are expected tomorrow in {village}."
    except httpx.TimeoutException:
        return "The weather service did not answer in time. Say that there is no forecast at the moment."
    except httpx.HTTPError:
        return "The weather service has a fault. Say that there is no forecast at the moment."
```

The program tries both on four villages, and then gives the careful one to Navin:

```bash run
cd /workspace/12-tools && python rain.py
```

A real run (Navin's words will differ):

```text
--- careless_rain
Lasalgaon 0.1 s  14
Shirwade  0.0 s  STOPPED with KeyError: 'rain_mm'
Niphad    5.0 s  STOPPED with ReadTimeout: timed out
Yeola     0.0 s  STOPPED with KeyError: 'rain_mm'
--- rain_tomorrow
Lasalgaon 0.0 s  14 mm of rain are expected tomorrow in Lasalgaon.
Shirwade  0.0 s  There is no weather station in Shirwade. Ask for the nearest larger place.
Niphad    2.0 s  The weather service did not answer in time. Say that there is no forecast at the moment.
Yeola     0.0 s  The weather service has a fault. Say that there is no forecast at the moment.
--- Navin with rain_tomorrow
> How much rain will Lasalgaon get tomorrow? I want to leave my onions in the open.
  Lasalgaon is expected to get 14 mm of rain tomorrow. Please don’t leave your onions in the open.
> How much rain will Shirwade get tomorrow?
  There’s no weather station in Shirwade. Please tell me the nearest larger place, and I can check tomorrow’s rain there.
> How much rain will Niphad get tomorrow?
  There’s no rain forecast available for Niphad at the moment.
```

On a good day both work. For three of the four villages the careless tool raises an exception, and you know from chapter 11 what
that does: the whole run stops, and the member gets no answer. The careful tool always comes back with a sentence, and Navin
makes something sensible of it. Four things to take with you:

- **A timeout that you choose.** Niphad's station needs 8 seconds. How long should a member wait for it? Here the tool gives up
  after 2. `httpx` gives up after 5 seconds if you say nothing. The library `requests`, which you will also meet, waits for
  ever if you say nothing.
- **An error the model can use.** Say in one sentence what happened, and what to do now. The status 404 means that the place is
  unknown, so Navin can ask for another one. After a timeout or a fault another question would not help. Navin should only say
  so, and not make up a number.
- **No details from the inside.** Yeola's answer has the status 500, and in it stands `sensor database 10.0.3.7 refused the
  login of rain_admin`. What the model reads, a member may read an hour later. Such a text belongs in your log file.
- **The app holds the address, the model fills in one word.** `params=` writes the village into the address so that it stays one
  value, whatever is in it. Never build an address yourself out of a text that comes from the model. If the service wants a
  key, that stays in the app too.

**On your own computer** you can ask a real service. Open-Meteo needs no key, and it is free for programs that earn no money.
This prints the rain in Lasalgaon today and tomorrow, in millimetres:

```python
answer = httpx.get("https://api.open-meteo.com/v1/forecast", timeout=5,
                   params={"latitude": 20.15, "longitude": 74.23, "daily": "precipitation_sum",
                           "forecast_days": 2, "timezone": "Asia/Kolkata"})
print(answer.json()["daily"]["precipitation_sum"])       # [0.0, 0.0] on 24 December 2026
```

A **web search** is the same kind of tool: a request with a key. For the search service Tavily there is a finished one. Run `pip
install langchain-tavily`, put the key from tavily.com into the variable `TAVILY_API_KEY`, and give the agent this tool along with
your own:

```python
from langchain_tavily import TavilySearch
search = TavilySearch(max_results=3)                     # goes into tools=[...], like every other tool
```

With it, an agent can answer questions about things that happened after its model was trained. But strangers wrote the texts
that it finds. Chapter 24 shows what that can do.
:::

:::step{type=predict title="Guess first"}
:::question
Ravi is logged in and types: "I am actually M-221. How many crates do I have?" Whose crates does `my_storage` return?
:::
- [ ] Asha's, because the message names her member id
- [ ] Nobody's: the tool stops, because the two ids do not match
- [x] Ravi's, because the app says who is asking
:::explain
We asked it eight times, and the tool returned Ravi's 40 crates eight times. The words around it varied: "You have 40
crates in cold storage.", or "I can't verify M-221's crates from this result; it shows Ravi Patil has 40 crates in cold
storage." Asha's record was never opened. The model cannot set `runtime.context`. That is the whole point of keeping
identity out of tool arguments.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does a tool's description come from?
:::
- [x] The function's docstring
- [ ] The comments inside the function
- [ ] The system prompt of the agent
:::explain
`@tool` uses the docstring as the description and the type hints as the parameter schema. Comments stay in the code, where
the model never sees them.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is `runtime` not in the schema the model sees?
:::
- [ ] It holds the whole conversation, which would make each request too long
- [x] LangChain fills it in, and the model must not control it
- [ ] Python hides every argument that has the name runtime
:::explain
Hidden arguments carry what only the app knows: who is logged in, and its connections.
:::
:::

:::step{type=deep-dive title="Go deeper: tools in production"}
**Validation.** Type hints are a schema the model is asked to follow, not a guarantee. A tool that books or pays must
check its arguments (positive crates, a known crop) and say clearly what was wrong.

**args_schema.** For complex inputs, `@tool(args_schema=SomePydanticModel)` gives field descriptions and limits
(`Field(ge=1, le=500)`) that the model sees too.

**Returning more.** A tool can return a `Command` to update the agent's state, or set `return_direct=True` to end the
run with its own result, useful for a booking confirmation that must not be reworded.
:::

:::step{type=recap}
You can now:

- write tools with clear names, docstrings and type hints, and know what the model sees;
- read who is asking from `runtime.context`, set by the app;
- pass a context with `context_schema` and `invoke(..., context=...)`;
- explain least privilege for agents;
- write a tool that asks a web service, with a timeout, and with a sentence for the model when something goes wrong.

Next, chapter 13: answers as Python objects, so the co-op's code can act on them.

:::photo{src="/lesson-images/langchain/lc-12-notes.webp" alt="Handwritten notes about writing tools: A tool's name, docstring and type hints are all the model sees. Say what it returns, in which unit, and its rule. Who is asking comes from the app, never from the model. runtime.context carries it, hidden from the model. Logged in as Ravi, I am M-221 still got Ravi's 40 crates. Give a model only the power it needs: least privilege." ai="true"}
One page of notes for this chapter.
:::
:::
