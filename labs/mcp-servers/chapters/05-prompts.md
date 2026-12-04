:::step{type=story title="The postmortem nobody wants to start"}
Every SEV1 and SEV2 at Kaveri Cloud ends with a **postmortem**: a written account of what happened, what it cost, why,
and what will change. The on-call policy says it is due within three working days. In practice it is the task everyone
puts off: the blank page, the facts scattered across Opsdesk, the runbook, the chat history.

An assistant can draft it in a minute, if it is asked well. Most engineers do not ask well: "write a postmortem for the
card thing" produces a confident essay with invented times. What works is a careful brief: the incident's real facts,
who will read it, the sections Kaveri Cloud uses, an instruction not to guess, and the runbook alongside.

Writing that brief every time is the problem. MCP's answer is **prompts**: a server offers ready-made, tested
instructions, which the engineer picks from a menu in their assistant ("Write a postmortem"), fills in one or two
arguments, and sends. With **completions**, the assistant even suggests the arguments while they type.

:::mission
Offer a `write_postmortem` prompt with arguments, built from the incident's facts and its runbook; then complete its
arguments as the engineer types, using what they already chose.
:::
:::

:::step{type=concept title="Since chapter 4: resources, and links to them" file="05-prompts/src/main/java/com/opsdesk/OpsdeskResources.java" line="1-31"}
A postmortem needs more than the incident: it needs what the team already knows. Kaveri Cloud wrote that down the hard
way: an **on-call policy** (how fast to acknowledge, when to roll back before debugging) and a **runbook** per service,
the checks that usually find the problem. A runbook is not a tool: nothing happens when you read it, there are no
arguments to choose, and it is the same text every time. MCP has a separate kind of thing for it, and Opsdesk already
offers them: **resources**, documents a client can list and read. MCP's three main server features differ in **who
decides** to use them:

| Feature | Decided by | Opsdesk example |
|---|---|---|
| **tools** | the model, during a conversation | `search_incidents`, `rollback_deploy` |
| **resources** | the application or the person: attach this document as context | the on-call policy, a runbook |
| **prompts** | the person, from a menu | "write a postmortem" (this chapter) |

A resource has a **URI** (its address, like `opsdesk://oncall-policy`), a name, a description and a **MIME type**
(`text/markdown`). A client asks `resources/list` for what exists and `resources/read` for one; a host typically shows
them in a picker, so the engineer can attach "checkout runbook" to the conversation. For many similar documents a
server offers a **resource template** with a placeholder, `opsdesk://runbooks/{service}`, and a client reads
`opsdesk://runbooks/checkout`. Open `OpsdeskResources.java`: each is a method with `@McpResource(uri = ..., name = ...,
description = ..., mimeType = ...)` that returns the text; for a URI with `{service}`, Spring AI registers a template and
passes the value to the parameter of the same name. Captured in this lab, `resources/list` and
`resources/templates/list`:

```text
{"uri":"opsdesk://oncall-policy","name":"oncall-policy","description":"Kaveri Cloud's on-call rules: how fast to acknowledge, when to page, when to roll back.","mimeType":"text/markdown"}
{"uriTemplate":"opsdesk://runbooks/{service}","name":"runbook","description":"The runbook of one service (like checkout): what to check first, and what to do, during an incident.","mimeType":"text/markdown"}
```

A missing runbook throws an `IllegalArgumentException` that lists the runbooks that exist. Spring AI 2.1 wraps every
exception from a resource method with code -32602 (the specification's "resource not found" code, -32002, does not
survive), but your sentence arrives intact in `data`:

```text
{"code":-32602,"message":"Error invoking resource method: runbook in com.opsdesk.OpsdeskResources. /nCause: There is no runbook for search yet. Runbooks exist for: checkout, storefront, payments-api.","data":"There is no runbook for search yet. Runbooks exist for: checkout, storefront, payments-api."}
```

