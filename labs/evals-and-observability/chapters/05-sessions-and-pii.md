:::step{type=story title="Which trader was that?"}
A trader, Hetal Desai of Meghdoot Silks, calls the association: "Ledgerline gave me a wrong answer this morning, about my
invoice." You open Phoenix. Thousands of traces, and none of them says which trader or which conversation it belongs to:
your spans know the model and the tokens, not the person. And when you switch on the messages' content to read what was
actually said, every chat span carries the system prompt, which names Hetal's firm and her GSTIN, and inside every GSTIN
sits her PAN, her permanent account number with the tax department.

Two needs pull in opposite directions here. To debug and later to evaluate, you need to find a conversation and read it.
To be trusted with traders' data, you must not copy their PAN into every trace store your spans reach. This chapter does
both: ids on every span, so a conversation can be found; and the Collector masking personal data before spans leave the
lab, so it cannot be leaked from there.

:::mission
Put the conversation and trader ids on every span of a turn, through OpenTelemetry baggage; then switch on message
capture and make the Collector mask every PAN before spans reach Phoenix or the file.
:::
:::

:::step{type=concept title="Baggage: context that every span can read" file="05-sessions-and-pii/ledgerline/telemetry.py" line="12-21"}
The conventions have an attribute for the conversation, `gen_ai.conversation.id`, and you could set it on each span by
hand. But spans are created in many places (agent, tools, later libraries you did not write), and each would need the id
passed to it.

OpenTelemetry has a better tool: **baggage**, key-value pairs carried in the current context, like the current span. Put
the values in the baggage once, at the start of the work, and anything that runs inside can read them. An example from
another program, the one that uploads the traders' returns every month:

```python
ctx = baggage.set_baggage("returns.month", "2026-11")        # a new context with one entry; nothing has changed yet
ctx = baggage.set_baggage("returns.office", "Surat", ctx)    # one more entry, added to that context
token = context.attach(ctx)                                  # from here on it is the current context
try:
    upload_returns()                                         # everything in here can read both entries
finally:
    context.detach(token)                                    # the old context is back, also after an error
```

Anywhere inside, `baggage.get_baggage("returns.month")` gives the value, or `None` when nobody has set it.

Baggage is **not** an attribute: it does not appear on spans by itself. A **span processor** copies it: an object that the
TracerProvider calls each time a span starts (`on_start`) and ends. `on_start` gets the new span and the context it starts
in; hand that context to `get_baggage` as its second argument. `BaggageToAttributes` in `telemetry.py` is Ledgerline's span
processor, and `setup()` registers it first, so the ids are on every span before any exporter sees it.

The `detach` matters. Ledgerline is a web service: the next request may run on the same thread. A context left attached
would stamp the next trader's spans with this trader's conversation id.

**What may go into the baggage?** Baggage is made to travel. An HTTP client with OpenTelemetry instrumentation puts it into a header of
every request that it sends, so that the next service can go on with the same ids. Here is that header:

```bash run
cd /workspace/05-sessions-and-pii && python - <<'EOF'
from opentelemetry import baggage, propagate
ctx = baggage.set_baggage("ledgerline.trader_id", "T101")
headers = {}
propagate.inject(headers, ctx)  # what an instrumented client does before each request
print(headers)
EOF
```

```text
{'baggage': 'ledgerline.trader_id=T101'}
```

Such a client sends it to every server that it calls, the model provider included. Ledgerline's client has no such instrumentation, so
nothing leaves in this chapter. But one day somebody adds it. So put only ids of your own into the baggage, like T101, and never a PAN, a
name or a phone number.

Check yourself: a tool, written by another team, starts its own span. Does it get the conversation id? (Yes: the span
processor copies the baggage onto every span that starts in that context, whoever starts it.)
:::

:::step{type=task task=conversation_ids title="Your turn: ids on every span" file="05-sessions-and-pii/ledgerline/agent.py" line="42-47"}
Every span of a turn should say which conversation and which trader it belongs to. The two names are in `KEYS`, in
`ledgerline/telemetry.py`: `gen_ai.conversation.id`, and `ledgerline.trader_id`, a name of our own. Two places have to work
together:

1. **`answer()` in `ledgerline/agent.py`** fills the baggage. It got the conversation's id and the trader's id as arguments.
   While `_answer()` works, both are in the baggage. When `answer()` is over, the baggage is as it was before, also when
   `_answer()` fails.
