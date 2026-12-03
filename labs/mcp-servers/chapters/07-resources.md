:::step{type=story title="What the team already knows"}
Kaveri Cloud has learned a lot the hard way, and written it down. The **on-call policy** says how fast to acknowledge a
page and when to roll back before debugging. Each service has a **runbook**: the checks that usually find the problem,
in the order that works. During an incident at 3 a.m., the runbook is what the engineer reads first.

An assistant should read them too. But a runbook is not a tool: nothing happens when you read it, there are no
arguments to choose, and it is the same text every time. MCP has a separate kind of thing for exactly this, alongside
tools and prompts: **resources**, documents and data a client can list and read.

In this chapter Opsdesk offers its on-call policy and its runbooks as resources, and its incident answers point to the
right runbook instead of pasting it in.

:::mission
Offer the on-call policy as a resource and every runbook through one resource template, with a helpful answer for a
missing runbook; then add a resource link from `get_incident` to the incident's runbook.
:::
:::

:::step{type=concept title="Tools act, resources inform" file="07-resources/src/main/java/com/opsdesk/OpsdeskResources.java" line="1-22"}
MCP's three main server features differ in **who decides** to use them:

| Feature | Decided by | Opsdesk example |
|---|---|---|
| **tools** | the model, during a conversation | `search_incidents`, `rollback_deploy` |
| **resources** | the application or the person: attach this document as context | the on-call policy, a runbook |
| **prompts** | the person, from a menu | "draft a postmortem" (chapter 8) |

A resource has a **URI** (its address, like `opsdesk://oncall-policy`), a name, a description, and a **MIME type**
saying what kind of content it is (`text/markdown`, `application/json`). A client asks `resources/list` for what exists
and `resources/read` for one. A host typically shows resources in a picker, so the engineer can attach "checkout
runbook" to the conversation, or lets the model read one it has been pointed to.

When there are many similar documents, a server does not list each one. It offers a **resource template**: a URI with a
placeholder, `opsdesk://runbooks/{service}`. A client fills in the placeholder and reads `opsdesk://runbooks/checkout`.

In Spring AI a resource is a method with `@McpResource(uri = ..., name = ..., description = ..., mimeType = ...)` that
returns the text. If the URI contains `{service}`, Spring AI registers a template and passes the value to the method's
parameter of the same name. Open `OpsdeskResources.java`: it has the `RunbookStore`, which holds the policy
(`RunbookStore.ONCALL_POLICY`) and the runbooks (`runbook(service)`, `services()`).

Check yourself: why is the checkout runbook a resource and not a tool `get_runbook(service)`? (Reading it changes
nothing and needs no decision by the model; as a resource, the engineer or the host can attach it directly, and a
client can list every runbook that exists.)
:::

:::step{type=example title="Worked example: a JSON resource"}
Only to read; it is not in your project. A resource with the list of services and their owners, as JSON:

```java
@Component
public class CatalogResource {

    @McpResource(uri = "opsdesk://services", name = "services", mimeType = "application/json",
            description = "Every Kaveri Cloud service and the team that owns it.")
    public String services() {
        return """
                [{"service":"checkout","team":"payments"},{"service":"payments-api","team":"payments"},
                 {"service":"notifications","team":"platform"},{"service":"search","team":"growth"},
                 {"service":"storefront","team":"platform"}]""";
    }
}
```

We added it to a copy of Opsdesk. Captured in this lab: how it appears in `resources/list`, then a read (the first
entry of the JSON shown):

```text
{"uri":"opsdesk://services","name":"services","description":"Every Kaveri Cloud service and the team that owns it.","mimeType":"application/json"}
{"uri":"opsdesk://services","mimeType":"application/json","first":{"service":"checkout","team":"payments"}}
```

1. One annotation made a readable document: no tool, no arguments.
2. The MIME type tells the client how to treat the text: here, as JSON it can parse.
3. We set no `title`, and Spring AI 2.1 would not send one for a resource anyway: we found that resource titles and
   annotations set on `@McpResource` do not reach the client in this version. Put what matters in `name` and
   `description`.
:::

:::step{type=task task=runbooks title="Your turn: the policy and the runbooks" file="07-resources/src/main/java/com/opsdesk/OpsdeskResources.java" line="18-21"}
In `OpsdeskResources`, add two methods:

1. `@McpResource(uri = "opsdesk://oncall-policy", name = ..., description = ..., mimeType = "text/markdown")` returning
   `RunbookStore.ONCALL_POLICY`.
2. `@McpResource(uri = "opsdesk://runbooks/{service}", ...)` taking `String service` and returning the runbook. For a
   service without one, throw an `IllegalArgumentException` whose message says there is no runbook for it and lists the
   services that have one (`runbooks.services()`).

Restart Opsdesk. MCP's resource methods are `resources/list`, `resources/templates/list` and `resources/read`; with the
same `curl` handshake as before, captured in this lab with the finished code:

```text
{"uri":"opsdesk://oncall-policy","name":"oncall-policy","description":"Kaveri Cloud's on-call rules: how fast to acknowledge, when to page, when to roll back.","mimeType":"text/markdown"}
{"uriTemplate":"opsdesk://runbooks/{service}","name":"runbook","description":"The runbook of one service (like checkout): what to check first, and what to do, during an incident.","mimeType":"text/markdown"}
```

And reading `opsdesk://runbooks/checkout` returns the runbook's text with `"mimeType":"text/markdown"`.