(The `/n` is a typo in the library, not in Opsdesk.) And `get_incident` **links** to the runbook instead of pasting it:
since the 2025-06-18 specification a result can carry a **resource link**, a content item with a URI, name and MIME type
but not the text. The client or the model decides whether to read it; a link costs a few words, the runbook a few
hundred. Captured in this lab, the raw content of a lookup:

```text
{"type":"text","text":"INC-2041 (checkout, SEV2, open)\nCard payments time out for some shops\nTeam: payments. Opened: 2026-12-03T09:12."}
{"type":"resource_link","name":"checkout runbook","uri":"opsdesk://runbooks/checkout","description":"What to check first, and what to do, for checkout incidents","mimeType":"text/markdown"}
```

:::photo{src="/lesson-images/mcp-servers/cockpit-checklist.webp" alt="A pilot in a dark aircraft cockpit reading a checklist lit by a red light, surrounded by instruments" credit="US Air Force" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Running_the_checklist_(14729226029).jpg"}
A KC-135 co-pilot reads the pre-flight checklist before a refuelling mission, 2014. Pilots do not fly the procedures from memory: the written checklist is at hand, and read when needed. Runbooks offered as resources, and linked from answers, give an assistant the same habit.
:::

Check yourself: why is the checkout runbook a resource and not a tool `get_runbook(service)`? (Reading it changes
nothing and needs no decision by the model; as a resource, the engineer or the host can attach it directly, and a
client can list every runbook that exists.)
:::

:::step{type=concept title="Prompts are picked by people" file="05-prompts/src/main/java/com/opsdesk/OpsdeskPrompts.java" line="1-39"}
The table above again: tools are chosen by the model, resources attached by the application, and **prompts are chosen
by the person**. A host shows a server's prompts as a menu or slash commands (`/write_postmortem`); the person picks one,
fills in its arguments, and the host asks the server for the messages to send.

A prompt has a name, a title for the menu, a description, and a list of **arguments**, each with a name, a description
and whether it is required. `prompts/list` returns them; `prompts/get` with the chosen arguments returns a list of
**messages**, ready to go into the conversation. A message is from the `user` (or, rarely, the `assistant`) and holds
text, an image, or a whole resource.

In Spring AI a prompt is a method with `@McpPrompt(name = ..., title = ..., description = ...)`, whose parameters are
annotated `@McpArg(name = ..., description = ..., required = ...)`, and which returns a `McpSchema.GetPromptResult`: a
description and the messages.

Open `OpsdeskPrompts.java`. It has the `IncidentStore`, the `RunbookStore`, and the three audiences a postmortem can be
written for.

Check yourself: why is "write a postmortem" better as a prompt than as a tool? (The person decides when to write one;
the server's job is to supply a careful brief, not to act.)
:::

:::step{type=example title="Worked example: a one-argument prompt"}
Only to read; it is not in your project. A prompt for the note the on-call engineer leaves for the next shift:

```java
@McpPrompt(name = "shift_handover", title = "Shift handover note",
        description = "Drafts the note the on-call engineer leaves for the next shift.")
public McpSchema.GetPromptResult handover(@McpArg(name = "team", description = "The team handing over", required = true) String team) {
    String text = "Write a short handover note for the next " + team + " on-call engineer: what is still open, "
            + "what was changed tonight, and what to watch. Use search_incidents for the facts.";
    return new McpSchema.GetPromptResult("Handover for " + team,
            List.of(new McpSchema.PromptMessage(McpSchema.Role.USER, new McpSchema.TextContent(text))));
}
```

We added it to a copy of Opsdesk and asked for it with `team` set to payments. Captured in this lab:

```text
{"description":"Handover for payments","messages":[{"role":"user","content":{"type":"text","text":"Write a short handover note for the next payments on-call engineer: what is still open, what was changed tonight, and what to watch. Use search_incidents for the facts."}}]}
```

1. The argument went into the text: one prompt, any team.
2. The message tells the model which of Opsdesk's tools to use for facts: prompts and tools work together.
3. One message here; a prompt may return several, including resources.
:::

:::step{type=task task=postmortem_prompt title="Your turn: write_postmortem" file="05-prompts/src/main/java/com/opsdesk/OpsdeskPrompts.java" line="30-34"}
Add a prompt method `writePostmortem` with `@McpPrompt(name = "write_postmortem", title = "Write a postmortem", ...)`:

1. Three arguments with `@McpArg`: `service` (optional, helps pick the incident), `incident_id` (required), `audience`
   (optional).
2. Spring AI does **not** enforce `required`: we called the prompt with no arguments in this lab, and the method ran with
   `null`. So check `incident_id` yourself, and throw an `IllegalArgumentException` for a missing or unknown one.
3. The first message (role `USER`, a `TextContent`): the incident's facts from the store (id, title, service, severity,
   status, team, when it opened), who it is for (`engineers` when no audience is given), the sections to write (summary,
   impact, timeline, root cause, actions), and an instruction not to guess.
4. When the service has a runbook, a second message holding it as a resource:
   `new McpSchema.EmbeddedResource(null, new McpSchema.TextResourceContents("opsdesk://runbooks/" + service, "text/markdown", text))`.

Restart Opsdesk. MCP's methods are `prompts/list` and `prompts/get`. Captured in this lab with the finished code: the
prompt in the list, then its two messages for INC-2041 (the resource shown by its URI):

```text
{"name":"write_postmortem","title":"Write a postmortem","description":"Drafts a blameless postmortem for one incident, with the facts from Opsdesk and the service's runbook.","arguments":[{"name":"service","description":"The service, like checkout (helps pick the incident)","required":false},{"name":"incident_id","description":"The incident, like INC-2041","required":true},{"name":"audience","description":"Who will read it: engineers, leadership or customers","required":false}]}
{"role":"user","type":"text","text":"Draft a blameless postmortem for INC-2041, written for leadership.\n\nFacts from Opsdesk: Card payments time out for some shops. Service: checkout. Severity: SEV2. Status: open. Team: payments. Opened: 2026-12-03T09:12.\n\nWrite these sections: summary, impact, timeline, root cause, actions. Do not guess facts that are not given; mark them TO CONFIRM."}
{"role":"user","type":"resource","text":"opsdesk://runbooks/checkout"}
```

The engineer typed one id. The model receives real facts, a structure and the runbook. Press **Check**. It reads the
prompt's arguments, asks for INC-2041 with and without an audience, a search incident (no runbook), and no id at all.
:::

:::photo{src="/lesson-images/mcp-servers/telegram-form.webp" alt="A printed telegram form with labelled lines for the recipient, the message and the sender's name and address" credit="Post of Russia, scanned by Vizu" license="Public domain" source="https://commons.wikimedia.org/wiki/File:%D0%A2%D0%B5%D0%BB%D0%B5%D0%B3%D1%80%D0%B0%D0%BC%D0%BC%D0%B0_%D0%9C%D0%B8%D0%BD%D1%81%D0%B2%D1%8F%D0%B7%D0%B8_%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D0%B8_1993_%D0%B1%D0%BB%D0%B0%D0%BD%D0%BA.jpg"}
A telegram form of the Russian post office, 1993. The printed labels say what goes where ("to where, to whom", the sender's name and address); the sender only fills in the blanks. A prompt with arguments is the same idea: the careful wording is fixed, and the person supplies the few facts that change.
:::

:::step{type=concept title="Completions: suggestions while typing"}
An engineer filling in `incident_id` does not remember ids. Since the 2025-03-26 specification, a client can ask the
server for suggestions as they type: `completion/complete` names what is being filled in (a prompt, or a resource
template) and the argument's name and partial value, and the server answers with a list of values.

The 2025-06-18 specification added one more thing: the request can carry the **other arguments already chosen**, in
`context`. That is what makes completions smart. If the engineer already chose `service = checkout`, the incident
suggestions should be checkout's, not every incident in the company.

In Spring AI, `@McpComplete(prompt = "write_postmortem")` marks a method that completes **every** argument of that prompt.
Give it a `McpSchema.CompleteRequest` parameter and read `request.argument().name()`, `request.argument().value()`, and
`request.context().arguments()` (which may be null). Return a `List<String>`. For a resource template,
`@McpComplete(uri = "opsdesk://runbooks/{service}")` completes its placeholder; a `String value` parameter receives what
was typed.

Check yourself: the engineer typed `INC-20` and chose no service. What should come back? (Every incident id starting with
INC-20, sorted.)
:::

:::step{type=task task=completions title="Your turn: complete as they type" file="05-prompts/src/main/java/com/opsdesk/OpsdeskPrompts.java" line="36-38"}
Add two completion methods:

1. `@McpComplete(prompt = "write_postmortem")`, taking `McpSchema.CompleteRequest request`. Switch on the argument's name:
   - `incident_id`: every incident id that starts with what was typed (ignore case), sorted; when the context holds a
     `service`, only that service's incidents;
   - `audience`: the `AUDIENCES` that start with what was typed;
   - `service`: the services (`IncidentStore.SERVICES`) that start with it.
2. `@McpComplete(uri = "opsdesk://runbooks/{service}")`, taking `String value`: the services **that have a runbook**,
   starting with it, sorted.

Restart Opsdesk. MCP's method is `completion/complete`. Captured in this lab with the finished code, for `INC-20` without
and with a chosen service, then the runbook template for `s`:

```text
{"values":["INC-2030","INC-2036","INC-2038","INC-2041","INC-2043","INC-2044"],"total":6,"hasMore":false}
{"values":["INC-2041","INC-2043"],"total":2,"hasMore":false}
{"values":["storefront"],"total":1,"hasMore":false}
```

The second line is the one that matters: the same typing, narrowed by what the engineer already chose. And for the
runbooks, "s" suggests storefront, not search, because search has no runbook to read. Press **Check**. It asks for each of
these, and for an audience.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Spring AI lists `incident_id` as required. A client calls `prompts/get` without it. What happens?
:::
- [ ] Spring AI refuses the call for you
- [x] Your method runs with `null`, so it must check the argument itself
- [ ] The client is not allowed to send the request
:::explain
We tried it in this lab: Spring AI 2.1 advertises `required` but does not enforce it for prompts. A server checks its own
inputs; the error then reaches the client as a JSON-RPC error.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does `completion/complete` carry a `context` with the other arguments?
:::
- [ ] To make requests larger
- [x] So suggestions can depend on what was already chosen, like checkout's incidents once checkout is picked
- [ ] Because completions are cached
:::explain
Without context, every suggestion list is the whole company. With it, each choice narrows the next, as good forms do.
:::
:::

:::step{type=deep-dive title="Go deeper: prompts in practice"}
- **Prompts are product decisions.** A team's best prompts (postmortems, handovers, incident summaries) are knowledge.
  Version them, review them like code, and test them (with a real model, on a fixed set of cases).
- **Embed or link.** A prompt can embed a resource (as `write_postmortem` does with the runbook) or a message can
  mention one for the model to read with tools. Embed what is short and always needed.
- **List changes.** When a server's prompts change at run time, it can tell clients with
  `notifications/prompts/list_changed`.
- **Do not hide instructions.** Prompts are shown to the person who picks them; write them so that a person reading the
  full text would agree with it.
- **Spec and docs:** MCP specification 2025-11-25, "Server Features: Prompts" and "Utilities: Completion"; Spring AI
  reference, "MCP Annotations" (`@McpPrompt`, `@McpArg`, `@McpComplete`).
:::

:::step{type=recap}
You can now:

- tell when something should be a prompt: chosen by a person, from a menu;
- write a prompt with arguments that builds a careful brief from real data, and embed a resource in it;
- check required prompt arguments yourself, because Spring AI 2.1 does not;
- complete arguments as the person types, narrowed by what they already chose.

Next, chapter 6: long answers in pages, and answers sized to the question.
:::
