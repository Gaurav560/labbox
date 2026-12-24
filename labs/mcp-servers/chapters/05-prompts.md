:::step{type=story title="The postmortem nobody wants to start"}
Every SEV1 and SEV2 at Kaveri Cloud ends with a **postmortem**: a written account of what happened, what it cost, why,
and what will change. The on-call policy says it is due within three working days. In practice it is the task everyone
puts off: the blank page, the facts scattered across Opsdesk, the runbook, the chat history.

An assistant can draft it in a minute, if it has something to work with. Most engineers type "write a postmortem for the
card thing" and get questions back, because the model knows nothing about the incident. What works is a careful brief: the
incident's real facts, who will read it, the sections Kaveri Cloud uses, an instruction not to guess, and the runbook
alongside.

Writing that brief every time is the problem. MCP's answer is **prompts**: a server offers ready-made, tested
instructions, which the engineer picks from a menu in their assistant ("Write a postmortem"), fills in one or two
arguments, and sends. With **completions**, the assistant even suggests the arguments while they type.

:::mission
Offer the on-call policy as a document, and a `write_postmortem` prompt with arguments, built from the incident's facts and
its runbook. See what a real model makes of it. Then complete the arguments as the engineer types, using what they already
chose.
:::
:::

:::step{type=concept title="Since chapter 4: documents to read" file="05-prompts/src/main/java/com/opsdesk/OpsdeskResources.java" line="22-27"}
A postmortem needs more than the incident: it needs what the team already knows. Kaveri Cloud wrote that down the hard
way: an **on-call policy** (how fast to acknowledge, when to roll back before debugging) and a **runbook** for most
services, the checks that usually find the problem. Neither is a tool: nothing happens when somebody reads it, and it is the
same text every time. MCP has a separate kind of thing for such documents: **resources**, which a client can list and read.

That makes three main things a server can offer. The difference is **who decides** to use them:

| Feature | Decided by | Opsdesk example |
|---|---|---|
| **tools** | the model, during a conversation | `search_incidents`, `rollback_deploy` |
| **resources** | the application or the person: attach this document as context | the on-call policy, a runbook |
| **prompts** | the person, from a menu | "write a postmortem" (this chapter) |

A resource has a **URI** (its address, like `opsdesk://runbooks/checkout`), a name, a description, and a **MIME type**, which
says what kind of text it is (`text/markdown`). A client asks `resources/list` for the documents that exist, and
`resources/read` for one of them. What the person sees is up to the host: it can show the documents in a picker, for example,
so that the engineer attaches one to the conversation.

For many similar documents a server offers one **resource template**: an address with a placeholder,
`opsdesk://runbooks/{service}`. The client fills in the placeholder and reads `opsdesk://runbooks/checkout`.

Since chapter 4, Opsdesk offers its runbooks that way. Open `OpsdeskResources.java`: `runbook` is an ordinary method with
`@McpResource(uri = ..., name = ..., title = ..., mimeType = ..., description = ...)` on it, and the text it returns is the
document. The address has the placeholder `{service}`, so Spring AI registers a template, and passes the value to the
parameter of the same name.

See it as a client does. Stop the Opsdesk of chapter 4 with **Ctrl+C** in the first tab, and start this chapter's Opsdesk
there:

```bash run
cd /workspace/05-prompts && mvn -q -o spring-boot:run
```

(If the old one keeps running, the new one ends with `Port 8080 was already in use`.) In the second tab, ask for the
documents, then for the templates, and read one runbook:

```bash run
cd /workspace/05-prompts
bash rpc.sh resources/list | jq -c .result.resources
bash rpc.sh resources/templates/list | jq -c '.result.resourceTemplates[] | {uriTemplate, name, description, mimeType}'
bash rpc.sh resources/read '{"uri":"opsdesk://runbooks/checkout"}' | jq -r '.result.contents[0].text'
```

```text
[]
{"uriTemplate":"opsdesk://runbooks/{service}","name":"runbook","description":"The runbook of one service (like checkout): what to check first, and what to do, during an incident.","mimeType":"text/markdown"}
# checkout runbook

1. Open the checkout dashboard and look at the error rate by payment method.
2. Card timeouts only? Check payments-api first: checkout waits for it.
3. Errors started after a deploy? Roll checkout back (rollback_deploy), then investigate.
4. Coupon errors are usually the pricing cache: clear it from the admin console.
```