2. **`on_start()` in `ledgerline/telemetry.py`** (line 18) copies what it finds in the baggage onto the new span, as
   attributes with the same names. When an entry is not there, the span does not get that attribute.

`show_spans.py` prints them for one question (it calls its conversation `show`):

```bash run
ledgerline-replay start
```

```bash run
cd /workspace/05-sessions-and-pii && python show_spans.py
```

Captured in this lab with the finished code (the first two of the four spans):

```text
invoke_agent ledgerline [INTERNAL] 2438 ms {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "ledgerline", "gen_ai.conversation.id": "show", "ledgerline.trader_id": "T101"}
  chat lab-chat [CLIENT] 1296 ms {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai", "gen_ai.request.model": "lab-chat", "gen_ai.conversation.id": "show", "ledgerline.trader_id": "T101", "gen_ai.response.model": "lab-chat", "gen_ai.response.finish_reasons": ["tool_calls"], "gen_ai.usage.input_tokens": 431, "gen_ai.usage.output_tokens": 22}
```

Both ids are on all four spans, and the code that makes the spans did not change at all. Press **Check**. It asks a question
as conversation `check-c012`, looks for both ids on every span, and makes sure that the baggage is afterwards as it was before,
also after a turn that fails.
:::

:::step{type=history title="Black ink and declassification"}
Governments have long released documents with parts blacked out: the facts the public may read stay, the names, sources
and numbers that must stay secret are covered. A redacted page is still useful; it just cannot leak what was covered.

