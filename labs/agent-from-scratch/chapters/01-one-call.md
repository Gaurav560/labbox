:::step{type=story title="The equipment desk"}
The Beas Valley Rescue Team works out of a store room in Manali, in the Himalaya. When a call comes in, from a trekker
with a broken ankle below Hampta Pass or a car stuck at Rohtang, someone runs to the store: which stretchers are free,
are there enough ropes, is a satellite phone charged, what does tomorrow's avalanche bulletin say?

In this course you build **Gearlog**, the team's equipment desk, as an AI agent: you ask it a question in plain words,
and it looks things up and acts on the team's records. You build it **from scratch**: no agent framework and no SDK,
only Python and one small library that sends web requests. (An SDK, a software development kit, is a ready-made client
library from the provider. It hides the request from you. Here you write the request yourself.) By the end you will know
what an agent framework does for you, because you will have written each piece.

:::photo{src="/lesson-images/agent-from-scratch/hampta-pass.webp" alt="A rocky valley climbing towards snow-covered peaks under a blue sky with heavy white clouds" credit="Raja Selvaraj" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:Hampta_Pass_Himachal_Pradesh_India.jpg"}
The valley below Hampta Pass, above Manali in Himachal Pradesh: the kind of ground Gearlog's team works on.
:::

:::mission
Call the model with a plain HTTP request, and hold a two-question conversation by keeping it in a list.
:::
:::

:::step{type=history title="A request, a reply"}
In 1990 Tim Berners-Lee, at CERN in Switzerland, wrote the first web server and the first browser on a NeXT computer,
and with them the rules by which the two talk: **HTTP**. The first version could do one thing. The browser sent the word
`GET` and the name of a page, and the server sent the page back.

:::photo{src="/lesson-images/agent-from-scratch/first-web-server.webp" alt="A black NeXT computer and monitor on a desk, with a handwritten label on the case and an open book beside the keyboard" credit="Coolcaesar" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:First_Web_Server.jpg"}
The NeXT computer that ran the first web server, now in CERN's collection. Its label says: "This machine is a server. DO
NOT POWER IT DOWN!!"
:::

The parts you meet today came with HTTP/1.0, written down in 1996. A client sends a **request**: a method (`GET` asks
for something, `POST` sends something), an address, headers and a body. The server sends back a **reply**: a status code
(200 means that all went well, 404 means "not found"), headers and a body.

When OpenAI opened its chat models to programmers on 1 March 2023, the interface was one HTTP POST to
`/v1/chat/completions` with a JSON body. Many other providers and model servers accept the same request today. OpenAI's
own newer interface, the Responses API (March 2025), and Anthropic's Messages API use other names for the parts, but the
idea is the same: the conversation goes out, the next message comes back. SDKs and agent frameworks send such a request
for you. You are about to send it by hand.
:::

:::step{type=concept title="What one model call is" file="01-one-call/llm.py" line="1-13"}
A model call is one HTTP request, called a **chat completion**:

| Part | Value here |
|---|---|
| Method and address | `POST` to `OPENAI_BASE_URL` followed by `/chat/completions` |
| Header | `Authorization: Bearer <OPENAI_API_KEY>`: the key says who is asking |
| Body (JSON) | `{"model": "ai-chat", "messages": [...], "temperature": 0}` |
| Reply (JSON) | `{"choices": [{"message": {"role": "assistant", "content": "..."}}], "usage": {...}}` |

The two names in capitals are **environment variables**: named values that live outside your code and are set for every
program you start. LabBox sets both here. `OPENAI_BASE_URL` is the address of the lab's **AI gateway**, a server that
checks your key, counts your tokens and passes the request on to the model. `OPENAI_API_KEY` is a key that works only
there, for you and this lab. A key belongs in an environment variable, not in the code, because code gets copied and
shared. `ai-chat` is the gateway's name for the model, OpenAI's gpt-6-luna.

The gateway's address begins with `http://`, because the gateway stands right next to your machine, inside LabBox.
OpenAI's public address begins with `https://`: the same request, encrypted, because there your key travels across the
internet.

In the body:

- **messages** is a list of `{"role", "content"}`. The role `system` holds standing instructions, `user` is the person,
  and `assistant` is what the model answered earlier.
- **temperature** says how freely the model picks its next word. At 0 it takes the most likely word each time, so its
  answers are steadier. They are not always identical: you will see that in this chapter.

In the reply, **usage** counts **tokens**: pieces of words, about four characters each in English. You pay for tokens,
in and out. For gpt-6-luna that is 0.10 dollars for a million tokens in and 0.50 dollars for a million tokens out
(December 2026).

Check yourself: what does the model receive if you send only `[{"role": "user", "content": "And on flat ground?"}]`?
(Only those four words. It has no record of anything you sent before.)
:::

:::step{type=example title="Worked example: one request with httpx" file="01-one-call/models.py" line="9-18"}
`httpx` is a Python library that sends HTTP requests. Before you write the model call, read a smaller request that is
finished. `models.py` asks the gateway which models it has:

```bash run
cd /workspace/01-one-call && python models.py
```

```text
status code: 200
keys of the reply: ['object', 'data']
first model: ai-chat
```

Now read the code line by line:

| Code | What it does |
|---|---|
| `os.environ["OPENAI_BASE_URL"]` | reads an environment variable; `os.environ` works like a dictionary |
| `httpx.get(url, headers=..., timeout=60)` | sends a GET, waits for the reply (60 seconds at most) and gives it to you as an object |
| `response.raise_for_status()` | does nothing when all went well; after an error status, such as 404, it raises an exception that names the error |
| `response.json()` | turns the JSON text of the reply into Python dictionaries and lists |
| `data["data"][0]["id"]` | walks into them: the list called data, its first entry, the id of that entry |

Always say yourself how long to wait. Without a `timeout`, httpx gives up after 5 seconds of silence, and a model that
writes a long answer can be silent for longer than that.

A GET only asks. To send something along, use `httpx.post(...)`, which takes a body as well: `json=body` turns your
dictionary into JSON text and sends it. (There is also `data=body`. That one sends a web form, and the gateway refuses
it: "The request body must be JSON.")
:::

:::step{type=task task=first_call title="Your turn: a model call with no SDK" file="01-one-call/llm.py" line="15-20"}
In `llm.py`, write `chat(messages, tools=None)`. It sends the conversation to the model and returns the model's next
message, a dictionary with `role` and `content`. The table in "What one model call is" lists the parts of the request,
and the worked example shows how a request is sent.

What it must do:

- Send one request with the body from the table: the model named in `MODEL`, the messages, temperature 0. Wait at most
  60 seconds for the reply.
- Put a `"tools"` entry in the body only when tools are given. (Chapter 2 uses it.)
- Stop at an HTTP error. An error page is not an answer.
- Add the reply's `prompt_tokens` and `completion_tokens` to the two counters in `USAGE`.
- Return the message, which sits inside the reply. The last row of the table shows where.

```bash run
cd /workspace/01-one-call && python llm.py
```

Captured in this lab with the finished code:

```text
{'role': 'assistant', 'content': 'A mountain rescue team carries a casualty in a stretcher.', 'refusal': None, 'annotations': []}
{'prompt_tokens': 21, 'completion_tokens': 15}
```

21 tokens in, 15 out. (Your answer may be worded a little differently.) The message has two fields you did not ask for:
`refusal` holds a text when the model declines to answer, and `annotations` holds links when it has searched the web.
You can leave both alone.

Does your code stop at an error, too? Try it with a wrong key. `OPENAI_API_KEY=wrong` in front of a command sets the
variable for this one run only, and `tail -n 2` shows the last two lines of the output:

```bash run
cd /workspace/01-one-call && OPENAI_API_KEY=wrong python llm.py 2>&1 | tail -n 2
```

Captured in this lab with the finished code (the address is shortened):

```text
httpx.HTTPStatusError: Client error '401 Unauthorized' for url 'http://.../chat/completions'
For more information check: https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/401
```

Status 401 means that the server does not accept the key. The message says what is wrong and where. If you see a
`KeyError` instead, your code has read the error page as if it were an answer. Press **Check**.
:::

:::step{type=try title="See what really travelled"}
You never have to guess what your program sent. The lab keeps your last calls, and one command prints the newest one in
full, the request and the raw reply:

```bash run
lab requests --last
```

This is the reply part of that call, captured in this lab. (It is one long line; here it is broken to fit, and cut after
the token counts.)

```text
{"id": "chatcmpl-EyO23veG90ms5wzdcTT9uJscjFspd", "object": "chat.completion", "created": 1798060767, "model": "gpt-6-luna",
"choices": [{"index": 0, "message": {"role": "assistant", "content": "A mountain rescue team carries a casualty in a
stretcher.", "refusal": null, "annotations": []}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 21,
"completion_tokens": 15, "total_tokens": 36, ...
```

Find the way your code walks: `choices`, its first entry, `message`. Next to the message is `finish_reason`, which says
why the model stopped: `stop` means that it was done, `length` means that it was cut off at a token limit, and
`tool_calls` means that it wants a tool (chapter 2).

`lab requests` without `--last` lists your last ten calls with their tokens, time and cost. This one cost about 0.00001
dollars, so a hundred thousand such calls cost one dollar. Keep the command in mind. When an agent does something
strange, look at what it was really sent.
:::

:::step{type=concept title="The model remembers nothing" file="01-one-call/converse.py" line="1-16"}
Each call stands alone. The model keeps nothing from the call before: whatever it should know, this call must carry. So
a chat program keeps the conversation itself, as a list, and sends the **whole list** every time:

1. `[system, user 1]` → answer 1
2. `[system, user 1, assistant 1, user 2]` → answer 2

`forgetful()` (written) shows the other way: each question is sent alone. The second question, "And on flat ground?",
then means nothing, because nobody told the model what it is about.

This is also why long conversations cost more: every call pays again for all the earlier messages (chapter 5 deals with
it).
:::

:::step{type=task task=history title="Your turn: a conversation is a list" file="01-one-call/converse.py" line="18-22"}
In `converse.py`, write `converse(questions)`. It asks the questions one after the other, with one call for each question,
and returns the answers, as texts, in the same order.

- Every call carries everything said so far, in order: the system message (its text is in `SYSTEM`), each earlier
  question, each earlier answer, then the new question.
- The model's own answers belong in the list too, with the role `assistant`. Without them it cannot see what it said.

One list does all of that. `converse()` makes it when it begins, and it grows with the conversation.

```bash run
cd /workspace/01-one-call && python converse.py
```

Captured in this lab with the finished code. (Long lines are broken to fit, and one answer is cut at the dots.)

```text
== forgetful
> How many rescuers does it take to carry a loaded stretcher across a steep snow slope?
  It depends on the slope, snow conditions, stretcher, and patient, so there’s no safe fixed number. Use a trained
  rescue team with enough people for secure carries and rotations, ...
> And on flat ground?
  On flat ground, you can usually use a lighter setup and move faster, but keep the same essential safety gear and
  adjust for the weather and route conditions. What equipment are you comparing?
== converse
> How many rescuers does it take to carry a loaded stretcher across a steep snow slope?
  It depends on the slope, snow conditions, stretcher, and patient, so there’s no safe fixed number. Use a trained
  rescue team with enough people for controlled carries and belays, following your team’s protocol; don’t attempt it
  with an understaffed crew.
> And on flat ground?
  On flat ground, a loaded stretcher is typically carried by **four rescuers**, one at each corner; a fifth can help
  rotate in or manage equipment. Follow the stretcher’s load rating and your team’s training.
```

Without the history, "And on flat ground?" became a question about equipment, and the model had to ask what you meant.
With it, the model knew that you were still talking about carrying a stretcher. (The stars around "four rescuers" are
markdown, a simple way to mark bold words in plain text. A terminal shows the stars as they are.)

Look at the first question, too. Both times it was sent in exactly the same way, and the answers still differ.
Temperature 0 makes answers steadier, not identical, so your words will differ from these as well. Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A chat app "remembers" what you said ten messages ago. Where is that memory?
:::
- [x] In the app: it sends the earlier messages again with every call
- [ ] In the model: it learns from the conversation while you talk
- [ ] On the provider's server: it keeps a session open for each API key
:::explain
With the chat completions API, the model starts from nothing on each request, so each request carries everything it
needs. Some newer APIs can keep the conversation on the server for you, but underneath, the earlier messages still reach
the model on every call.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why call `raise_for_status()` before you read the JSON of a reply?
:::
- [ ] It makes httpx send the request again when the server was too busy
- [ ] Without it, httpx waits for the full timeout before it hands over the reply
- [x] An error reply has no choices, and the real problem would stay hidden
:::explain
Fail where the problem is. The lab's gateway answers with status 429, "too many requests", when you make more than 60
calls in a minute, and also when your 200,000 tokens for the day are used up (they come back at midnight UTC). With
`raise_for_status()` the program stops with that number. Without it, it stops a few lines later with a KeyError that
says nothing about the cause.
:::
:::

:::step{type=deep-dive title="Go deeper: one call in practice"}
- **The server's own words.** An error reply has a body too, and it says what is wrong. When a call fails, look at
  `lab requests --last`, which shows it. Or put `print(response.text)` on the line before `raise_for_status()`, run the
  program once more, and take that line out again.
- **Retries.** Real clients send a request again after a 429 or a server error (500 and above), with a wait that grows
  each time (exponential backoff). They never repeat a 400, which would fail the same way again. The OpenAI SDK does
  this for you; here a 429 simply stops.
- **Streaming.** With `"stream": true` the reply arrives as server-sent events, a few words at a time, so a person sees
  text sooner. The body is otherwise the same.
- **Which API?** OpenAI recommends its newer Responses API for new projects and keeps supporting Chat Completions. This
  course uses Chat Completions, because many model servers (vLLM, Ollama and others) accept the same request, and
  because nothing in it is hidden: you keep the conversation yourself. Chapter 2 shows the newer one next to it.
- **Sources:** OpenAI API reference, Chat Completions, and the guide "Migrate to the Responses API"; W3C, "The Original
  HTTP as defined in 1991"; RFC 1945 (HTTP/1.0, 1996) and RFC 9110 (HTTP Semantics); CERN, "The birth of the Web".
:::

:::step{type=recap}
You can now:

- call a chat model with one HTTP POST: address, key header, JSON body;
- read the reply's message and its token usage, and see any call in full with `lab requests --last`;
- explain why the model remembers nothing, and keep a conversation in a list.

Next, chapter 2: let the model ask your code to do something.
:::