The first list is empty: a template is not a document yet, so it stands in a list of its own. And the on-call policy stands in
neither of them. Opsdesk has its text, but no client can find it.

Check yourself: why is the checkout runbook a resource and not a tool `get_runbook(service)`? (Reading it changes
nothing and needs no decision by the model; as a resource, the engineer or the host can attach it directly.)
:::

:::step{type=try title="Your first resource" file="05-prompts/src/main/java/com/opsdesk/OpsdeskResources.java" line="19-20"}
Give the on-call policy an address. Its text is in `RunbookStore.ONCALL_POLICY`; the place for your method is the TODO in
`OpsdeskResources`, just above `runbook`. It is simpler than `runbook`:

- The address is `opsdesk://oncall-policy`. It has no placeholder, so your method needs no parameter, and Spring AI puts it
  into the list of documents, not into the list of templates.
- Give it a name, a title for people, the MIME type of a Markdown text, and a description. The description is all that a
  person or a model sees before opening the document, so it says what stands inside: the rules on call, and what they are
  about.
- The method returns the text.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/05-prompts && mvn -q -o spring-boot:run
```

In the second tab, ask for the documents once more, and read yours:

```bash run
cd /workspace/05-prompts
bash rpc.sh resources/list | jq -c '.result.resources[] | {uri, name, description, mimeType}'
bash rpc.sh resources/read '{"uri":"opsdesk://oncall-policy"}' | jq -r '.result.contents[0].text'
```

Captured in this lab with the finished code (your description will have other words):

```text
{"uri":"opsdesk://oncall-policy","name":"oncall-policy","description":"Kaveri Cloud's on-call rules: how fast to acknowledge, when to page, when to roll back.","mimeType":"text/markdown"}
# On-call at Kaveri Cloud

- Acknowledge a SEV1 or SEV2 page within 15 minutes, a SEV3 within an hour.
- A SEV1 means shops cannot take money: page the payments lead as well, at any hour.
- Roll back before you debug: if a deploy in the last two hours lines up with the incident, roll it back first.
- Write a postmortem for every SEV1 and SEV2 within three working days.
```

If the list is still empty, look at the annotation: without `@McpResource`, the method is only a method. If the second
command prints `null`, the address in `uri` is not exactly `opsdesk://oncall-policy`. This document belongs to the chapter's
first task, so **Check** will look for it there.
:::

:::step{type=concept title="What is not there, and a link instead of a copy" file="05-prompts/src/main/java/com/opsdesk/IncidentTools.java" line="175-187"}
Search has no runbook yet. The method `runbook` then throws an `IllegalArgumentException` that lists the runbooks that exist.
Ask for it:

```bash run
cd /workspace/05-prompts && bash rpc.sh resources/read '{"uri":"opsdesk://runbooks/search"}' | jq -c .error
```

Captured in this lab (the three names can come in another order):

```text
{"code":-32602,"message":"Error invoking resource method: runbook in com.opsdesk.OpsdeskResources. /nCause: There is no runbook for search yet. Runbooks exist for: storefront, payments-api, checkout.","data":"There is no runbook for search yet. Runbooks exist for: storefront, payments-api, checkout."}
```

Spring AI 2.1 sends every exception from a resource method with the code -32602, "invalid params". (The `/n` is a typo in the
library, not in Opsdesk.) Your sentence arrives intact in `data`. There is a second code: for an address that fits no
resource and no template, like `opsdesk://nothing/here`, the MCP library answers -32002, "Resource not found", as the
2025-11-25 specification says. The 2026-07-28 specification uses -32602 for both, and tells clients to accept the old code
too.

A tool can point to a document as well. `get_incident` **links** to the runbook instead of pasting it: since the 2025-06-18
specification a result can carry a **resource link**, a content item with a URI, name and MIME type, but not the text. Look
at the raw content of a lookup:

```bash run
cd /workspace/05-prompts && bash rpc.sh tools/call '{"name":"get_incident","arguments":{"id":"INC-2041"}}' | jq -c '.result.content[]'
```

