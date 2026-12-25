:::step{type=story title="From a sentence to a booking"}
Members ask for cold storage in every possible way: "Please keep 60 crates of kanda for two weeks" (kanda is the Marathi
word for onions), "tomatoes, 25 kreats, till next monday". The co-op's booking system cannot read sentences. It needs three
fields: a crop, a number of crates, a number of days.

Asking the model to "answer in JSON" and hoping is fragile: a missing quote, a word instead of a number, and the booking
code crashes. **Structured output** asks for a schema instead. You describe the result as a **Pydantic** class (Pydantic is
a Python library that checks data against a class's fields and types), the model is constrained to fill it, and LangChain
hands you a checked Python object.

:::mission
Turn free text into a `Booking` object with `with_structured_output`, then build an agent whose run ends with a
`Booking`.
:::
:::

:::step{type=concept title="A schema as a Pydantic class" file="13-structured/booking.py" line="9-13"}
This class stands ready in `booking.py`:

```python
class Booking(BaseModel):
    """A cold storage booking request."""
    crop: Literal["onion", "tomato", "grapes"]
    crates: int = Field(description="number of crates, 1 or more")
    days: int = Field(description="how many days to store them")
```

Everything here reaches the model: the class docstring, the field names, the types (an `int` must be a whole number; a
`Literal` must be one of the listed words) and each `Field` description. Pydantic then **validates** the reply: a
`Booking` you receive always has a crop from the list and whole numbers.

**From a chat model to a reader of forms.** A bus station would use its own class. Every chat model has a method,
`with_structured_output`, that takes such a class:

```python
class Ticket(BaseModel):
    """What a traveller wants to buy at the bus station."""
    town: Literal["Nashik", "Pune"]
    seats: int = Field(description="number of seats, 1 or more")

ticket_reader = model.with_structured_output(Ticket)
ticket = ticket_reader.invoke("Two of us want to go to Nashik")
print(repr(ticket))
print(ticket.seats * 45)      # an ordinary number: a program can calculate with it
```

It printed (a real run):

```text
Ticket(town='Nashik', seats=2)
90
```

- `with_structured_output(Ticket)` does not ask anything yet. It gives you a second runnable (chapter 7), made from the model.
- That one has an `invoke` too. It takes a text or a list of messages, and returns a `Ticket` instead of an `AIMessage`.
- You pass the **class**, `Ticket`. `Ticket()` with brackets would build a ticket, and Python stops at once with
  `ValidationError: 2 validation errors for Ticket`, because its two fields are missing.
:::

:::step{type=history title="From asking nicely to a contract"}
:::before{title="Parsing hopeful text"}
In 2023 applications asked "reply only with JSON" and wrote code to fix the replies that were not: stray sentences,
missing brackets, numbers as words.
:::

In **June 2023** function calling (chapter 10) gave a first reliable way: describe the output as a tool's parameters.
In **November 2023** OpenAI added **JSON mode**, which guaranteed valid JSON but not the right fields. In **August 2024**
**Structured Outputs** went further: given a JSON Schema with `strict` set, the model can only write tokens that fit it.
LangChain's `with_structured_output` turns the result into your Pydantic class. For OpenAI models it uses Structured
Outputs by default (`method="json_schema"`, also in the lab's langchain-openai 1.8.11).

:::solved
**A contract, not a request.** The reply has the fields and types you asked for, every time. Whether the **values** are
right is another matter, as this chapter shows.
:::

:::timeline
- **2023** Function calling (June); JSON mode (November).
- **2024** Structured Outputs with strict schemas.
:::
:::

:::step{type=task task=extract_booking title="Your turn: free text to a Booking" file="13-structured/booking.py" line="16-19"}
`extract_booking(message)` makes a model, but never asks it, and returns `None`. Make it read the member's message and give
back a `Booking`.

| `message` | Must give |
|---|---|
| `60 crates of kanda for two weeks` | `Booking(crop='onion', crates=60, days=14)` |
| `25 crates of tomatoes for five days` | `Booking(crop='tomato', crates=25, days=5)` |

The co-op's code goes on with the object, so return the `Booking` itself, not its text. Ask the model once for each message:
every call costs money.

The usual slips:

- Asking the plain model. It answers with a friendly sentence, and the booking system is where it was before.
- Brackets behind the class name.

See your function work before you press Check:

```bash run
cd /workspace/13-structured && python -c 'from booking import extract_booking; print(repr(extract_booking("60 crates of kanda for two weeks")))'
```

```text
Booking(crop='onion', crates=60, days=14)
```

Press **Check**.
:::

:::step{type=concept title="Structured output from an agent" file="13-structured/booking.py" line="22-24"}
An agent can end with an object too. `create_agent` has an argument for that, `response_format`. The agent still uses its
tools first, as often as it needs them. Here is a ticket clerk that can look up free seats:

```python
@tool
def seats_left(town: str) -> int:
    """How many seats are left on today's bus to a town."""
    return 3

clerk = create_agent("openai:ai-chat", tools=[seats_left], response_format=Ticket,
                     system_prompt="You sell bus tickets. Look up the seats that are left.")
result = clerk.invoke({"messages": [{"role": "user", "content": "Four of us want to go to Pune, or as many as fit"}]})
print(repr(result["structured_response"]))
```

```text
Ticket(town='Pune', seats=3)
```

The clerk looked up the seats, saw that only three are left, and filled in the form. The object is in
`result["structured_response"]`. The list of messages is there as before, but its last message is not the answer you want.

LangChain has two ways to get the object:

| Strategy | How | When LangChain uses it |
|---|---|---|
| `ProviderStrategy` | the provider's own structured outputs (`response_format` with a JSON schema) | models it knows support it |
| `ToolStrategy` | a tool named like your class, whose parameters are the schema; the model "answers" by calling it | every other model |

Our gateway calls the model `ai-chat`, a name LangChain cannot look up, so the agent uses `ToolStrategy`: the run ends with
an `AIMessage` that calls the tool, and a `ToolMessage` that confirms it. (`with_structured_output` above used OpenAI's
Structured Outputs. Two different routes to the same kind of object.) You can choose yourself with
`response_format=ProviderStrategy(Ticket)`.
:::

:::step{type=task task=booking_agent title="Your turn: an agent that answers with a Booking" file="13-structured/booking.py" line="22-24"}
`booking_agent()` returns `None`. Make it build and return an agent on the lab's model whose run ends with a `Booking`. It
needs no tools: an empty list is fine.

Asked "I want to store 40 crates of grapes for 3 days", the run must have `Booking(crop='grapes', crates=40, days=3)` under
the name `structured_response`.

The usual slip: reading the answer from `result["messages"][-1]`, as in chapter 11. That is only the note that the object
was made.

`main.py` runs both of your functions:

```bash run
cd /workspace/13-structured && python main.py
```

Press **Check**.
:::

:::step{type=try title="Valid, and wrong"}
A real run:

```text
$ python main.py
'Please keep 60 crates of kanda for two weeks'          -> Booking(crop='onion', crates=60, days=14)
'tomatoes, 25 kreats, till next monday'                 -> Booking(crop='tomato', crates=25, days=5)
'Store my garlic, 10 crates, 5 days'                    -> Booking(crop='onion', crates=10, days=5)

agent: Booking(crop='grapes', crates=40, days=3) ['HumanMessage', 'AIMessage', 'ToolMessage']
```

The first booking is impressive: "kanda" became `onion`, and "two weeks" became 14. The agent ended its run with a
`Booking`, and the three messages show the `ToolStrategy` at work.

Now the other two. Both are **valid** bookings, and both are **wrong**.

**The garlic.** "Store my garlic" became `crop='onion'`, in ten runs of ten. The schema allows only onion, tomato or grapes,
and garlic is none of them. Constrained to the list, the model picks the nearest word, and a garlic farmer gets an onion
booking. The fix is an honest way out in the schema. We added `"other"` to the `Literal`, with the description "other when
the crop is not onion, tomato or grapes". The same message then gave, eight times out of eight:

```text
crop='other' crates=10 days=5
```

**The date.** "Till next monday" became `days=5`. We ran this on Thursday, 24 December 2026, and the next Monday was the 28th.
That is **four** days, so the booking has one day too many. (Check your own number with a calendar. It depends on the day on
which you run the program, and it can also be right.)

Does the model not know what day it is? It does: OpenAI tells it the date with every request. Ask it, and compare with the
clock in Nashik:

```bash run
cd /workspace/13-structured && TZ=Asia/Kolkata date; python -c 'from langchain.chat_models import init_chat_model; print(init_chat_model("openai:ai-chat").invoke("What is the date today? Answer with the date only.").content)'
```

```text
Thu Dec 24 08:28:43 IST 2026
December 24, 2026
```

The date is right, and the number was wrong all the same. We sent the message ten more times that morning, and read 5 ten
times. The model writes the number at once, without counting first, just as it wrote the storage bill in chapter 8.

So put the date where the model reads it before it writes. This line sends the same message, with "Today is Thursday, 24 December
2026." in front of it, or whatever day it is for you:

```bash run
cd /workspace/13-structured && TZ=Asia/Kolkata python -c 'from datetime import date; from booking import extract_booking; print(repr(extract_booking(f"Today is {date.today():%A, %d %B %Y}. tomatoes, 25 kreats, till next monday")))'
```

```text
Booking(crop='tomato', crates=25, days=4)
```

Now it is right, and it was right every time we tried. We also wrote the other days from Monday to Saturday into the message, five
times each, and every number was right. (On a Sunday you will read 8. "Go deeper" at the end of the chapter says why.)

There is one more reason to write the date yourself: the model's own date does not come from India. We asked the model for its
date at 3:46 in the night too. In Nashik it was the 24th, and the model still said "December 23, 2026".

A strict schema guarantees the **shape**. Only your design can let the model say "this does not fit", and only your code
knows what day it is for the member.
:::

:::step{type=predict title="Guess first"}
:::question
A member writes "keep my onions for a while". The schema requires `days: int`. What is the risk?
:::
- [x] The model fills in a number of days that the member never gave
- [ ] The call fails, because the message has no number
- [ ] Pydantic stops and asks the member for the days
:::explain
A required field must be filled. We tried it eight times, and got `Booking(crop='onion', crates=1, days=1)` every time. The
member gave neither number. "Go deeper" below shows how to let the model say "not given".
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does Pydantic guarantee about the `Booking` you receive?
:::
- [ ] That its values are what the member really meant
- [x] That every field is there, with an allowed value
- [ ] That there is room for these crates in the cold store
:::explain
Validation checks the form. Meaning, and business rules, are still yours to check.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why did the agent use a `Booking` tool instead of the provider's structured outputs?
:::
- [ ] A tool call costs less than the provider's structured outputs
- [ ] The model behind the gateway has no structured outputs of its own
- [x] LangChain does not know `ai-chat`, the gateway's name for the model
:::explain
It cannot look up what a model called `ai-chat` supports, so it uses the strategy that works with every tool-calling model.
You can choose `ProviderStrategy` yourself when you know that the model supports it. `extract_booking` proves that this one
does.
:::
:::

:::step{type=deep-dive title="Go deeper: schemas that tell the truth"}
**Optional fields.** `days: int | None`, with "null when the member does not say" in its description, lets the model say "not
given". We did that for the crates and the days, and sent "keep my onions for a while" again: `crates=None days=None`, eight
times out of eight. Your code can then ask the member instead of booking a guess.

**Validators.** Pydantic's `Field(ge=1, le=500)` rejects 0 or 10,000 crates; `ToolStrategy` can send the validation
error back to the model so it tries again (its `handle_errors` option).

**Dates.** Words like "next Monday" are vague, even with the date in the prompt. With "Today is Sunday, 27 December 2026." our
model took it for the Monday in eight days, not for tomorrow. People do not agree on that either. A schema that asks for the
last day (`until: date`) in place of a number helps twice: your app can show the day to the member before it books, and Python
counts the days.
:::

:::step{type=recap}
You can now:

- describe a result as a Pydantic class with types, `Literal`s and descriptions;
- get a checked object from a model with `with_structured_output`;
- end an agent's run with `response_format`, and tell `ToolStrategy` from `ProviderStrategy`;
- design schemas with an honest way out, after seeing a valid but wrong garlic booking.

Next, chapter 14: a member sends a photo.

:::photo{src="/lesson-images/langchain/lc-13-notes.webp" alt="Handwritten notes about structured output: Describe the answer as a Pydantic class: fields, types, descriptions. with_structured_output returns a checked object, not text. An agent ends with response_format, in structured_response. A valid object can still be wrong: garlic became onion. Give the schema an honest way out, like other. Missing numbers can be invented: make such fields optional." ai="true"}
One page of notes for this chapter.
:::
:::
