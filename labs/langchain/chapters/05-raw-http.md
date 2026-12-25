:::step{type=story title="What is actually sent?"}
Part 1 explained what happens inside a model. Part 2 is about calling one, and it starts with the simplest possible
way: no AI library at all. A hosted chat model, like the one behind Navin, is a **web API**: a program on another
computer that you use by sending it requests over the internet. (Models can also run on your own machine, behind local
servers like Ollama; the history below says more.)

Navin sends an **HTTP request** (the kind of message a browser sends to load a page) carrying some **JSON** (text in
the form of keys and values, like a Python dict), and a JSON answer comes back. Everything later in this course, the
OpenAI SDK, LangChain, agents, is built on that one request.

Knowing the raw request pays off for the rest of your career: when a library does something surprising, you can look
at what it really sent.

:::mission
Send Navin's first question to a real model with one HTTP POST, then read the answer out of the JSON reply.
:::
:::

:::step{type=concept title="One request, four parts" file="05-raw-http/http_call.py" line="9-16"}
Every chat call is a **POST** (the HTTP method for sending data, not just fetching a page) to
`<base URL>/chat/completions`, with:

| Part | Here | Why |
|---|---|---|
| URL | `os.environ["OPENAI_BASE_URL"] + "/chat/completions"` | Your lab machine talks to LabBox's gateway, which forwards to OpenAI |
| Header | `Authorization: Bearer <OPENAI_API_KEY>` | Who is asking (here a lab token, valid only at the gateway) |
| `model` | `"ai-chat"` | The gateway's name for the model (OpenAI's `gpt-6-luna`) |
| `messages` | a list of `{"role", "content"}` | The conversation: a **system** message with Navin's instructions, then the **user**'s question |

The **system** message is how you tell the model who it is and how to behave; the **user** message is what the member
typed. Later, **assistant** messages hold the model's own earlier answers.

A **header** is a line of extra information sent with the request; `Authorization` says who is asking. An
**environment variable** is a named setting the machine gives every program; your lab machine has both set: run
`echo $OPENAI_BASE_URL` in the terminal. The key is a lab token: the real OpenAI key never leaves the LabBox server.

:::diagram{name="lc-chat-request"}
The way of one request, there and back. The numbers of tokens come from the gateway's log of one run, so yours will differ a little.
:::

The conversation itself is a Python list of dictionaries. A help desk for train times would send this one:

```python
[{"role": "system", "content": "You answer questions about trains from Nashik. Be brief."},
 {"role": "user", "content": "When does the first train to Mumbai leave?"}]
```

**Tim Berners-Lee** invented the World Wide Web and its protocol, HTTP, at CERN between 1989 and 1991. Every call to a
model in this course is one of his HTTP requests.

