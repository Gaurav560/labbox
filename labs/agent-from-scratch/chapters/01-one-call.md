:::step{type=story title="The equipment desk"}
The Beas Valley Rescue Team works out of a store room in Manali, in the Himalaya. When a call comes in, from a trekker
with a broken ankle below Hampta Pass or a car stuck at Rohtang, someone runs to the store: which stretchers are free,
are there enough ropes, is a satellite phone charged, what does tomorrow's avalanche bulletin say?

In this course you build **Gearlog**, the team's equipment desk, as an AI agent: you ask it a question in plain words,
and it looks things up and acts on the team's records. You build it **from scratch**: no agent framework, no SDK, only
Python and one HTTP client. By the end you will know exactly what every agent framework does for you, because you will
have written each piece yourself.

:::photo{src="/lesson-images/agent-from-scratch/hampta-pass.webp" alt="A rocky valley climbing towards snow-covered peaks under a blue sky with heavy white clouds" credit="Raja Selvaraj" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:Hampta_Pass_Himachal_Pradesh_India.jpg"}
The valley below Hampta Pass, above Manali in Himachal Pradesh: the kind of ground Gearlog's team works on.
:::

:::mission
Call the model with a plain HTTPS request, and hold a two-question conversation by keeping it in a list.
:::
:::

:::step{type=history title="A request, a reply"}
In 1990 Tim Berners-Lee, at CERN in Switzerland, wrote the first web server and browser on a NeXT computer, and with them
**HTTP**: a client sends a request (a method such as GET or POST, a URL, headers, a body) and the server sends back a
reply (a status code such as 200 or 404, headers, a body).

:::photo{src="/lesson-images/agent-from-scratch/first-web-server.webp" alt="A black NeXT computer and monitor on a desk, with a handwritten label on the case and an open book beside the keyboard" credit="Coolcaesar" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:First_Web_Server.jpg"}
The NeXT computer that ran the first web server, now in CERN's collection. Its label says: "This machine is a server.
DO NOT POWER IT DOWN!!"
:::

When OpenAI opened its chat models to programmers on 1 March 2023, the interface was a plain HTTP POST to
`/v1/chat/completions` with a JSON body, and almost every model provider has copied that shape since. Every SDK, every
framework and every agent you will meet sends that request underneath. You are about to send it by hand.
:::

:::step{type=concept title="What one model call is" file="01-one-call/llm.py" line="1-13"}
A chat completion is one HTTP request:

| Part | Value here |
|---|---|
| Method and URL | `POST` to `OPENAI_BASE_URL + "/chat/completions"` |
| Header | `Authorization: Bearer <OPENAI_API_KEY>` |
| Body (JSON) | `{"model": "ai-chat", "messages": [...], "temperature": 0}` |
| Reply (JSON) | `{"choices": [{"message": {"role": "assistant", "content": "..."}}], "usage": {...}}` |

In this lab, LabBox sets both variables: `OPENAI_BASE_URL` is the lab's AI gateway, and `OPENAI_API_KEY` is a key that
works only there, for you and this lab. `ai-chat` is the gateway's name for the model, gpt-4o-mini.

**Messages** are a list of `{"role", "content"}`: `system` (standing instructions), `user` (the person), `assistant`
(the model's earlier answers). **temperature** 0 asks for the most likely words each time, which makes answers steadier
(not identical: you will see the same question answered two ways in this chapter). **usage** counts the tokens: pieces
of words, about four characters each in English. You pay per token, in and out.

Check yourself: what does the model receive if you send only `[{"role": "user", "content": "And on flat ground?"}]`? (Only
those four words. It has no record of anything you sent before.)
:::

:::step{type=task task=first_call title="Your turn: a model call with no SDK" file="01-one-call/llm.py" line="15-20"}
In `llm.py`, write `chat(messages, tools=None)`:

1. The body: `{"model": MODEL, "messages": messages, "temperature": 0}`, plus `"tools": tools` when tools are given (chapter
   2 uses it).
2. `httpx.post(url, json=body, headers={"Authorization": "Bearer " + key}, timeout=60)`, with the URL and key from
   `os.environ`.
3. `response.raise_for_status()`, so an HTTP error stops here instead of looking like an answer.
4. Add the reply's `usage` counts to `USAGE`, and return `data["choices"][0]["message"]`.

```bash run
cd /workspace/01-one-call && python llm.py
```

Captured in this lab with the finished code:

```text
{'role': 'assistant', 'content': 'A mountain rescue team typically carries a casualty in a stretcher or rescue litter.', 'refusal': None, 'annotations': []}
{'prompt_tokens': 22, 'completion_tokens': 16}
```

22 tokens in, 16 out. Note the two extra fields, `refusal` and `annotations`: the reply carries more than you asked for,
which matters in chapter 2. Press **Check**.
:::

:::step{type=concept title="The model remembers nothing" file="01-one-call/converse.py" line="1-16"}
Each call is independent. The server keeps no conversation: whatever the model should know, the call must carry. So a
chat program keeps the conversation itself, as a list, and sends the **whole list** every time:

1. `[system, user 1]` → answer 1
2. `[system, user 1, assistant 1, user 2]` → answer 2

`forgetful()` (written) shows the other way: each question sent alone. The second question, "And on flat ground?", then
means nothing.

This is also why long conversations cost more: every call pays again for all the earlier messages (chapter 5 deals with
it).
:::

:::step{type=task task=history title="Your turn: a conversation is a list" file="01-one-call/converse.py" line="18-22"}
In `converse.py`, write `converse(questions)`: one `messages` list starting with the system message; for each question,
append it as `user`, call `llm.chat(messages)`, append the reply as `{"role": "assistant", "content": ...}`, and keep its
content. Return the replies.

```bash run
cd /workspace/01-one-call && python converse.py
```

Captured in this lab with the finished code:

```text
== forgetful
> How many rescuers does it take to carry a loaded stretcher across a steep snow slope?
  Typically, it takes at least four to six rescuers to safely carry a loaded stretcher across a steep snow slope, ...
> And on flat ground?
  On flat ground, equipment such as stretchers, first aid kits, and communication devices are essential for effective
  rescue operations. Additionally, ensuring proper footwear and hydration is crucial for team members.
== converse
> How many rescuers does it take to carry a loaded stretcher across a steep snow slope?
  Typically, it takes at least four rescuers to safely carry a loaded stretcher across a steep snow slope, ...
> And on flat ground?
  On flat ground, two to four rescuers are usually sufficient to carry a loaded stretcher, depending on the weight of
  the patient and the stretcher.
```

Without the history, "And on flat ground?" became a question about equipment and hydration. With it, the model knew what
"it" was. (The same first question got "four to six" once and "at least four" the other time: temperature 0 makes
answers steadier, not identical.) Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A chat app "remembers" what you said ten messages ago. Where is that memory?
:::
- [ ] In the model, which learns from the conversation
- [x] In the app, which sends the earlier messages again with every call
- [ ] On the provider's server, in a session
:::explain
With the chat completions API, the model is stateless: each request carries everything it needs. Some newer APIs can keep
state on the server, but underneath, the earlier messages still reach the model on every call.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why call `raise_for_status()` instead of reading the JSON straight away?
:::
- [ ] It makes the call faster
- [x] An error reply (a 429 or a 500) has no choices; without it the error would surface later as a confusing KeyError
- [ ] The gateway requires it
:::explain
Fail where the problem is. A 429 ("too many requests", the gateway allows 20 calls a minute) stops with its own name.
:::
:::

:::step{type=deep-dive title="Go deeper: one call in practice"}
- **Retries.** Real clients retry 429 and 5xx replies after a short wait that grows each time (exponential backoff), and
  never retry a 400, which will fail the same way again. The OpenAI SDK does this for you; here a 429 simply stops.
- **Streaming.** With `"stream": true` the reply arrives as server-sent events, a few words at a time, so a person sees
  text sooner. The body is otherwise the same.
- **Other providers.** Most model servers (vLLM, Ollama, many hosted APIs) accept this same request, which is why the
  shape is worth knowing by heart.
- **Sources:** OpenAI API reference, Chat Completions; RFC 9110, HTTP Semantics; CERN, "The birth of the Web".
:::

:::step{type=recap}
You can now:

- call a chat model with one HTTPS POST: URL, key header, JSON body;
- read the reply's message and its token usage;
- explain why the model remembers nothing, and keep a conversation in a list.

Next, chapter 2: let the model ask your code to do something.
:::