:::photo{src="/lesson-images/evals-and-observability/redacted-document.webp" alt="A typed government document page with several lines covered by solid black bars" credit="Central Intelligence Agency" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Redacted_CIA_document.jpg"}
A CIA document on nuclear terrorism, released with portions redacted. The page can be shared because what must not leak was removed before it left the building.
:::

Traces deserve the same treatment. A trace store is read by many engineers, kept for weeks, and often run by another
company. Redact before the data leaves, not after.
:::

:::step{type=concept title="Content capture: the messages on the spans" file="05-sessions-and-pii/ledgerline/agent.py" line="26-34"}
The conventions keep message content **off by default**: `gen_ai.input.messages` and `gen_ai.output.messages` exist, but
recording them is an opt-in. Ledgerline's agent now has that switch: with `LEDGERLINE_CAPTURE_CONTENT=1`, each chat span
carries the messages it sent and received. Reading content is how errors get found (Part 2 of this course depends on it),
so most teams turn it on, and then have a personal-data problem.

The conventions also say what a recorded message looks like: a role, and a list of **parts**. This is a turn that uses a
tool, with one message of each kind:

```json
[
  {"role": "user", "parts": [{"type": "text", "content": "GST on a saree priced at Rs 1,001 a piece?"}]},
  {"role": "assistant", "parts": [{"type": "tool_call", "id": "call_iiNZ...", "name": "lookup_rate",
                                   "arguments": {"item": "saree", "unit_price": 1001}}]},
  {"role": "tool", "parts": [{"type": "tool_call_response", "id": "call_iiNZ...",
                              "response": "{\"item\": \"saree\", \"hsn\": \"6211\", \"rate\": 12}"}]}
]
```

`as_parts()` in `agent.py` turns one message of OpenAI's format into this one. The list goes onto the span as it is, as a
list of objects, not as one long text. Since release 0.1.0 (November 2026) the conventions ask for that. Keep it in mind: it
will matter in a moment.

Check yourself: your traces show token counts and tool names, but no messages. Is something broken? (No. Somebody has to
switch content on, on purpose, because of what the messages contain.)
:::

:::step{type=try title="See the leak"}
Look at the problem before you repair it. `collector.yaml` in this folder is the one from chapter 3, with nothing about
personal data in it yet. If chapter 3's Collector still runs, stop it first with Ctrl+C: both listen on the same port. Then
start this one, in a terminal of its own:

```bash run
cd /workspace/05-sessions-and-pii && otelcol-labbox --config collector.yaml
```

In a second terminal, ask chapter 3's three questions again, now with the messages on the spans:

```bash run
cd /workspace/05-sessions-and-pii && LEDGERLINE_CAPTURE_CONTENT=1 python ask_traced.py
```

And search what the Collector wrote for the pattern of a PAN: five letters, four digits, a letter. `uniq -c` counts how often
each one was found:

```bash run
cd /workspace/05-sessions-and-pii && grep -oE '[A-Z]{5}[0-9]{4}[A-Z]' traces.jsonl | sort | uniq -c
```

Captured in this lab, with nothing masked:

```text
      4 AHPPD4821K
      8 AYTPJ8814D
      2 BLVPR2788H
```

Fourteen PANs from three questions. Two belong to the traders who asked: Ledgerline's system prompt names the trader's
GSTIN, so their PAN goes along with every single model call. The third stands in the GSTIN that one of them asked about. The
same went to Phoenix. A week of traffic would copy every trader's PAN there, thousands of times.
:::

:::step{type=example title="Worked example: masking in the Collector"}
The place to repair this is the Collector: it sees everything on its way out, whichever service sent it. Its `redaction`
processor reads attribute values, and replaces what matches a pattern with `****`.

Only to read: the accounts program's Collector masks bank branch codes. An IFSC code is four letters, a zero, and six letters
or digits.

```yaml
processors:
  redaction:
    allow_all_keys: true
    redact_all_types: true
    blocked_values:
      - "[A-Z]{4}0[A-Z0-9]{6}"
    summary: info
```

| Setting | Does |
|---|---|
| `allow_all_keys: true` | keep every attribute, and mask only the matching part of its value; without it, attributes that are not on a list of allowed ones are removed |
| `redact_all_types: true` | look into every value, not only into plain texts |
| `blocked_values` | regular expressions for what must never leave. `[A-Z]{4}` is four letters. A `?` makes the character before it optional: `SBIN-?0` finds `SBIN0` and `SBIN-0` |
| `summary: info` | add `redaction.masked.count` to a span: how many of its values were masked |

Three traps:

1. **The messages are not plain text.** They are lists of objects, and the processor passes such values on unread unless
   `redact_all_types` is `true`. It gives no warning. We tried it: with the right patterns and without this setting, all
   fourteen PANs from the last step still left the lab.
2. **A processor that no pipeline names does nothing.** It has to stand in the pipeline's `processors: [...]` list.
3. **A backslash needs single quotes.** In a pattern, `\b` is the edge of a word. Between double quotes, YAML turns `\b` into a backspace
   character before the Collector sees it. The pattern then finds nothing, again without a warning. So write `'\bSBIN'`, not `"\bSBIN"`.

One side effect: a list in which something was masked leaves the Collector as one JSON text; a list with nothing to mask
stays a list. Whoever reads the traces later has to cope with both. `spans.py` does so in chapter 6.

Check yourself: why mask in the Collector, not in Ledgerline's code? (The Collector is one place that sees every service's
spans; a mask in Ledgerline protects only Ledgerline, and only where someone remembered to add it.)
:::

:::step{type=task task=redact_pii title="Your turn: no PAN leaves the lab" file="05-sessions-and-pii/collector.yaml" line="7-8"}
Change `collector.yaml` so that no span leaves the lab with a trader's PAN or mobile number in it:

1. Mask every **PAN**, also inside a GSTIN. In a GSTIN it stands in the middle: `24AHPPD4821K1ZB` is the state (24), the
   PAN, and three more characters. Only the PAN may disappear, so that `24****1ZB` remains.
2. Mask every **Indian mobile number**: ten digits, the first one 6, 7, 8 or 9. People type them in one piece, `9825041733`,
   or with a space after the fifth digit, `98250 41733`.
3. This holds for every value, the messages included. No attribute may be missing afterwards, and every span on which
   something was masked says how many values it was.

Stop the Collector (Ctrl+C) and start it again, because it reads its configuration only when it starts. Then ask again, and
search again:

```bash run
cd /workspace/05-sessions-and-pii && otelcol-labbox --config collector.yaml
```

```bash run
cd /workspace/05-sessions-and-pii && LEDGERLINE_CAPTURE_CONTENT=1 python ask_traced.py
```

```bash run
cd /workspace/05-sessions-and-pii && grep -oE '[A-Z]{5}[0-9]{4}[A-Z]' traces.jsonl | sort | uniq -c
```