What about a missing runbook? The specification has an error code for "resource not found", -32002. We tried throwing
the SDK's own `McpError.RESOURCE_NOT_FOUND`: Spring AI 2.1 wraps every exception from a resource method in its own
message, with code -32602, so the code you choose does not survive. What does survive is your message. Captured in this
lab, reading `opsdesk://runbooks/search` with the finished code:

```text
{"code":-32602,"message":"Error invoking resource method: runbook in com.opsdesk.OpsdeskResources. /nCause: There is no runbook for search yet. Runbooks exist for: checkout, storefront, payments-api.","data":"There is no runbook for search yet. Runbooks exist for: checkout, storefront, payments-api."}
```

(The `/n` in Spring AI's own text is a typo in the library, not yours.) Your sentence arrives intact in `data`: whoever
reads it learns which runbooks exist. Press **Check**. It lists and reads both resources, and asks for search's runbook.
:::

:::step{type=concept title="Link, do not paste" file="07-resources/src/main/java/com/opsdesk/IncidentTools.java" line="54-60"}
When the assistant looks up INC-2041 with `get_incident`, the checkout runbook is probably useful next. You could paste
the runbook into the answer. That costs tokens on every lookup, mostly for nothing, and the model reads the whole runbook
even when the engineer only asked who owns the incident.

Since the 2025-06-18 specification, a tool result can contain a **resource link** instead: a content item that says
"this resource is relevant", with its URI, name, description and MIME type, but not its text. The client or the model
decides whether to read it. A link costs a few words; the document costs a few hundred.

In Java, a link is `McpSchema.ResourceLink.builder().uri(...).name(...).description(...).mimeType(...).build()`, added to
the result's content list next to the text. Every Opsdesk answer then reads like a good colleague's: "here is the
incident, and the runbook is there if you need it".

:::photo{src="/lesson-images/mcp-servers/cockpit-checklist.webp" alt="A pilot in a dark aircraft cockpit reading a checklist lit by a red light, surrounded by instruments" credit="US Air Force" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Running_the_checklist_(14729226029).jpg"}
A KC-135 co-pilot reads the pre-flight checklist before a refuelling mission, 2014. Pilots do not fly the procedures from memory: the written checklist is at hand, and read when needed. Runbooks offered as resources, and linked from answers, give an assistant the same habit.
:::
:::

:::step{type=task task=resource_links title="Your turn: link the runbook" file="07-resources/src/main/java/com/opsdesk/IncidentTools.java" line="175-177"}
Make `get_incident` add a resource link:

1. Write a helper that takes the incident and its details text and returns a `CallToolResult` whose content is the text,
   then, when `runbooks.runbook(incident.service())` exists, a `ResourceLink` with uri `opsdesk://runbooks/<service>`, a
   name like "checkout runbook", a short description, and mimeType `text/markdown`.
2. Use it in `getIncident` for a found incident.

Restart Opsdesk and look at the raw content of a lookup. Captured in this lab with the finished code:

```text
{"type":"text","text":"INC-2041 (checkout, SEV2, open)\nCard payments time out for some shops\nTeam: payments. Opened: 2026-12-03T09:12."}
{"type":"resource_link","name":"checkout runbook","uri":"opsdesk://runbooks/checkout","description":"What to check first, and what to do, for checkout incidents","mimeType":"text/markdown"}
```

Two content items: the answer, and a pointer. Press **Check**. It looks up a checkout incident and follows the link, and
looks up a search incident, which must not link to a runbook that does not exist.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Opsdesk will offer runbooks for forty services. What is the best way to expose them?
:::
- [ ] Forty resources, one per service
- [x] One resource template, `opsdesk://runbooks/{service}`
- [ ] A tool that returns all forty runbooks at once
:::explain
A template describes the whole family with one entry; clients fill in the service. Forty separate entries crowd every
list, and returning all runbooks at once wastes the model's context.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why add a resource link to `get_incident` instead of the runbook's full text?
:::
- [ ] Links are required by the specification
- [x] The runbook is read only when needed, so ordinary lookups stay short
- [ ] Models cannot read Markdown in tool results
:::explain
Context is a budget. A link tells the model the document exists and where; the model or the person reads it only when
the conversation needs it.
:::
:::

:::step{type=deep-dive title="Go deeper: resources in practice"}
- **Subscriptions.** A client can subscribe to a resource and be told when it changes (`resources/subscribe`, then
  `notifications/resources/updated`); useful for a status page. Chapter 12 shows the 2026 form.
- **Binary resources.** A resource can also be binary data (an image, a PDF), sent base64-encoded as a `blob` with its
  MIME type. A result can embed a whole resource too (an `EmbeddedResource`), when the text is short and always needed.
- **Audience and priority.** The specification lets content carry annotations: who it is for (`user`, `assistant`) and
  how important it is. Spring AI 2.1 did not send the ones we set on resources; test before relying on them.
- **Do not expose everything.** A resource is readable by any connected client. Chapter 13 adds who may read what.
- **Spec and docs:** MCP specification 2025-11-25, "Server Features: Resources" and "Tools: Resource Links"; Spring AI
  reference, "MCP Annotations" (`@McpResource`).
:::

:::step{type=recap}
You can now:

- tell tools, resources and prompts apart by who decides to use them;
- offer a document as a resource with a URI, a name, a description and a MIME type;
- offer a family of documents through one resource template, and answer a missing one helpfully;
- link to a resource from a tool result, so the model reads it only when it needs to.

Next, chapter 8: prompts the engineer picks from a menu, and completions while typing their arguments.
:::