:::photo{src="/lesson-images/langchain/tim-berners-lee.webp" alt="Tim Berners-Lee in a dark suit, smiling, arriving at a formal event" credit="Paul Clarke" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ASir_Tim_Berners-Lee.jpg"}
Sir Tim Berners-Lee in London.
:::
:::

:::step{type=history title="From completions to chat"}
:::before{title="Text in, text out"}
OpenAI's API opened in **June 2020** with GPT-3 and one idea: send a piece of text, get its continuation. To build a
chat, every application glued the conversation into one long text in its own format.
:::

On **1 March 2023** OpenAI released the **Chat Completions API** with gpt-3.5-turbo: messages with roles (system, user,
assistant) instead of one blob of text. It was simple enough that many other providers and model servers, including the
local servers Ollama and vLLM, now offer an endpoint that accepts the same request, which is why one LangChain class can
talk to so many of them.

:::solved
**One shape for many models.** Learn this request once and you can read the traffic of almost any AI application.
:::

:::timeline
- **2020** The OpenAI API with GPT-3: completions.
- **2023** Chat Completions: messages with roles.
- **2024** Many servers accept the same request format.
:::
:::

:::step{type=example title="Worked example: a POST with httpx" file="05-raw-http/http_call.py" line="9-14"}
`httpx` is a modern Python HTTP client (LangChain needs it too, so it is already installed). Posting JSON with a header
looks like this (a different API, only to read):

```python
response = httpx.post("https://example.org/api/orders",
                      headers={"Authorization": "Bearer abc123"},
                      json={"crop": "onion", "crates": 40},     # httpx turns the dict into JSON
                      timeout=60)
response.raise_for_status()                                       # an HTTP error becomes an exception
data = response.json()                                            # the JSON reply as a dict
```

- `headers=` takes a dictionary of extra lines. `Bearer` means "whoever carries this key may come in"; one space and the
  key follow it.
- `json=` takes the body as a Python dictionary and sends it as JSON.
- `timeout=60` gives up after 60 seconds without an answer, instead of waiting for ever.
- `raise_for_status()` does nothing when all is well. When the server answered with an error code, such as 401 (wrong
  key) or 429 (too many requests), it stops your program with a clear message. Without it, your code would go on and look
  for an answer that is not there.

The order comes back with more inside it, one thing in another:

```python
data = {"id": 17, "lines": [{"crop": "onion", "weight": {"kg": 2000}}]}
data["lines"][0]["weight"]["kg"]      # 2000
```

Read such a path from left to right: `["lines"]` takes the list, `[0]` its first entry (a list needs a position, not a
name), then `["weight"]`, then `["kg"]`. At every step ask yourself: is this a dictionary or a list?
:::

:::step{type=task task=send_request title="Your turn: send the request" file="05-raw-http/http_call.py" line="12-14"}
Write the first part of `ask(question)`, up to the line that sets `reply`. `url` and `key` are already read from the
environment variables. One POST request must leave your program, and this is what must be in it:

| Part | What the gateway must receive |
|---|---|
| Address | `url` |
| Header `Authorization` | the word `Bearer`, one space, then `key` |
| `model` in the JSON body | `ai-chat` |
| `messages` in the JSON body | two messages, in this order: |
| first message | role `system`, with the text in `SYSTEM` |
| second message | role `user`, with the member's `question` |

After the call:

- `reply` holds the JSON that came back, as a Python dictionary.
- If the gateway answered with an error code, `ask` stops with an exception. An error must not pass for an answer.

`ask` still returns an empty text at the end. That is the next task.

The usual slips:

- Writing `Bearer` without the space after it: the gateway then rejects the key.
- Putting the user message first: the system message must come first.
- Giving the body to httpx as `data=`. That sends a form, like an old web page does, not JSON.

See it work before you press Check. `ask` prints nothing yet, so look at what left your program and what came back.
`lab requests --last` shows the last call, as the gateway saw it:

```bash run
cd /workspace/05-raw-http && python -c 'from http_call import ask; ask("When is the co-op office open?")' && lab requests --last
```

You should see your own request with its two messages, and below it a response with the model's answer inside. If the
program stops with an error instead, look for the line with `HTTPStatusError`. `401 Unauthorized` means that something is
wrong with the `Authorization` header. `400 Bad Request` means that the gateway cannot use the JSON body.

Press **Check**.
:::

:::step{type=task task=read_answer title="Your turn: read the answer" file="05-raw-http/http_call.py" line="15-16"}
Your request comes back as a dictionary with a lot in it. This is its shape, with the less important parts left out:

```json
{
  "id": "chatcmpl-...",
  "model": "gpt-6-luna",
  "choices": [
    {"index": 0, "message": {"role": "assistant", "content": "the answer, as text"}, "finish_reason": "stop"}
  ],
  "usage": {"prompt_tokens": 60, "completion_tokens": 26, "total_tokens": 86}
}
```

Make `ask` return only the text of the answer. Nothing around it: the member wants to read a sentence, not a dictionary.

The usual slips:

- Returning too early, for example the whole reply or the first choice. Then a dictionary is printed.
- Forgetting that `choices` is a list. `TypeError: list indices must be integers or slices, not str` is Python's way to
  say that a list needs a position.

```bash run
cd /workspace/05-raw-http && python main.py
```

Then look at exactly what went over the wire, as the gateway saw it:

```bash run
lab requests --last
```

Press **Check**.
:::

:::step{type=try title="An honest answer, and a guess"}
A real run (the model's wording changes from run to run, so yours will differ a little):

```text
$ python main.py
I don’t have the co-op office hours. Please call the Pimpalgaon Farmers’ Cooperative to check when it’s open.
$ lab requests --last
2026-12-23 21:28:17 UTC  ai-chat -> openai/gpt-6-luna  60 in, 30 out

--- request ---
{"model": "ai-chat", "messages": [{"role": "system", "content": "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words."}, {"role": "user", "content": "When is the co-op office open?"}], "max_tokens": 1024}

--- response ---
{"id": "chatcmpl-EyOAaPdMeLQZtVcxfO36SYoMt33hg", "object": "chat.completion", "created": 1798061296, "model": "gpt-6-luna", "choices": [{"index": 0, "message": {"role": "assistant", "content": "I don\u2019t have the co-op office hours. Please call the Pimpalgaon Farmers\u2019 Cooperative to check when it\u2019s open.", "refusal": null, "annotations": []}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 60, "completion_tokens": 30, "total_tokens": 90, ...}, ...}
```

(The last line is shortened with "...". `\u2019` is JSON's way to write the curly apostrophe ’.) Three things to notice:

1. The gateway added `"max_tokens": 1024`: a ceiling on every answer, so no lab can run up a huge bill by accident.
2. `usage` counts **60** tokens in. Chapter 2's `count_tokens` gives 42 for the system message and 8 for the question:
   50. The other 10 are the marks around the two messages (4 for each message, 2 for the request), and they are paid for
   too.
3. Read the answer. **Nobody told Navin the office hours.** The system message has none. The model noticed that, and said
   so. That is the best it can do: it knows what it was trained on and what you send, and nothing else.

It does not always notice. Ask which papers a member needs for a crop loan:

```bash run
cd /workspace/05-raw-http && python -c 'from http_call import ask; print(ask("Which papers do I need to bring for a crop loan?"))'
```

```text
Bring your Aadhaar card, PAN card, land ownership or lease papers, and recent land records (7/12 and 8A extracts). Also bring bank passbook details and passport-size photos; the cooperative may ask for extra papers depending on your crop and loan.
```

Nobody told Navin that either, but this time it answered. The list is what a bank in India usually asks for. We asked ten
more times, and all ten lists had an Aadhaar card, a PAN card, land papers and a bank passbook.

The co-op's own rule book, which Navin reads in chapter 17, has a shorter list: the 7/12 land record (Maharashtra's
official page about a piece of land and who farms it), the member's passbook, and an **estimate of the season's costs**.
None of our ten lists had that estimate, and all of them asked for a PAN card, which the co-op does not want. A member who
follows Navin's list has to come back a second time. And the guess sounds just as sure as a fact. Chapter 9 deals with
that.
:::

:::step{type=predict title="Guess first"}
:::question
You leave out the system message and send only "When is the co-op office open?". What comes back?
:::
- [ ] An error, because a chat request needs a system message
- [x] Sometimes invented opening hours, sometimes a question back to you
- [ ] The same answer as before: the gateway remembers Navin
:::explain
The system message is the only place where the model learns that it is Navin. We sent the bare question twenty times. Ten
times the model invented opening hours, eight different ones, such as "Monday to Friday, 8:30 a.m. to 4:30 p.m." The other
ten times it asked which co-op we mean, or said that it has no hours. None of the invented ones is right for our co-op.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where is the answer text in a chat completion reply?
:::
- [ ] `reply["message"]["content"]`
- [ ] `reply["choices"]["message"]["content"][0]`
- [x] `reply["choices"][0]["message"]["content"]`
:::explain
`choices` is a list, because you can ask for several answers at once; usually there is one. So the position `[0]` comes
right after `["choices"]`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the lab machine have a lab token instead of the real OpenAI key?
:::
- [x] The real key stays on the server, and use can be limited
- [ ] OpenAI gives out one key per computer, and yours has none yet
- [ ] A short token makes every request travel a little faster
:::explain
The gateway checks the token, applies budgets, then calls OpenAI with the real key on the server.
:::
:::

:::step{type=deep-dive title="Go deeper: the raw API in production"}
**Errors.** A `429` means too many requests (rate limit); a `401`, a bad key; a `400`, a request the API cannot accept (a
wrong field, or more tokens than the window holds). `raise_for_status()` turns each into an exception your code must
handle.

**Your own limits.** Every call in this course goes to a real model and costs real money, so the gateway gives each
learner two limits: **60 calls a minute** and **200,000 tokens a day**, for all courses and the tutor together. One run of
this chapter's `main.py` takes about 85 tokens. `lab requests` lists your last ten calls and shows how many tokens you have
used today. Over a limit, the gateway answers with a `429`: after the first one a few seconds of waiting help; the daily
count starts again at midnight UTC, which is 5:30 in the morning in India. **Check** never calls a real model, so it works
even when your tokens are used up.

**finish_reason.** `stop` means the model ended its answer; `length` means it hit `max_tokens` mid-sentence. Check it
before showing an answer.

**Timeouts.** Answers can take many seconds. A timeout (here 60 seconds) keeps one slow call from hanging a whole web
request.
:::

:::step{type=recap}
You can now:

- describe a chat completion request: URL, key, model and messages;
- send one with httpx and read the answer out of the JSON;
- read the gateway's log of a real request and its usage;
- tell an answer the model knows from one it guessed.

Next, chapter 6: the same call with the official OpenAI Python SDK.

:::photo{src="/lesson-images/langchain/lc-05-notes.webp" alt="Handwritten notes about calling a model over HTTP: A hosted chat model is a web API: an HTTP POST, JSON in and out. The body names the model and lists the messages. The system message comes first; the user message follows. The answer is at choices[0].message.content. Usage counts every token, formatting included. Nobody told the model the office hours: it guessed." ai="true"}
One page of notes for this chapter. (It was drawn with an earlier model, which guessed the office hours. Today's model
says that it does not have them, and guesses about other things.)
:::
:::
