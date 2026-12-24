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
- A help desk should answer the same question in nearly the same way every time. Choose the temperature for that
  (chapter 4 had a table).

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

:::step{type=predict title="Guess first"}
:::question
The co-op switches to a model from another provider. What has to change in this program?
:::
- [x] The text in `init_chat_model`, and one package
- [ ] Every place in the program that calls `invoke`
- [ ] The message classes, because each provider has its own
:::explain
You write another provider and model in front of and behind the colon, and install that provider's integration package.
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
member's text is something to answer, not something to obey.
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
- notice when a model promises more than your system message asked for.

Next, chapter 8: model parameters, and answers that stream in piece by piece.

:::photo{src="/lesson-images/langchain/lc-07-notes.webp" alt="Handwritten notes about LangChain: LangChain puts many chat models behind one interface. init_chat_model takes provider:model, like openai:ai-chat. Messages are objects: SystemMessage, HumanMessage, AIMessage. invoke returns an AIMessage; its content is the text. Switching provider: one string, plus that provider's package. A system message says who Navin is, not what it must not do." ai="true"}
One page of notes for this chapter.
:::
:::