```text
{"type":"text","text":"INC-2041 (checkout, SEV2, open)\nCard payments time out for some shops\nTeam: payments. Opened: 2026-12-03T09:12."}
{"type":"resource_link","name":"checkout runbook","uri":"opsdesk://runbooks/checkout","description":"What to check first, and what to do, for checkout incidents","mimeType":"text/markdown"}
```

The client or the model decides whether to read it. Our runbooks are short, 30 to 54 words each, so here the link saves
nothing. A real runbook can fill many pages. Pasted into every answer, it would cost its tokens at every lookup, also when
nobody needs it.

:::photo{src="/lesson-images/mcp-servers/cockpit-checklist.webp" alt="A pilot in a dark aircraft cockpit reading a checklist lit by a red light, surrounded by instruments" credit="US Air Force" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Running_the_checklist_(14729226029).jpg"}
A KC-135 co-pilot reads the pre-flight checklist before a refuelling mission, 2014. Pilots do not fly the procedures from memory: the written checklist is at hand, and read when needed. Runbooks offered as resources, and linked from answers, give an assistant the same habit.
:::

Check yourself: an engineer asks the assistant only "is INC-2041 still open?". What does the link cost, and what would the
whole runbook cost? (The link costs one line. The whole runbook would be read and paid for, and the answer does not need it.)
:::

:::step{type=concept title="Prompts are picked by people" file="05-prompts/src/main/java/com/opsdesk/OpsdeskPrompts.java" line="1-39"}
Tools are chosen by the model, resources are attached by the application, and **prompts are chosen by the person**. A host
shows a server's prompts as a menu or as slash commands (`/write_postmortem`). The person picks one and fills in its
arguments, and the host asks the server for the messages to send.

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
    var ask = new McpSchema.PromptMessage(McpSchema.Role.USER, new McpSchema.TextContent(text));
    var policy = new McpSchema.PromptMessage(McpSchema.Role.USER, new McpSchema.EmbeddedResource(null,
            new McpSchema.TextResourceContents("opsdesk://oncall-policy", "text/markdown", RunbookStore.ONCALL_POLICY)));
    return new McpSchema.GetPromptResult("Handover for " + team, List.of(ask, policy));
}
```

We added it to a copy of Opsdesk and asked for it with `team` set to payments. Captured in this lab:

```text
{"description":"Handover for payments","messages":[{"role":"user","content":{"type":"text","text":"Write a short handover note for the next payments on-call engineer: what is still open, what was changed tonight, and what to watch. Use search_incidents for the facts."}},{"role":"user","content":{"type":"resource","resource":{"uri":"opsdesk://oncall-policy","mimeType":"text/markdown","text":"# On-call at Kaveri Cloud\n\n- Acknowledge a SEV1 or SEV2 page within 15 minutes, a SEV3 within an hour.\n- A SEV1 means shops cannot take money: page the payments lead as well, at any hour.\n- Roll back before you debug: if a deploy in the last two hours lines up with the incident, roll it back first.\n- Write a postmortem for every SEV1 and SEV2 within three working days.\n"}}}]}
```

1. The argument went into the text: one prompt, any team.
2. The message tells the model which of Opsdesk's tools to use for facts: prompts and tools work together.
3. A prompt may return several messages. The second one here is an **embedded resource**: a whole document, with its
   address, its MIME type and its text. (`null` stands where optional annotations could go.) The team's rules travel with
   the question, so the model need not go and find them.
:::

:::step{type=task task=postmortem_prompt title="Your turn: write_postmortem" file="05-prompts/src/main/java/com/opsdesk/OpsdeskPrompts.java" line="30-34"}
The first half of this task is done: the on-call policy that you wrote two steps ago. (Not yet? Then start there.) Now, in
`OpsdeskPrompts`, replace the first TODO with the prompt that an engineer picks from the menu:

1. It is named `write_postmortem`, with a title for the menu and a description. It has three arguments: `incident_id` is
   required; `service` and `audience` are optional. This method does not need `service`: in the next task, a chosen service
   will narrow the suggestions for `incident_id`.
2. Its first message is the brief: the incident's facts from Opsdesk (id, title, service, severity, status, team, when it
   was opened), who will read it (`engineers` when no audience is given), the five sections to write (summary, impact,
   timeline, root cause, actions), and an instruction not to guess.
3. When the incident's own service has a runbook, a second message carries it as an embedded resource, with the address a
   client could read it from: `opsdesk://runbooks/checkout` for checkout. Search has no runbook: then there is one message.
