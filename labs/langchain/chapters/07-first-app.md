:::step{type=story title="One interface for every model"}
Chapters 5 and 6 talked to one provider's API. The co-op's IT volunteer asks a fair question: "What if next year a
cheaper model comes out from another company, or we want to run one on our own computer?" With the OpenAI SDK, the calls
would have to be rewritten for every provider whose API is different.

**LangChain** answers that. Chat models from OpenAI, Anthropic, Google, Mistral, or one running locally, all sit behind
the same **interface** (the same method names and the same kinds of objects in and out): `model.invoke(messages)` in,
an `AIMessage` out. Messages are objects, not dictionaries. And everything the rest of this course builds, agents,
tools, memory, retrieval, is written once and does not care which of those models answers.

:::mission
Create Navin's chat model with `init_chat_model`, then ask a question with a system message and a human message as
objects.
:::
:::

:::step{type=history title="LangChain: from a side project to 1.0"}
:::before{title="Glue code, again and again"}
In 2022 every team building on GPT-3 wrote the same glue: prompt templates, calling the API, parsing the answer,
remembering the conversation, calling tools. Each team's version was a little different, and none could switch models.
:::

In **October 2022**, a month before ChatGPT, Harrison Chase released **LangChain** as an open-source Python project: a
toolbox of building blocks for applications on language models. It was one of the fastest-growing open-source projects of
2023, and LangChain became a company that year. The library was split into a small core (`langchain-core`), one package
per provider (`langchain-openai`, ...), and the main package. **LangChain 1.0**, released in **October 2025**, focused it
on agents built on LangGraph, with `init_chat_model` and `create_agent` at the centre. This course uses **1.7** (the lab
has langchain 1.7.1).

:::solved
**Swap the model, keep the program.** One interface for dozens of providers, and the same building blocks on top.
:::

:::timeline
- **2022** LangChain released (Python).
- **2023** LangChain the company; the JavaScript version.
- **2025** LangChain 1.0: agents first.
:::
:::

:::step{type=concept title="init_chat_model: provider, colon, model" file="07-first-app/app.py" line="8-11"}
`init_chat_model` builds the right object from a short text. Here is one for a program that writes verses, with a model
that runs on your own computer (only to read, this lab has no such model):

```python
from langchain.chat_models import init_chat_model

poet = init_chat_model("ollama:llama3.2", temperature=1.0)   # a ChatOllama
```

The part before the colon names the **provider**. LangChain then uses that provider's **integration package**, the small
package that connects LangChain to one kind of model. The part after the colon is the model's name, as the provider knows
it. Settings such as the temperature follow as named arguments.

| Before the colon | Package it needs | What you get |
|---|---|---|
| `openai` | `langchain-openai` (installed in this lab) | a `ChatOpenAI` |
| `anthropic` | `langchain-anthropic` | a `ChatAnthropic` |
| `google_genai` | `langchain-google-genai` | a `ChatGoogleGenerativeAI` |
| `ollama` | `langchain-ollama` | a `ChatOllama` |

If a package is missing, LangChain says which one: `ImportError: Initializing ChatAnthropic requires the
langchain-anthropic package.` Our gateway speaks OpenAI's language, so for Navin the provider is `openai`, and the model's
name is the gateway's name for it. Like the SDK, a `ChatOpenAI` reads `OPENAI_BASE_URL` and `OPENAI_API_KEY` from the
environment by itself.

| Part 2 so far | Chapter 5 (HTTP) | Chapter 6 (SDK) | Chapter 7 (LangChain) |
|---|---|---|---|
| Who builds the JSON | you | the SDK | LangChain, then the SDK |
| Messages | dictionaries | dictionaries | objects |
| Switch provider | rewrite | rewrite | change one string, install that provider's package |
:::

:::step{type=task task=chat_model title="Your turn: Navin's chat model" file="07-first-app/app.py" line="8-11"}
`chat_model()` returns `None`. Make it return Navin's chat model:

- The provider is `openai`, and the model has the same name as in chapters 5 and 6: `ai-chat`.
- A help desk should answer the same question in the same way every time, as far as a model can do that. Choose the
  temperature that gives the steadiest answers (chapter 4 had a table).

You do not have to pass the address and the key. They are found in the environment.

The usual slips:

- A slash instead of the colon. LangChain then cannot tell the two parts apart: `ValueError: Unable to infer model
  provider for model='openai/ai-chat'.`
- Building the model without returning it.

See your model answer before you press Check. It has no instructions yet, so it does not know that it is Navin:

```bash run
cd /workspace/07-first-app && python -c 'from app import chat_model; print(chat_model().invoke("Say good morning in Marathi.").content)'
```

```text
शुभ सकाळ!
```

Press **Check**.
:::

:::step{type=concept title="Messages as objects" file="07-first-app/app.py" line="14-17"}
LangChain's message classes match chapter 5's roles:

| Class | Role in the request | Who writes it |
|---|---|---|
| `SystemMessage` | `system` | you: Navin's instructions |
| `HumanMessage` | `user` | the member |
| `AIMessage` | `assistant` | the model (what `invoke` returns) |
| `ToolMessage` | `tool` | your code, with a tool's result (chapter 10) |

Every chat model has the method `invoke`. You give it the conversation as a list, and it returns the model's `AIMessage`.
The poet from the last page would be asked like this:

```python
from langchain.messages import HumanMessage, SystemMessage

verse = poet.invoke([
    SystemMessage("You write one line of verse. No rhymes about rain."),
    HumanMessage("Write about the first morning of the grape harvest."),
])
```

`verse` is an object with several things inside:

| Attribute | Holds |
|---|---|
| `verse.content` | the text of the answer |
| `verse.usage_metadata` | the token counts |
| `verse.response_metadata` | the raw details: model name, finish reason and more |

You can also pass a plain text, `poet.invoke("Hello")`. LangChain turns it into one `HumanMessage`.
:::

:::step{type=task task=system_message title="Your turn: ask with a system message" file="07-first-app/app.py" line="14-17"}
`ask(model, question)` gets a chat model and a member's question, and returns an empty text. Make it ask the model and
return the answer:

- The model gets two messages, as objects: Navin's instructions (`SYSTEM`) as the system message, then the question as the
  member's message.
- Ask the model once for each question: every call costs money.
- `ask` returns only the text of the answer, a string.

The usual slips:

- Returning the whole reply. It is an `AIMessage`, so `main.py` would print
  `content='Welcome! ...' additional_kwargs={...}` instead of a sentence.
- Passing the two messages one after the other without square brackets. `invoke` wants one list.

```bash run
cd /workspace/07-first-app && python main.py
```

Press **Check**.
:::

:::step{type=try title="Navin introduces itself"}
A real run. Temperature 0 keeps the answers close to each other, not identical, so your words may differ a little:

```text
$ python main.py
ChatOpenAI
I can help with onion, grape and tomato growing, crop care, and cooperative services. Tell me what you need, and I’ll guide you or connect you with the right person.
```

`init_chat_model` built a `ChatOpenAI`, and the reply is friendly and short, as the system message asked.

But look at what Navin offers. It promises "crop care", and to connect the member "with the right person". Nobody gave it
that job. It cannot connect anyone with anybody, because all it can do is write text. And the co-op's rule book says that
the co-op gives no advice on sprays or doses. A system message says who Navin is; it does not say what Navin must **not**
do. Later chapters narrow that down: facts to answer from (chapter 9), tools that do the real work (chapter 12),
guardrails (chapter 24).
:::

:::step{type=example title="Examples in the prompt, and a chain" file="07-first-app/register.py" line="20-23"}
Two things that you will meet in many programs with LangChain, on one small job. The clerk at the counter writes every request
into a register, in a notation of his own:

| The member says | The register says |
|---|---|
| Please keep 40 crates of onions for 10 days. | `S/ONI/40/10` |
| What is the rate for tomatoes today? | `R/TOM` |
| I want a loan for 3 acres. | `L/3` |

Can the model do that? `register.py` is finished, and asks in three ways: with the rule in words, with the three examples from
the table, and with both.

**An example in a prompt** is a pair of messages that never took place: a question, and the answer as it should be. They stand
in front of the real question, and the model goes on in the same way. The usual name is **few-shot prompting**: a "shot" is one
example. It became known with the paper on GPT-3 in 2020.

**A chain** is a style of writing LangChain programs. You find it in most code and tutorials from the years 2023 to 2025:

```python
prompt = ChatPromptTemplate.from_messages([
    ("system", RULE),
    ("human", "Please keep 40 crates of onions for 10 days."), ("ai", "S/ONI/40/10"),    # an example
    ("human", "{message}"),                                                              # the real question
])
chain = prompt | chat_model() | StrOutputParser()
line = chain.invoke({"message": "What do onions bring at the market today?"})
```

- `ChatPromptTemplate` is a list of messages with gaps. `("human", "...")` is short for a `HumanMessage`, and `{message}` is a
  gap. `invoke` gets a dictionary that says what goes into it.
- `|` joins two parts: what comes out of the left one goes into the right one. The template gives messages. The model gives an
  `AIMessage`. `StrOutputParser` takes the text out of it.

So the last two lines do the same as these three:

```python
messages = prompt.invoke({"message": "What do onions bring at the market today?"})
reply = chat_model().invoke(messages)
line = reply.content
```

LangChain calls every such part a **runnable**: a thing with the methods `invoke`, `batch` and `stream`. A chain of runnables is
a runnable too, so the whole chain has these methods. `register.py` uses `batch`, which asks several questions at the same time.

```bash run
cd /workspace/07-first-app && python register.py
```

A real run (your lines will differ a little in the first two parts):

```text
the members write
    Can you store 25 crates of grapes for me? For two weeks.
    What do onions bring at the market today?
    I farm one and a half acres. Can I get a loan?
the rule alone
    Sgra25/2
    R/onions/market today
    L/loan/1.5 acres
three examples alone
    S/GRP/25/14
    R/ONI
    L/1.5?
the rule and three examples
    S/GRA/25/14
    R/ONI
    L/1.5
```

- **The rule alone** leaves too much open. Is it days or weeks? What does a loan look like, which has no crop?
- **Three examples alone** give the form at once. The model even turned two weeks into 14 days, because the example counted days.
  But what the examples do not show, it guesses: `GRP` for grapes, and in every second run `P/ONI`, with a P for "price".
- **Both together** were right each time, in all seven runs that we made. Say the rule, and show it.

Use examples when the **form** of an answer matters: a notation, a label from a fixed list, a tone. Their price is tokens, because
they travel with every call. And mind the curly brackets: in a template they always mean a gap. If an example should contain a
real one, write it twice, `{{` and `}}`. What a member types is safe, because it is put into the gap as it is.

This way of joining parts is called **LCEL**, LangChain Expression Language. It still works, and a chain of three parts is easy to
read. This course writes one call after the other instead, so that you can look at every result in between, and put an `if`
where you need one.
:::

:::step{type=concept title="A model on your own computer" file="07-first-app/app.py" line="8-11"}
Navin's model runs at OpenAI. Every question travels there, and every call has its price. There is another kind of model: an **open**
one. Its makers publish the learned numbers, the parameters of chapter 4, so that everybody can download the model and run it. Then no
question leaves the house, no call costs money, and it works without the internet.

**This one is for your own computer.** The machine of this lab has no way to the internet, so it cannot download a model. At home you
need three steps:

1. Install **Ollama** from ollama.com. It is a free program that downloads open models and runs them. Your programs reach it at the
   address `http://localhost:11434`, on your own computer.
