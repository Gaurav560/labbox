package com.opsdesk.check;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Set;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Chapter 5: the learner's first resource, then prompts and completions, as a host's menu and argument boxes use them. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch08Check {

    @LocalServerPort
    int port;

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(10)).build();
        c.initialize();
        return c;
    }

    static String firstText(McpSchema.GetPromptResult r) {
        for (var m : r.messages()) if (m.content() instanceof McpSchema.TextContent t) return t.text();
        return "";
    }

    /** What the brief for INC-2043 must hold. (Its facts cannot be mistaken for each other, as "payments" can in INC-2041.) */
    static final Map<String, String> BRIEF = new java.util.LinkedHashMap<>();

    static {
        BRIEF.put("the title (Coupon codes rejected on the mobile app)", "coupon codes rejected on the mobile app");
        BRIEF.put("the service (checkout)", "checkout");
        BRIEF.put("the severity (SEV3)", "sev[- ]?3");
        BRIEF.put("the status (acknowledged)", "acknowledged");
        BRIEF.put("the team (growth)", "growth");
        BRIEF.put("when it was opened (2026-12-03T10:40)", "10:40|2026-12-03|\\b0?3\\.? dec|dec(ember)? 0?3|0?3[./]12|12/0?3");
        BRIEF.put("the section summary", "summary");
        BRIEF.put("the section impact", "impact");
        BRIEF.put("the section timeline", "timeline");
        BRIEF.put("the section root cause", "root[- ]cause");
        BRIEF.put("the section actions", "action");
    }

    /** Many ways to say "do not guess": never invent, use only these facts, write UNKNOWN, mark it TO CONFIRM, ... */
    static final java.util.regex.Pattern NO_GUESSING = java.util.regex.Pattern.compile("(?is)\\b(guess\\w*|invent\\w*|assum\\w*|speculat\\w*|fabricat\\w*|"
            + "hallucinat\\w*|mak(e|ing) (\\w+ )?up|made[- ]up|unknown\\w*|(un)?confirm\\w*|missing|not (given|known|listed|sure|certain|in the)|only|stick to|"
            + "(do not|don.?t) know|leave \\w+ (out|blank|empty|open))\\b");

    static McpSchema.EmbeddedResource embedded(McpSchema.GetPromptResult r) {
        for (var m : r.messages()) if (m.content() instanceof McpSchema.EmbeddedResource e) return e;
        return null;
    }

    /** The brief for one incident when the engineer named no audience; null, and the reason in why, when that is an error. */
    static String withoutAudience(McpSyncClient c, String id, String[] why) {
        try {
            return firstText(c.getPrompt(new McpSchema.GetPromptRequest("write_postmortem", Map.of("incident_id", id))));
        } catch (Exception e) {
            why[0] = String.valueOf(e.getMessage());
            return null;
        }
    }

    /** The first half of the task: the on-call policy as a document that a client can list and read. */
    static boolean policyIsThere(McpSyncClient c) {
        var policy = c.listResources().resources().stream().filter(x -> x.uri().equals("opsdesk://oncall-policy")).findFirst().orElse(null);
        if (policy == null) {
            R.fail("postmortem_prompt", "the list of documents (resources/list) has no opsdesk://oncall-policy yet. Write a method with "
                    + "@McpResource and this address in OpsdeskResources; the step \"Your first resource\" says how.",
                    "opsdesk://oncall-policy", c.listResources().resources().stream().map(McpSchema.Resource::uri).toList().toString());
            return false;
        }
        if (policy.description() == null || policy.description().isBlank()) {
            R.fail("postmortem_prompt", "give the on-call policy a description: it is all that a person or a model sees before opening the document.");
            return false;
        }
        if (!"text/markdown".equals(policy.mimeType())) {
            R.fail("postmortem_prompt", "the on-call policy is written in Markdown: say so in its mimeType.", "text/markdown", String.valueOf(policy.mimeType()));
            return false;
        }
        String text;
        try {
            text = c.readResource(new McpSchema.ReadResourceRequest("opsdesk://oncall-policy")).contents().stream()
                    .filter(McpSchema.TextResourceContents.class::isInstance).map(x -> ((McpSchema.TextResourceContents) x).text())
                    .findFirst().orElse("");
        } catch (Exception e) {
            R.fail("postmortem_prompt", "the on-call policy is in the list, but reading it is an error.", "the policy's text", String.valueOf(e.getMessage()));
            return false;
        }
        if (!text.contains("within 15 minutes") || !text.contains("Roll back before you debug")) {
            R.fail("postmortem_prompt", "opsdesk://oncall-policy should return the text of RunbookStore.ONCALL_POLICY.", "# On-call at Kaveri Cloud ...", text);
            return false;
        }
        return true;
    }

    @Test
    void postmortemPrompt() {
        R.task("postmortem_prompt", () -> {
            try (McpSyncClient c = client()) {
                if (!policyIsThere(c)) return;
                var p = c.listPrompts().prompts().stream().filter(x -> x.name().equals("write_postmortem")).findFirst().orElse(null);
                if (p == null) {
                    R.fail("postmortem_prompt", "your on-call policy is there, now the prompt: no prompt is named write_postmortem. Put "
                            + "@McpPrompt(name = \"write_postmortem\", ...) on a method of OpsdeskPrompts.");
                    return;
                }
                if (p.title() == null || p.title().isBlank() || p.description() == null || p.description().isBlank()) {
                    R.fail("postmortem_prompt", "give the prompt a title (the menu shows it) and a description.");
                    return;
                }
                var args = p.arguments() == null ? List.<McpSchema.PromptArgument>of() : p.arguments();
                var id = args.stream().filter(a -> a.name().equals("incident_id")).findFirst().orElse(null);
                var aud = args.stream().filter(a -> a.name().equals("audience")).findFirst().orElse(null);
                var svc = args.stream().filter(a -> a.name().equals("service")).findFirst().orElse(null);
                if (id == null || !Boolean.TRUE.equals(id.required()) || aud == null || Boolean.TRUE.equals(aud.required())
                        || svc == null || Boolean.TRUE.equals(svc.required())) {
                    R.fail("postmortem_prompt", "the prompt needs three arguments: incident_id (required), and service and audience (optional). "
                            + "Name them with @McpArg(name = ...).", "incident_id required, service and audience optional",
                            args.stream().map(a -> a.name() + (Boolean.TRUE.equals(a.required()) ? " (required)" : "")).toList().toString());
                    return;
                }
                var r = c.getPrompt(new McpSchema.GetPromptRequest("write_postmortem", Map.of("incident_id", "INC-2041", "audience", "leadership")));
                String ask = firstText(r);
                for (String must : List.of("INC-2041", "Card payments time out", "leadership", "timeline", "root cause")) {
                    if (!ask.toLowerCase().contains(must.toLowerCase())) {
                        R.fail("postmortem_prompt", "the prompt's first message should hold the incident's facts, the audience and the sections to "
                                + "write; \"" + must + "\" is missing.", "facts, audience, sections", ask);
                        return;
                    }
                }
                String[] why = {null};
                String brief = withoutAudience(c, "INC-2043", why);
                if (brief == null) {
                    R.fail("postmortem_prompt", "asked for INC-2043 without an audience, the prompt ends with an error. The argument is optional, so your method gets null for it: look at that "
                            + "before you use it. (A list made with List.of throws an exception for contains(null), too.)", "a brief for engineers", why[0]);
                    return;
                }
                var gaps = BRIEF.entrySet().stream().filter(e -> !java.util.regex.Pattern.compile("(?i)" + e.getValue()).matcher(brief).find())
                        .map(Map.Entry::getKey).toList();
                if (!gaps.isEmpty()) {
                    R.fail("postmortem_prompt", "the check asked for the brief of INC-2043. It leaves out " + String.join(", ", gaps) + ". The model knows only "
                            + "what the brief says.", "every fact, and the five sections", brief);
                    return;
                }
                if (!NO_GUESSING.matcher(brief).find()) {
                    R.fail("postmortem_prompt", "the facts and the sections are there, but nothing tells the model what to do where a fact is missing. Then it fills "
                            + "the gap by itself, and it sounds right. Tell it not to guess.", "an instruction not to guess", brief);
                    return;
                }
                var rb = embedded(r);
                if (rb == null || !"opsdesk://runbooks/checkout".equals(rb.resource().uri())
                        || !(rb.resource() instanceof McpSchema.TextResourceContents t) || !t.text().contains("checkout runbook")) {
                    R.fail("postmortem_prompt", "embed checkout's runbook in the prompt (an EmbeddedResource with uri opsdesk://runbooks/checkout), "
                            + "so the model writes the postmortem with it.", "opsdesk://runbooks/checkout, with the runbook's text", rb == null
                                    ? "no embedded resource in " + r.messages().size() + (r.messages().size() == 1 ? " message" : " messages") : String.valueOf(rb.resource().uri()));
                    return;
                }
                String plain = firstText(c.getPrompt(new McpSchema.GetPromptRequest("write_postmortem", Map.of("incident_id", "INC-2041"))));
                if (!plain.contains("engineers")) {
                    R.fail("postmortem_prompt", "without an audience, write for engineers.", "engineers", plain);
                    return;
                }
                if (embedded(c.getPrompt(new McpSchema.GetPromptRequest("write_postmortem", Map.of("incident_id", "INC-2044")))) != null) {
                    R.fail("postmortem_prompt", "INC-2044 is a search incident, and search has no runbook, so nothing should be embedded. Take the service of the "
                            + "incident itself (the argument service may be empty), and embed only when the store has a runbook for it.");
                    return;
                }
                for (Map<String, Object> bad : List.<Map<String, Object>>of(Map.of(), Map.of("incident_id", "INC-9999"))) {
                    String error;
                    try {
                        c.getPrompt(new McpSchema.GetPromptRequest("write_postmortem", bad));
                        R.fail("postmortem_prompt", "a missing or unknown incident_id should be an error: Spring AI does not enforce required "
                                + "arguments, so check it yourself and throw.", "an error", bad.toString());
                        return;
                    } catch (Exception expected) {
                        error = String.valueOf(expected.getMessage());
                    }
                    String must = bad.isEmpty() ? "incident_id" : "INC-9999";
                    if (!error.contains(must)) {
                        R.fail("postmortem_prompt", bad.isEmpty() ? "without an incident_id you do answer with an error, but it does not say what is "
                                + "missing. Check for null first, and name the argument incident_id in your sentence."
                                : "for the unknown incident INC-9999 you do answer with an error, but it does not name the id.",
                                "an error that names " + must, error);
                        return;
                    }
                }
                R.pass("postmortem_prompt", "The on-call policy is in the list of documents, and a client can read it. write_postmortem turns "
                        + "a menu click into a full brief: the incident's facts, the audience, the sections, and the runbook embedded. A missing or "
                        + "unknown incident is refused.");
            }
        });
    }

    List<String> complete(McpSyncClient c, McpSchema.CompleteReference ref, String arg, String value, Map<String, String> context) {
        var req = context == null
                ? new McpSchema.CompleteRequest(ref, new McpSchema.CompleteRequest.CompleteArgument(arg, value))
                : new McpSchema.CompleteRequest(ref, new McpSchema.CompleteRequest.CompleteArgument(arg, value),
                        new McpSchema.CompleteRequest.CompleteContext(context));
        return c.completeCompletion(req).completion().values();
    }

    @Test
    void completions() {
        R.task("completions", () -> {
            try (McpSyncClient c = client()) {
                if (c.listPrompts().prompts().stream().noneMatch(x -> x.name().equals("write_postmortem"))) {
                    R.fail("completions", "write the write_postmortem prompt first (task postmortem_prompt).");
                    return;
                }
                var prompt = new McpSchema.PromptReference("write_postmortem");
                List<String> all;
                try {
                    all = complete(c, prompt, "incident_id", "INC-204", null);
                } catch (Exception e) {
                    R.fail("completions", "your completion method threw an exception for incident_id \"INC-204\", with no other argument filled in "
                            + "yet. request.context() is null then: test for that first.", "suggestions", String.valueOf(e.getMessage()));
                    return;
                }
                if (all.isEmpty()) {
                    R.fail("completions", "no suggestions came back for incident_id \"INC-204\". Add a method with "
                            + "@McpComplete(prompt = \"write_postmortem\") that suggests values for its arguments.", "[INC-2041, INC-2043, INC-2044]", "[]");
                    return;
                }
                if (!all.equals(List.of("INC-2041", "INC-2043", "INC-2044"))) {
                    R.fail("completions", "for incident_id \"INC-204\", suggest every incident id that starts with it, sorted.", "[INC-2041, INC-2043, INC-2044]", all.toString());
                    return;
                }
                var small = complete(c, prompt, "incident_id", "inc-204", null);
                if (!small.equals(all)) {
                    R.fail("completions", "an engineer who types inc-204 in small letters should get the same suggestions as for INC-204.",
                            all.toString(), small.toString());
                    return;
                }
                var six = complete(c, prompt, "incident_id", "INC-20", null);
                if (!six.equals(List.of("INC-2030", "INC-2036", "INC-2038", "INC-2041", "INC-2043", "INC-2044"))) {
                    boolean onlyOrder = Set.copyOf(six).equals(Set.of("INC-2030", "INC-2036", "INC-2038", "INC-2041", "INC-2043", "INC-2044"));
                    R.fail("completions", onlyOrder ? "for INC-20 the right six ids come back, but not sorted." : "for INC-20 and no service, suggest every incident whose id starts with it, also "
                            + "the resolved ones: a postmortem is mostly written about those.", "[INC-2030, INC-2036, INC-2038, INC-2041, INC-2043, INC-2044]", six.toString());
                    return;
                }
                var checkout = complete(c, prompt, "incident_id", "INC-20", Map.of("service", "checkout"));
                if (!checkout.equals(List.of("INC-2041", "INC-2043"))) {
                    R.fail("completions", "when the service argument is already checkout (it arrives in the request's context), suggest only "
                            + "checkout's incidents.", "[INC-2041, INC-2043]", checkout.toString());
                    return;
                }
                var aud = complete(c, prompt, "audience", "l", null);
                if (!aud.equals(List.of("leadership"))) {
                    R.fail("completions", "for audience \"l\", suggest leadership.", "[leadership]", aud.toString());
                    return;
                }
                var svc = complete(c, prompt, "service", "s", null);
                if (!Set.copyOf(svc).equals(Set.of("search", "storefront"))) {
                    R.fail("completions", "for service \"s\", suggest the services that start with it (IncidentStore.SERVICES).", "[search, storefront]", svc.toString());
                    return;
                }
                List<String> rb;
                try {
                    rb = complete(c, new McpSchema.ResourceReference("opsdesk://runbooks/{service}"), "service", "s", null);
                } catch (Exception e) {
                    R.fail("completions", "your completion method for the runbook template threw an exception for \"s\".", "[storefront]", String.valueOf(e.getMessage()));
                    return;
                }
                if (rb.isEmpty()) {
                    R.fail("completions", "no suggestions came back for the runbook template and \"s\". Add a method with "
                            + "@McpComplete(uri = \"opsdesk://runbooks/{service}\").", "[storefront]", "[]");
                    return;
                }
                if (!rb.equals(List.of("storefront"))) {
                    R.fail("completions", "for the runbook template, suggest only services that have a runbook: \"s\" is storefront (search has none).",
                            "[storefront]", rb.toString());
                    return;
                }
                var every = complete(c, new McpSchema.ResourceReference("opsdesk://runbooks/{service}"), "service", "", null);
                if (!every.equals(List.of("checkout", "payments-api", "storefront"))) {
                    R.fail("completions", "before anything is typed for the runbook template, suggest every service that has a runbook, sorted.",
                            "[checkout, payments-api, storefront]", every.toString());
                    return;
                }
                R.pass("completions", "Typing INC-20 now suggests real incidents, only checkout's once checkout is chosen; audiences and runbook "
                        + "services complete too. The engineer picks instead of remembering ids.");
            }
        });
    }
}