4. A missing `incident_id` is an error that names the argument, and an unknown one is an error that names the id. Spring AI
   does **not** enforce `required` for prompts: we called one without its arguments in this lab, and the method ran with
   `null`. So check it yourself, and throw an `IllegalArgumentException` with your sentence. (A prompt has no `isError`. The
   exception reaches the client as a JSON-RPC error, as for the missing runbook above.)

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/05-prompts && mvn -q -o spring-boot:run
```

MCP's methods are `prompts/list` and `prompts/get`. In the second tab, ask for the prompt in the list, for its messages
about INC-2041, and for a postmortem of nothing:

```bash run
cd /workspace/05-prompts
bash rpc.sh prompts/list | jq -c '.result.prompts[] | {name, title, description, arguments}'
bash rpc.sh prompts/get '{"name":"write_postmortem","arguments":{"incident_id":"INC-2041","audience":"leadership"}}' | jq -c '.result.messages[] | {role, type: .content.type, text: (.content.text // .content.resource.uri)}'
bash rpc.sh prompts/get '{"name":"write_postmortem","arguments":{}}' | jq -c .error
```

Captured in this lab with the finished code (for the runbook, `jq` prints only its address):

```text
{"name":"write_postmortem","title":"Write a postmortem","description":"Drafts a blameless postmortem for one incident, with the facts from Opsdesk and the service's runbook.","arguments":[{"name":"service","description":"The service, like checkout (helps pick the incident)","required":false},{"name":"incident_id","description":"The incident, like INC-2041","required":true},{"name":"audience","description":"Who will read it: engineers, leadership or customers","required":false}]}
{"role":"user","type":"text","text":"Draft a blameless postmortem for INC-2041, written for leadership.\n\nFacts from Opsdesk: Card payments time out for some shops. Service: checkout. Severity: SEV2. Status: open. Team: payments. Opened: 2026-12-03T09:12.\n\nWrite these sections: summary, impact, timeline, root cause, actions. Do not guess facts that are not given; mark them TO CONFIRM."}
{"role":"user","type":"resource","text":"opsdesk://runbooks/checkout"}
{"code":-32602,"message":"Error invoking prompt method: writePostmortem in com.opsdesk.OpsdeskPrompts./nCause: incident_id is required, like INC-2041.","data":"incident_id is required, like INC-2041."}
```

The engineer typed one id. The model will receive real facts, a structure and the runbook. Press **Check**. It lists and
reads your on-call policy first. Then it reads the prompt's arguments and asks for INC-2041, with and without an audience. It
goes through the brief of INC-2043 fact by fact, and looks for the sections and for the instruction not to guess. At the end it
asks for a search incident (no runbook), with no id at all, and with an unknown one.
:::

:::step{type=try title="The brief meets a model" file="05-prompts/ask.sh" line="9-24"}
So far you have seen only JSON. In a real host, these messages go to a model. `ask.sh` is a very small host: it gets the
prompt's messages from Opsdesk, puts its own rules in front of them (answer in plain text, in at most 130 words; today is
4 December 2026), sends everything to the lab's model, and prints the answer.

First, ask the way most people ask. Without a prompt, the model gets only your words:

```bash run
cd /workspace/05-prompts && bash ask.sh 'Write a postmortem for the card thing.'
```

One of our answers, captured in this lab (the model will use other words for you):

```text
I need a little more context to write an accurate postmortem. What happened with the card, and what do you know about the impact, timeline, root cause, and resolution?

If useful, send rough notes and I’ll turn them into a concise postmortem.
```

We asked ten times. All ten answers asked for the facts, some with an empty form to fill in. That is honest, but the engineer
is where they started. Now the same model, with your prompt and one id:

```bash run
cd /workspace/05-prompts && bash ask.sh write_postmortem '{"incident_id":"INC-2041"}'
```

One of our answers, captured in this lab:

```text
summary
INC-2041 is an open SEV2 affecting card payments in checkout for some shops. The incident was opened 2026-12-03 at 09:12. Current status and recovery state: TO CONFIRM.

impact
Some shops experience card payment timeouts. Number of affected shops, customer impact, duration, and whether other payment methods are affected: TO CONFIRM.