2. Get a model, and LangChain's package for Ollama:

   ```bash
   ollama pull llama3.2                      # a download of 2.0 GB
   pip install langchain langchain-ollama
   ```

3. Change one line in `chat_model()`:

   ```python
   return init_chat_model("ollama:llama3.2", temperature=0)
   ```

`ask`, the messages and `main.py` stay as they are. This is what the provider in front of the colon is good for: a co-op that may not
send its members' questions to another company changes one line, and not its program.

What you get, and what you give up:

| | Navin's model, at OpenAI | `llama3.2`, on your computer |
|---|---|---|
| Who gets the questions | OpenAI | nobody else |
| The price of a call | by the token | electricity |
| Its size | OpenAI does not say | 3 billion parameters (GPT-3 in chapter 4 had 175 billion) |
| Languages | it answers in Marathi too | its makers name eight. Hindi is one of them, Marathi is not |
| How fast | a second or two | as fast as your computer. Without a strong graphics card you wait |

So expect more mistakes from the small one, and try it with your own questions before you trust it. If you choose another model, look at
its page on ollama.com first: only a model with the word `tools` there can use tools, and Navin needs that from chapter 10 on.
:::

:::step{type=predict title="Guess first"}
:::question
The co-op switches to a model from another provider. What has to change in this program?
:::
- [x] The text in `init_chat_model`, and one package
- [ ] Every place in the program that calls `invoke`
- [ ] The message classes, because each provider has its own
:::explain
You change the provider before the colon and the model after it, and you install that provider's integration package.
The rest of the program only knows the chat model interface. That is the whole point of LangChain's model layer.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `model.invoke(...)` return?
:::
- [ ] The text of the answer as a string, ready to print
- [x] An `AIMessage`, which holds the text, the token counts and more
- [ ] The JSON of the reply as a dictionary, as in chapter 5
:::explain
The message object keeps the text (`.content`) together with the token counts and the raw details. That is also why it can
go straight back into the list of messages for the next question.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where do you tell the model how to behave?
:::
- [ ] In the `HumanMessage`, in front of the question
- [ ] In the model's name, behind the colon
- [x] In a `SystemMessage`, first in the list
:::explain
The system message carries your instructions; the human message carries what the member typed. Keep the two apart: the
member's text is something to answer, not something to obey. (A text can give orders all the same. Chapter 24 shows one that does.)
:::
:::

:::step{type=deep-dive title="Go deeper: the model layer"}
**Batch and async.** Every chat model also has `batch([...])` (many questions in parallel) and `ainvoke` (for async
web servers), with no extra code.

**Configurable models.** `init_chat_model(configurable_fields=("model", "temperature"))` lets you choose the model per
call, useful for routing easy questions to a cheaper model.

**Packages.** `langchain-core` holds the interfaces (messages, chat models); each provider has its own small package. You
install only the providers you use.
:::

:::step{type=recap}
You can now:

- explain what LangChain adds on top of a provider's SDK;
- create a chat model with `init_chat_model("provider:model")`;
- send `SystemMessage` and `HumanMessage` objects and read the `AIMessage`;
- teach a model a form of answer, with a rule and a few examples in the prompt;
- read a chain, `prompt | model | parser`, and write the same as single calls;
- say how an open model runs on your own computer, and what you give up for it;
- notice when a model promises more than your system message asked for.

Next, chapter 8: model parameters, and answers that stream in piece by piece.

:::photo{src="/lesson-images/langchain/lc-07-notes.webp" alt="Handwritten notes about LangChain: LangChain puts many chat models behind one interface. init_chat_model takes provider:model, like openai:ai-chat. Messages are objects: SystemMessage, HumanMessage, AIMessage. invoke returns an AIMessage; its content is the text. Switching provider: one string, plus that provider's package. A system message says who Navin is, not what it must not do." ai="true"}
One page of notes for this chapter.
:::
:::