```bash run
cd /workspace/05-sessions-and-pii && grep -oE '[A-Za-z ]+ \([0-9]{2}[*]{4}[0-9A-Z]{3}\)' traces.jsonl | sort | uniq -c
```

With the finished configuration, the first search finds nothing at all and prints nothing. The second one looks for a masked
GSTIN behind a firm's name. Captured in this lab:

```text
      2  Jyoti Embroideries (24****1ZA)
      4  Meghdoot Silks (24****1ZB)
```

The system prompts are still there to read, with the firm's name in them. Only the PAN is gone.

Now look at it in Phoenix, with Hetal's phone call in mind:

```bash run
phoenix-ui
```

Open the **Phoenix** preview tab and the project `default`. The filter box above the list already holds `parent_id is None`: Phoenix shows
only the first span of each trace. Replace it with `ledgerline.trader_id == "T101"`, Hetal's firm, and press Enter. (Typed behind the old
filter, it is an error.) All her spans appear, and nobody else's. Click a `chat lab-chat`. The
messages are there to read, her PAN is not, and `redaction.masked.count` stands under **Attributes**. (The traces from
before the repair are still in Phoenix, with the PAN in them. What has left, has left.) Press **Check**. It runs your
Collector, sends the three questions and some spans of its own, and searches everything that comes out.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`answer()` attaches the baggage but forgets to detach it. What goes wrong first?
:::
- [ ] The ids disappear from the spans, because the baggage was never closed properly
- [x] Later requests on the same thread carry an earlier trader's conversation id
- [ ] The next `attach()` stops with an error, because the old context is still there
:::explain
Context is per thread (or per task). A context that is never detached stays current, and the next request's spans quietly
inherit the wrong ids, which is worse than having none. The spans of the first turn are fine, so nobody notices at once.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your PAN pattern masks the PAN everywhere. A support engineer needs to tell two traders' traces apart. Is that still possible?
:::
- [ ] No: with the PAN gone, two traders of the same city look exactly alike
- [ ] Only while the engineer switches masking off and asks the same questions again
- [x] Yes: every span still has the trader's internal id, like T101
:::explain
Masking removes what identifies a person to the outside world, not the internal ids the team needs. Choosing what to keep
(an internal id) and what to remove (a government number) is the design decision. Two firms of one city can even have the
same masked GSTIN, so the engineer uses the id.
:::
:::

:::step{type=deep-dive title="Go deeper: personal data in traces"}
- **Mask early, keep raw nowhere.** Some teams keep unmasked content in a separate, short-lived, access-controlled store for
  debugging. If you do, write down who may read it and for how long.
- **Patterns miss things.** A regular expression catches a PAN, not a buyer's home address in a free-text note. For text
  fields, consider dropping content entirely for some spans, or a dedicated PII detector in the pipeline.
- **India's DPDP Act.** Parliament passed the Digital Personal Data Protection Act in August 2023, and its rules were
  published in November 2025. The duties for companies start only in May 2027, 18 months after the rules. From then on
  people have rights over their personal data, and companies have duties when they process it. A trace store with personal
  data in it counts too. The time until then is for getting systems ready, and a Collector that masks is a part of that.
- **Sessions in Phoenix.** Phoenix groups traces into sessions by an attribute of its own, `session.id`. It fills that in
  from `gen_ai.conversation.id`, so your conversations are already there: open the project's **Sessions** tab.
- **Sources:** OpenTelemetry baggage and span processor documentation; GenAI conventions 0.1.0 (`gen_ai.conversation.id`,
  content capture, the JSON schema of the messages); Collector `redactionprocessor` documentation (version 0.167); Digital
  Personal Data Protection Act, 2023, and the government's notice on the DPDP Rules, 2025 (Press Information Bureau,
  17 November 2025).
:::

:::step{type=recap}
You can now:

- carry ids through a request with OpenTelemetry baggage, and copy them onto every span with a span processor;
- say what may go into the baggage, because an instrumented client sends it along to every server;
- explain why a context must be detached after each request;
- switch on message content capture knowingly, and say what personal data it exposes;
- mask personal data in the Collector, before spans reach any store, and search what comes out to prove it.

That ends Part 1: Ledgerline is traced, priced and safe to read. Next, Part 2, chapter 6: a week of traffic, and reading
it before measuring anything.
:::