timeline
2026-12-03 09:12: Incident opened.
Start time, investigation steps, mitigations, and recovery updates: TO CONFIRM.

root cause
TO CONFIRM. The checkout runbook says checkout waits for payments-api and recommends checking it when only card payments time out. Whether payments-api is involved has not been confirmed.

actions
- Check checkout’s error rate by payment method.
- If timeouts are limited to cards, investigate payments-api.
- Check whether errors began after a deploy; if so, assess rollback of checkout.
- Confirm scope, cause, mitigation, recovery, and follow-up owners.
```

Go through your own answer and ask of every sentence: where does it come from?

- The id, SEV2, checkout and 09:12 come from the facts in your first message.
- What it says about payments-api, and the first three actions, come from the runbook in your second message.
- The rest says TO CONFIRM, because the brief asks for that. The engineer sees at once which gaps to fill.

Does the instruction not to guess matter? We took it out and asked ten more times. Seven answers were still careful. Three
were not. Two said "The payments team is investigating", and one of these two added "No impact to other payment methods has
been reported". The third gave a cause in its summary: "Checkout requests are timing out while waiting for payments-api".
Nobody had told the model any of this. It sounds right, and in a postmortem that is the danger. With the instruction, none
of ten answers invented a fact.

Ten answers show a direction, not a proof. So a person still reads the draft before it goes out. But that person now has a
draft in which every open point is marked.
:::

:::step{type=history title="Fixed words, a few blanks"}
Prompts are as old as MCP: they were in its first specification, 2024-11-05, next to tools and resources. The idea behind
them is much older. A printed form keeps the careful wording for everybody, and each person fills in a few blanks.

:::photo{src="/lesson-images/mcp-servers/telegram-form.webp" alt="A printed telegram form with labelled lines for the recipient, the message and the sender's name and address" credit="Post of Russia, scanned by Vizu" license="Public domain" source="https://commons.wikimedia.org/wiki/File:%D0%A2%D0%B5%D0%BB%D0%B5%D0%B3%D1%80%D0%B0%D0%BC%D0%BC%D0%B0_%D0%9C%D0%B8%D0%BD%D1%81%D0%B2%D1%8F%D0%B7%D0%B8_%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D0%B8_1993_%D0%B1%D0%BB%D0%B0%D0%BD%D0%BA.jpg"}
A telegram form of the Russian post office, 1993. The printed labels say what goes where ("to where, to whom", the sender's name and address); the sender only fills in the blanks. A prompt with arguments is the same idea: the careful wording is fixed, and the person supplies the few facts that change.
:::

A good form also says what may go into a blank. Your prompt cannot do that yet: the engineer has to know that `INC-2041`
exists. That is your second task.
:::

:::step{type=concept title="Completions: suggestions while typing"}
An engineer filling in `incident_id` does not remember ids. So a client can ask the server for suggestions as they type:
`completion/complete` names what is being filled in (a prompt, or a resource template) and the argument's name and partial
value, and the server answers with a list of values. MCP has had this since its first specification. Since 2025-03-26 a
server also announces it: that is the `completions` entry in the capabilities you saw in chapter 1.

The 2025-06-18 specification added one more thing: the request can carry the **other arguments already chosen**, in
`context`. That is what makes completions smart. If the engineer already chose `service = checkout`, the incident
suggestions should be checkout's, not every incident in the company.

In Spring AI, a method with `@McpComplete(prompt = ...)` completes **every** argument of that prompt, and returns the
suggestions as a `List<String>`. This one belongs to the handover prompt of the worked example, whose only argument is
`team`:

```java
@McpComplete(prompt = "shift_handover")
public List<String> completeHandover(McpSchema.CompleteRequest request) {
    String typed = request.argument().value().toLowerCase();
    return switch (request.argument().name()) {
        case "team" -> Stream.of("payments", "growth", "platform").filter(t -> t.startsWith(typed)).toList();
        default -> List.of();
    };
}
```

For the typed letter `p` it answered, captured in this lab:

```text
{"values":["payments","platform"],"total":2,"hasMore":false}
```

- `request.argument()` is the blank the person is filling in: its `name()`, and in `value()` what is typed so far.
- `request.context()` holds the blanks that are filled in already: `request.context().arguments()` is a map from the
  argument's name to its value. When nothing is filled in yet, `context()` is `null`, so test for that first.
- For the placeholder of a resource template, name the template instead of the prompt: `@McpComplete(uri = ...)`, with the
  template's whole URI. Such a method can simply take a `String value`: what was typed.

Check yourself: the engineer typed `INC-20` and chose no service. What should come back? (Every incident id starting with
INC-20, sorted.)
:::

:::step{type=task task=completions title="Your turn: complete as they type" file="05-prompts/src/main/java/com/opsdesk/OpsdeskPrompts.java" line="36-38"}
Replace the second TODO with suggestions for the prompt, and for the runbooks.

For `write_postmortem`, suggest the values that start with what was typed. `inc-20` finds the same incidents as `INC-20`.

| Argument | Suggest |
|---|---|
| `incident_id` | incident ids, sorted; when the engineer has already chosen a `service`, only that service's incidents |
| `audience` | the three `AUDIENCES` |
| `service` | Kaveri Cloud's services, from `IncidentStore.SERVICES` |

For the template `opsdesk://runbooks/{service}`, suggest the services **that have a runbook** and start with what was typed,
sorted.

