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

:::step{type=concept title="Baggage: context that every span can read" file="05-sessions-and-pii/ledgerline/telemetry.py" line="15-21"}
The conventions have an attribute for the conversation, `gen_ai.conversation.id`, and you could set it on each span by
hand. But spans are created in many places (agent, tools, later libraries you did not write), and each would need the id
passed to it.

OpenTelemetry has a better tool: **baggage**, key-value pairs carried in the current context, like the current span. Put
the ids in the baggage once, at the start of a turn, and anything that runs inside can read them. Two calls do it:

```python
ctx = baggage.set_baggage("gen_ai.conversation.id", conversation_id)   # returns a new context
token = context.attach(ctx)                                             # make it the current one
...                                                                     # the turn runs here
context.detach(token)                                                   # put the old context back
```

Baggage is **not** an attribute: it does not appear on spans by itself. A **span processor** copies it: an object the
TracerProvider calls when each span starts (`on_start`) and ends. `BaggageToAttributes` in `telemetry.py` is that object;
`setup()` registers it first, so the ids are on every span before any exporter sees it.

The `detach` matters. Ledgerline is a web service: the next request may run on the same thread. A context left attached
would stamp the next trader's spans with this trader's conversation id.

Check yourself: a tool, written by another team, starts its own span. Does it get the conversation id? (Yes: the span
processor copies the baggage onto every span started in that context, whoever starts it.)
:::

:::step{type=task task=conversation_ids title="Your turn: ids on every span" file="05-sessions-and-pii/ledgerline/agent.py" line="31-37"}
1. In `telemetry.py`, `BaggageToAttributes.on_start`: for each key in `KEYS`, read `baggage.get_baggage(key,
   parent_context)` and, when it is not `None`, `span.set_attribute(key, value)`.
2. In `agent.py`, `answer()`: put `gen_ai.conversation.id` (the conversation id) and `ledgerline.trader_id` (the trader id)
   into the baggage (`set_baggage` takes the context to add to as its third argument), `context.attach` it, return
   `self._answer(...)`, and `context.detach(token)` in a `finally` block.

Press **Check**. It answers c012 as conversation check-c012 with spans in memory, looks for both ids on every span, and
makes sure the baggage is gone once the answer is sent.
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

:::step{type=concept title="Content capture, and masking in the Collector" file="05-sessions-and-pii/collector.yaml" line="1-24"}
The conventions keep message content **off by default**: `gen_ai.input.messages` and `gen_ai.output.messages` exist, but
recording them is an opt-in. Ledgerline's agent now has that switch: with `LEDGERLINE_CAPTURE_CONTENT=1`, each chat span
carries the messages it sent and received. Reading content is how errors get found (Part 2 of this course depends on it),
so most teams turn it on, and then have a personal-data problem.

We turned it on and sent three recorded questions through a Collector with no masking. The exported spans, searched for the
PAN pattern (five letters, four digits, a letter), captured in this lab:

```text
12 ['AHPPD4821K', 'AYTPJ8814D', 'BLVPR2788H']
```

Twelve PAN numbers from three questions: the asking trader's own (from the GSTIN in every system prompt) and the GSTINs
mentioned in the questions. A week of traffic would copy every trader's PAN into Phoenix thousands of times.

The fix belongs in the Collector, because the Collector sees everything on its way out, whichever service sent it. Its
`redaction` processor looks at every attribute value and replaces each match of a `blocked_values` pattern with `****`:

| Setting | Does |
|---|---|
| `allow_all_keys: true` | keep every attribute (only the matching parts are masked) |
| `blocked_values` | regular expressions for what must never leave |
| `summary: info` | add `redaction.masked.count` to each span, so you can see masking happened |

A PAN pattern also masks the PAN inside a GSTIN, leaving the state code and the last characters (`24****1ZB`): enough to
tell GSTINs apart while debugging, not enough to identify the taxpayer.

Check yourself: why mask in the Collector, not in Ledgerline's code? (The Collector is one place that sees every service's
spans; a mask in Ledgerline protects only Ledgerline, and only where someone remembered to add it.)
:::

:::step{type=task task=redact_pii title="Your turn: no PAN leaves the lab" file="05-sessions-and-pii/collector.yaml" line="7-11"}
In `collector.yaml`, add a processor:

1. `redaction:` with `allow_all_keys: true`, `summary: info`, and `blocked_values` with two patterns: a PAN,
   `"[A-Z]{5}[0-9]{4}[A-Z]"`, and an Indian mobile number, `"[6-9][0-9]{4} ?[0-9]{5}"`.
2. In the traces pipeline: `processors: [redaction, batch]`.

Then run the Collector, and in a second tab ask with content capture on:

```bash run
cd /workspace/05-sessions-and-pii && otelcol-labbox --config collector.yaml
```

```bash run
cd /workspace/05-sessions-and-pii && LEDGERLINE_CAPTURE_CONTENT=1 python ask_traced.py
```

Captured in this lab with the finished configuration: zero PAN matches in `traces.jsonl`, twelve values masked, and the
system prompt in a chat span reads:

```text
Meghdoot Silks (24****1ZB), Surat."}, {"role": "user", "content": "GST on a sare
```

In Phoenix, open a chat span: the messages are there to read, the PAN is not, and each span shows
`redaction.masked.count`. Press **Check**. It runs your Collector, sends three questions with content capture on, and
searches everything exported for a PAN.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`answer()` attaches the baggage but forgets to detach it. What goes wrong first?
:::
- [ ] Spans stop being exported
- [x] Later requests on the same thread carry an earlier trader's conversation id
- [ ] The baggage is sent to the model
:::explain
Context is per thread (or per task). A context that is never detached stays current, and the next request's spans quietly
inherit the wrong ids, which is worse than having none.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your PAN pattern masks the PAN everywhere. A support engineer needs to tell two traders' traces apart. Is that still possible?
:::
- [ ] No, every identifier is gone
- [x] Yes: the trader id (T101) and the GSTIN's state code and last characters remain
- [ ] Only by turning masking off
:::explain
Masking removes what identifies a person to the outside world, not the internal ids the team needs. Choosing what to keep
(an internal id) and what to remove (a government number) is the design decision.
:::
:::

:::step{type=deep-dive title="Go deeper: personal data in traces"}
- **Mask early, keep raw nowhere.** Some teams keep unmasked content in a separate, short-lived, access-controlled store for
  debugging. If you do, write down who may read it and for how long.
- **Patterns miss things.** A regular expression catches a PAN, not a buyer's home address in a free-text note. For text
  fields, consider dropping content entirely for some spans, or a dedicated PII detector in the pipeline.
- **India's DPDP Act.** The Digital Personal Data Protection Act, 2023 gives people rights over their personal data and
  puts duties on companies that process it; trace stores count.
- **Sessions in Phoenix.** Phoenix groups traces into sessions by `session.id`, its own (OpenInference) name; the GenAI
  conventions say `gen_ai.conversation.id`. Setting both is common while the names settle.
- **Sources:** OpenTelemetry baggage and span processor documentation; GenAI conventions (`gen_ai.conversation.id`, content
  capture); Collector `redactionprocessor` documentation; Digital Personal Data Protection Act, 2023.
:::

:::step{type=recap}
You can now:

- carry ids through a request with OpenTelemetry baggage, and copy them onto every span with a span processor;
- explain why a context must be detached after each request;
- switch on message content capture knowingly, and say what personal data it exposes;
- mask personal data in the Collector, before spans reach any store.

That ends Part 1: Ledgerline is traced, priced and safe to read. Next, Part 2, chapter 6: a week of traffic, and reading
it before measuring anything.
:::