Stop Opsdesk with **Ctrl+C** in the first tab, and start it again:

```bash run
cd /workspace/05-prompts && mvn -q -o spring-boot:run
```

MCP's method is `completion/complete`. In the second tab, type `INC-20` without a chosen service, then with checkout chosen,
and then `s` for the runbooks:

```bash run
cd /workspace/05-prompts
bash rpc.sh completion/complete '{"ref":{"type":"ref/prompt","name":"write_postmortem"},"argument":{"name":"incident_id","value":"INC-20"}}' | jq -c .result.completion
bash rpc.sh completion/complete '{"ref":{"type":"ref/prompt","name":"write_postmortem"},"argument":{"name":"incident_id","value":"INC-20"},"context":{"arguments":{"service":"checkout"}}}' | jq -c .result.completion
bash rpc.sh completion/complete '{"ref":{"type":"ref/resource","uri":"opsdesk://runbooks/{service}"},"argument":{"name":"service","value":"s"}}' | jq -c .result.completion
```

Captured in this lab with the finished code:

```text
{"values":["INC-2030","INC-2036","INC-2038","INC-2041","INC-2043","INC-2044"],"total":6,"hasMore":false}
{"values":["INC-2041","INC-2043"],"total":2,"hasMore":false}
{"values":["storefront"],"total":1,"hasMore":false}
```

The second line is the one that matters: the same typing, narrowed by what the engineer already chose. And for the
runbooks, "s" suggests storefront, not search, because search has no runbook to read. Press **Check**. It asks for each of
these, in small letters too, and for an audience and a service.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Spring AI lists `incident_id` as required. A client calls `prompts/get` without it. What happens?
:::
- [ ] Spring AI sends the client an error, before your method runs
- [x] Your method runs all the same, and gets `null` for it
- [ ] Your method runs, and gets an empty text for it
:::explain
We tried it in this lab: Spring AI 2.1 advertises `required` but does not enforce it for prompts. So the method checks its
own arguments; what it throws reaches the client as a JSON-RPC error.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does `completion/complete` carry a `context` with the other arguments?
:::
- [x] So that what the person has chosen already can narrow the next suggestions
- [ ] So that the server can check all arguments before the prompt is sent
- [ ] So that the server need not work out the same suggestions a second time
:::explain
Without the context, the suggestions for `incident_id` are the whole company's incidents. With it, they are checkout's, once
checkout is chosen.
:::
:::

:::step{type=deep-dive title="Go deeper: prompts in practice"}
- **Prompts are product decisions.** A team's best prompts (postmortems, handovers, incident summaries) are knowledge.
  Version them and review them like code. And test every change as you saw it here: a real model, the same cases, several
  answers for each, and a person who counts the sentences that come from nowhere.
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

- tell tools, resources and prompts apart by who decides to use them;
- offer a document as a resource, with an address, a name and a description, and link to it from a tool's answer;
- write a prompt with arguments that builds a careful brief from real data, and embed a resource in it;
- send a prompt's messages to a model, and check where every sentence of the answer comes from;
- check required prompt arguments yourself, because Spring AI 2.1 does not;
- complete arguments as the person types, narrowed by what they already chose.

Next, chapter 6: long answers in pages, and answers sized to the question.
:::
