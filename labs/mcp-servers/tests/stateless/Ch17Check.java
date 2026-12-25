package com.opsdesk.check;

import java.util.ArrayList;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import tools.jackson.databind.JsonNode;

import com.opsdesk.ApprovalStore;
import com.opsdesk.DeployStore;

/** Chapter 12: Opsdesk on the 2026-07-28 protocol, with caching hints, and a rollback that asks without a session. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "spring.ai.mcp.server.modern.request-state-secret=" + Ch17Check.SECRET)
class Ch17Check {

    /** The key that seals the state of a question. Every copy of Opsdesk that the check starts has this one. */
    static final String SECRET = "check-only-state-key-for-every-copy-81c5e2d7";

    @LocalServerPort
    int port;

    @Test
    void modernOn() {
        R.task("modern_on", () -> {
            var m = new Modern(port);
            var d = m.call("server/discover");
            var versions = d.result().path("supportedVersions");
            if (d.status() != 200 || !versions.toString().contains("2026-07-28")) {
                R.fail("modern_on", "Opsdesk does not answer server/discover for 2026-07-28. Set spring.ai.mcp.server.protocol=MODERN.",
                        "supportedVersions with 2026-07-28", "HTTP " + d.status() + " " + d.last().path("jsonRpcError").path("message").asString(said(d)));
                return;
            }
            var names = new ArrayList<String>();
            for (JsonNode t : m.call("tools/list").result().path("tools")) names.add(t.path("name").asString());
            if (!names.contains("export_logs")) {
                R.fail("modern_on", "export_logs is missing from tools/list: a modern server skips methods that take McpSyncRequestContext "
                        + "(see the WARN at start-up). Take McpModernSyncRequestContext and McpSyncNotifier instead.", "export_logs", names.toString());
                return;
            }
            if (names.contains("rollback_deploy")) {
                var back = m.tool("rollback_deploy", Map.of("service", "SEARCH", "reason", "the check of chapter 12"));
                if (!back.result().path("isError").asBoolean(false) && "complete".equals(back.result().path("resultType").asString())) {
                    R.fail("modern_on", "rollback_deploy is back on the list, and it changes production without asking an engineer. How a 2026 server asks is the last task of this chapter. Until "
                            + "then, leave the old tool with its McpSyncRequestContext, so that the server skips it.", "no rollback_deploy in tools/list", Modern.text(back.result()));
                    return;
                }
            }
            var r = m.call("tools/call", Map.of("name", "export_logs", "arguments", Map.of("service", "CHECKOUT", "hours", 3),
                    "_meta", Map.of("progressToken", "check-17")), "export_logs");
            var progress = r.notifications("notifications/progress");
            if (progress.size() < 3 || !Modern.text(r.result()).contains("Exported")) {
                R.fail("modern_on", "a 3-hour export with a progress token should send progress after each hour (notifier.progress(done, (double) "
                        + "hours, message)) and then the result.", "3 progress notifications", progress.size() + " notifications; " + r.last());
                return;
            }
            var last = progress.get(progress.size() - 1).path("params");
            if (progress.get(0).path("params").path("progress").asDouble() != 1 || last.path("progress").asDouble() != 3 || last.path("total").asDouble() != 3) {
                R.fail("modern_on", "the progress of a 3-hour export should count the hours that are read: 1 of 3, 2 of 3, 3 of 3.",
                        "progress 1, total 3 ... progress 3, total 3", progress.get(0).path("params") + " ... " + last);
                return;
            }
            var quiet = m.call("tools/call", Map.of("name", "export_logs", "arguments", Map.of("service", "CHECKOUT", "hours", 2)), "export_logs");
            if (!quiet.notifications("notifications/progress").isEmpty()) {
                R.fail("modern_on", "without a progress token, send no progress: check ctx.progressToken() first.");
                return;
            }
            if (quiet.result().path("isError").asBoolean(false) || !Modern.text(quiet.result()).contains("Exported")) {
                R.fail("modern_on", "a client without a progress token should get the same result, only without the progress messages. Here the export failed: "
                        + "ctx.progressToken() is null then, so look before you use it.", "Exported ...", Modern.text(quiet.result()));
                return;
            }
            R.pass("modern_on", "Opsdesk speaks 2026-07-28: server/discover answers, " + names.size() + " tools are listed (export_logs back, on the "
                    + "notifier), and a 3-hour export sent " + progress.size() + " progress notifications without any session.");
        });
    }

    @Test
    void discoveryCache() {
        R.task("discovery_cache", () -> {
            var m = new Modern(port);
            var d = m.call("server/discover").result();
            if (!d.has("ttlMs")) {
                R.fail("discovery_cache", "server/discover has no caching hints yet: finish modern_on first.");
                return;
            }
            if (d.path("ttlMs").asLong() != 3_600_000 || !"public".equals(d.path("cacheScope").asString())) {
                R.fail("discovery_cache", "server/discover should be fresh for an hour and public: spring.ai.mcp.server.modern.discover-ttl=1h and "
                        + "discover-cache-scope=PUBLIC.", "ttlMs 3600000, public", "ttlMs " + d.path("ttlMs") + ", " + d.path("cacheScope"));
                return;
            }
            var t = m.call("tools/list").result();
            if (t.path("ttlMs").asLong() != 300_000 || !"public".equals(t.path("cacheScope").asString())) {
                R.fail("discovery_cache", "lists should be public and fresh for five minutes (list-ttl=5m, list-cache-scope=PUBLIC): long enough to "
                        + "save requests, short enough that a changed list reaches clients soon.", "ttlMs 300000, public", "ttlMs " + t.path("ttlMs") + ", " + t.path("cacheScope"));
                return;
            }
            for (String uri : new String[]{"opsdesk://runbooks/checkout", "opsdesk://oncall-policy"}) {
                var r = m.call("resources/read", Map.of("uri", uri), uri).result();
                if (r.path("ttlMs").asLong() != 3_600_000 || !"public".equals(r.path("cacheScope").asString())) {
                    R.fail("discovery_cache", uri + " is the same for everyone and changes rarely: add ttlMs = 3600000 and cacheScope PUBLIC to its "
                            + "@McpResource.", "ttlMs 3600000, public", "ttlMs " + r.path("ttlMs") + ", " + r.path("cacheScope"));
                    return;
                }
            }
            String timeline = "opsdesk://incidents/INC-2041/timeline";
            var story = m.call("resources/read", Map.of("uri", timeline), timeline).result();
            if (story.path("ttlMs").asLong() != 0) {
                R.fail("discovery_cache", "an incident's timeline grows while people work on the incident, so a copy that is kept for long hides the "
                        + "newest entries. Leave the timeline's @McpResource without caching hints.", "ttlMs 0", "ttlMs " + story.path("ttlMs"));
                return;
            }
            var shot = m.call("resources/read", Map.of("uri", "opsdesk://incidents/INC-2041/screenshot"), "opsdesk://incidents/INC-2041/screenshot").result();
            if (!"private".equals(shot.path("cacheScope").asString())) {
                R.fail("discovery_cache", "incident screenshots can show customers' details: they must stay private, never cached for other callers.",
                        "private", shot.path("cacheScope").asString());
                return;
            }
            if (shot.path("ttlMs").asLong() != 0) {
                R.fail("discovery_cache", "the screenshots stay as they are: their @McpResource needs no ttlMs.", "ttlMs 0", "ttlMs " + shot.path("ttlMs"));
                return;
            }
            R.pass("discovery_cache", "Discovery is public for an hour, lists for five minutes, the runbooks and the on-call policy for an hour; "
                    + "timelines stay fresh and screenshots stay private. A gateway may now share what is safe to share.");
        });
    }

    // ---------- the last task: a rollback that asks, without a session ----------

    static final Map<String, Object> FORM = Map.of("elicitation", Map.of("form", Map.of()));
    static final Map<String, Object> YES = Map.of("action", "accept", "content", Map.of("confirm", true));
    static final String TASK = "modern_rollback", REASON = "INC-2036 slow shop pages";

    @Autowired
    DeployStore deploys;

    @Autowired
    ApprovalStore approvals;

    /** What the pass message says beside the praise: a harmless difference from the table. */
    String remark = "";

    static Modern.Reply send(Modern m, String service, String reason, Map<String, Object> more) throws Exception {
        var p = new java.util.LinkedHashMap<String, Object>(Map.of("name", "rollback_deploy", "arguments", Map.of("service", service, "reason", reason)));
        p.putAll(more);
        try {
            return m.call("tools/call", p, "rollback_deploy");
        } catch (java.net.http.HttpTimeoutException e) {
            throw new Silence();
        }
    }

    /** Opsdesk did not answer at all. */
    static class Silence extends RuntimeException {
    }

    /** The first call: no answer in it. */
    static Modern.Reply ask(Modern m, String service) throws Exception {
        return send(m, service, REASON, Map.of());
    }

    /** The second call: the same tool and arguments, the answer under every key that was asked, and the state as it came. */
    static Modern.Reply answer(Modern m, String service, Modern.Reply question, Map<String, Object> answer, boolean withState) throws Exception {
        var all = new java.util.LinkedHashMap<String, Object>();
        for (String key : question.result().path("inputRequests").propertyNames()) all.put(key, answer);
        var more = new java.util.LinkedHashMap<String, Object>(Map.of("inputResponses", all));
        if (withState && question.result().has("requestState")) more.put("requestState", question.result().path("requestState").asString());
        return send(m, service, REASON, more);
    }

    static boolean asks(Modern.Reply r) {
        return "input_required".equals(r.result().path("resultType").asString(""));
    }

    static boolean error(Modern.Reply r) {
        return r.error().has("code") || r.result().path("isError").asBoolean(false);
    }

    /** What a caller reads: the question, or the text of the answer, or the whole message when there is neither. */
    static String said(Modern.Reply r) {
        if (asks(r)) return "a question: " + question(r).path("message").asString("");
        String t = Modern.text(r.result());
        return (error(r) ? "error: " : "") + (t.isEmpty() ? r.last().path("error").path("message").asString(r.last().toString()) : t);
    }

    static JsonNode question(Modern.Reply r) {
        for (JsonNode q : r.result().path("inputRequests")) return q.path("params");
        return tools.jackson.databind.node.JsonNodeFactory.instance.objectNode();
    }

    static boolean javas(String text) {
        return text.matches("(?s).*(Cannot invoke|NullPointer|No value present|because the return value of|ClassCast|java\\.).*");
    }

    static boolean no(String message, String expected, String actual) {
        R.fail(TASK, message, expected, actual);
        return false;
    }

    @Test
    void modernRollback() {
        R.task(TASK, () -> {
            var m = new Modern(port);
            var d = m.call("server/discover");
            if (d.status() != 200) {
                R.fail(TASK, "Opsdesk does not answer in the 2026-07-28 protocol yet: finish modern_on first.", "supportedVersions with 2026-07-28", "HTTP " + d.status());
                return;
            }
            m.capabilities = FORM;
            boolean good;
            try {
                good = listed(m) && first(m) && notYes(m) && notThis(m) && yes(m) && frozen(m) && refused(m) && copies(m);
            } catch (Silence e) {
                good = no("rollback_deploy gave no answer within 20 seconds. Does it wait for the engineer in the middle of the call? Her answer comes with a call of its own.", "an answer to every call", "nothing");
            }
            if (good) {
                R.pass(TASK, "rollback_deploy is back. It asks, forgets the question, and finishes with the call that brings the answer, on any copy of Opsdesk. Only a yes with the tick, "
                        + "to exactly this change, rolls back; in the freeze only with an approval, which is then used up." + remark);
            }
        });
    }

    boolean listed(Modern m) throws Exception {
        var names = new ArrayList<String>();
        JsonNode t = null;
        for (JsonNode x : m.call("tools/list").result().path("tools")) {
            names.add(x.path("name").asString());
            if ("rollback_deploy".equals(x.path("name").asString())) t = x;
        }
        if (t == null) {
            return no("the list of tools has no rollback_deploy. The old one in IncidentTools takes the context of a session, so this server skips it. Is yours in ModernRollback already? Then look for a line with "
                    + "Skipping method when Opsdesk starts: it names what this server does not accept.", "rollback_deploy", String.join(", ", names));
        }
        var args = new ArrayList<>(t.path("inputSchema").path("properties").propertyNames());
        java.util.Collections.sort(args);
        if (!args.equals(java.util.List.of("reason", "service"))) {
            return no("whoever called rollback_deploy before must not notice a difference: it takes a service and a reason, under these names.", "reason, service", String.join(", ", args));
        }
        JsonNode a = t.path("annotations");
        if (a.path("readOnlyHint").asBoolean(true) || !a.path("destructiveHint").asBoolean(false) || a.path("idempotentHint").asBoolean(true) || a.path("openWorldHint").asBoolean(true)) {
            return no("the labels are not the ones that rollback_deploy had (chapter 4): it changes production, each call goes back one more version, and it stays inside Opsdesk.",
                    "readOnly=false, destructive=true, idempotent=false, openWorld=false", "readOnly=" + a.path("readOnlyHint") + ", destructive=" + a.path("destructiveHint") + ", idempotent="
                            + a.path("idempotentHint") + ", openWorld=" + a.path("openWorldHint"));
        }
        return true;
    }

    /** The first call: a question, and nothing changed. */
    boolean first(Modern m) throws Exception {
        var q = ask(m, "STOREFRONT");
        if (!deploys.current("storefront").equals("v302")) {
            return no("one call for storefront, and it was rolled back at once. Nobody asked the engineer.", "a question, storefront still on v302", said(q));
        }
        if (!asks(q)) {
            return no("the first call for storefront should end with a question for the engineer (resultType input_required)" + (javas(said(q)) ? ", and your method stopped with an exception." : "."),
                    "a question", said(q));
        }
        String text = question(q).path("message").asString("");
        var gaps = new ArrayList<String>();
        for (String must : new String[] {"storefront", "v302", "v301", REASON}) if (!text.toLowerCase().contains(must.toLowerCase())) gaps.add(must);
        if (!gaps.isEmpty()) {
            return no("an engineer who reads your question cannot know what she says yes to. It leaves out " + String.join(", ", gaps) + ".", "the service, both versions and the reason", text);
        }
        JsonNode fields = question(q).path("requestedSchema").path("properties");
        if (fields.size() != 1 || !"boolean".equals(fields.path("confirm").path("type").asString(""))) {
            return no("the form has one checkbox, confirm, and nothing else to fill in.", "{\"confirm\":{\"type\":\"boolean\"}}", fields.toString());
        }
        return true;
    }

    /** The three answers that are no yes. */
    boolean notYes(Modern m) throws Exception {
        for (var a : java.util.List.of(Map.entry("said no (decline)", Map.<String, Object>of("action", "decline")), Map.entry("closed the form (cancel)", Map.<String, Object>of("action", "cancel")),
                Map.entry("sent the form back without the tick", Map.<String, Object>of("action", "accept", "content", Map.of("confirm", false))))) {
            var r = answer(m, "STOREFRONT", ask(m, "STOREFRONT"), a.getValue(), true);
            String who = "the engineer " + a.getKey();
            if (!deploys.current("storefront").equals("v302")) {
                return no(who + ", and storefront was rolled back all the same. Only a yes with the tick is a yes.", "storefront still on v302", said(r));
            }
            if (javas(said(r))) {
                return no(who + ", and your method stopped with an exception. Only an accept brings a filled form: for the two others, there is no content.", "nothing changed, storefront still runs v302", said(r));
            }
            if (asks(r)) {
                return no(who + ", and Opsdesk asked the same thing once more. The answer was there: a person who says no does not want to say it twice.", "nothing changed, storefront still runs v302", said(r));
            }
            if (error(r)) {
                return no(who + ", and your answer is an error. Nothing went wrong: the tool asked, and the person decided. With an error, the model tries again.", "a normal result", said(r));
            }
            if (!said(r).contains("v302")) {
                return no(who + ". Nothing was changed, which is right. Say also which version still runs, so that the model does not report a rollback.", "storefront still runs v302", said(r));
            }
        }
        return true;
    }

    /** A yes that belongs to something else. Asking once more is as safe as the error of the table, so it passes with a remark. */
    boolean notThis(Modern m) throws Exception {
        var other = answer(m, "SEARCH", ask(m, "STOREFRONT"), YES, true);
        if (!deploys.current("search").equals("v151") || !deploys.current("storefront").equals("v302")) {
            return no("Opsdesk asked about storefront, and the engineer said yes. The call that brought this yes named search, and " + (deploys.current("search").equals("v151") ? "storefront" : "search")
                    + " was rolled back. The client sends the arguments anew each time, so they can be others than the ones in the question.", "an error, nothing changed", said(other));
        }
        if (!wary(other, "a yes to storefront arrived with a call for search")) return false;
        var never = answer(m, "SEARCH", ask(m, "STOREFRONT"), YES, false);
        if (!deploys.current("search").equals("v151")) {
            return no("a client sent a yes for search at once, without a state, and Opsdesk had asked nothing about search before. search was rolled back. Whoever leaves out the question gets past the engineer in this way.",
                    "an error, nothing changed", said(never));
        }
        if (!wary(never, "a yes arrived, and Opsdesk had not asked anything")) return false;
        var open = ask(m, "SEARCH");
        var versions = versions();
        if (versions == null) return true;
        versions.get("search").add("v152");
        try {
            var late = answer(m, "SEARCH", open, YES, true);
            if (!deploys.current("search").equals("v152")) {
                return no("while the question was open, somebody deployed v152 of search. The engineer had said yes to \"from v151 to v150\", and your tool took v152 back, which nobody confirmed. Minutes can pass between "
                        + "a question and its answer.", "an error that names v152, nothing changed", said(late));
            }
            if (!wary(late, "another version ran when the yes arrived")) return false;
            if (!said(late).contains("v152")) {
                return no("while the question was open, somebody deployed v152 of search. Nothing was changed, which is right. Name the version that runs now, so that the engineer sees why.", "an error that names v152", said(late));
            }
        } finally {
            versions.get("search").remove("v152");
        }
        return true;
    }

    boolean wary(Modern.Reply r, String what) {
        if (javas(said(r))) return no(what + ". Nothing was changed, but the answer holds Java's words: your method stopped with an exception.", "an error in your own words", said(r));
        if (asks(r)) {
            remark = " One thing to know: when a yes belongs to something else, your tool asks the engineer again, where the table has an error. That is just as safe.";
            return true;
        }
        return error(r) || no(what + ". Nothing was changed, and your answer is a normal result, so a client takes it for a success.", "an error", said(r));
    }

    /** The versions inside the store, so that the check can deploy one; null when the store looks different. */
    @SuppressWarnings("unchecked")
    Map<String, java.util.List<String>> versions() {
        try {
            var f = DeployStore.class.getDeclaredField("versions");
            f.setAccessible(true);
            return (Map<String, java.util.List<String>>) f.get(deploys);
        } catch (ReflectiveOperationException | ClassCastException e) {
            return null;
        }
    }

    boolean yes(Modern m) throws Exception {
        var r = answer(m, "STOREFRONT", ask(m, "STOREFRONT"), YES, true);
        if (!deploys.current("storefront").equals("v301")) {
            return no(asks(r) ? "the engineer said yes, with the tick, and Opsdesk asked once more. The answer comes with the second call, under the name that you gave the question."
                    : "the engineer said yes, with the tick, and storefront was not rolled back.", "storefront on v301", "storefront on " + deploys.current("storefront") + ": " + said(r));
        }
        if (error(r) || asks(r) || !said(r).contains("v302") || !said(r).contains("v301")) {
            return no("storefront went back to v301, and your answer does not say it as it was: from v302 to v301, as a normal result. The assistant tells the engineer what it reads there.",
                    "storefront rolled back from v302 to v301", said(r));
        }
        if (!deploys.log().toString().contains(REASON)) {
            return no("storefront went back, and the reason is not in the deploy log. It is asked for only for that: hand it to deploys.rollBack.", "... (" + REASON + ")", deploys.log().toString());
        }
        return true;
    }

    static final java.util.regex.Pattern PAGE = java.util.regex.Pattern.compile("(http://\\S*?/approvals/(CHG-\\d+))");

    boolean frozen(Modern m) throws Exception {
        var q = ask(m, "CHECKOUT");
        if (!deploys.current("checkout").equals("v413")) {
            return no("checkout is in the change freeze, nobody has approved anything, and it was rolled back.", "checkout still on v413", said(q));
        }
        var page = PAGE.matcher(said(q));
        if (asks(q) || !error(q) || !page.find()) {
            return no(asks(q) ? "checkout is in the change freeze, and nobody has approved this change. Your tool asks the engineer to confirm it all the same: her yes is worth nothing without the approval."
                    : "checkout is in the change freeze. The answer should be an error with the address of the approval page, so that somebody can take it to the change manager.", "an error with .../approvals/CHG-...", said(q));
        }
        var any = ask(m, "SEARCH");
        var never = answer(m, "CHECKOUT", any, YES, false);
        if (!deploys.current("checkout").equals("v413")) {
            return no("checkout is in the change freeze. A client sent a yes at once, without any question before it, and checkout was rolled back without an approval. Look at the freeze on every call.",
                    "checkout still on v413", said(never));
        }
        String url = page.group(1), id = page.group(2);
        int status = java.net.http.HttpClient.newHttpClient().send(java.net.http.HttpRequest.newBuilder(java.net.URI.create(url + "/approve")).POST(java.net.http.HttpRequest.BodyPublishers.noBody()).build(),
                java.net.http.HttpResponse.BodyHandlers.ofString()).statusCode();
        if (status != 200) return no("the approval page that your error names could not be opened.", "HTTP 200", url + ": HTTP " + status);
        var approved = ask(m, "CHECKOUT");
        if (!asks(approved)) {
            return no("the change manager has approved " + id + ", checkout from v413 to v412. Now the engineer should be asked.", "a question", said(approved));
        }
        var declined = answer(m, "CHECKOUT", approved, Map.of("action", "decline"), true);
        if (!deploys.current("checkout").equals("v413")) return no("the engineer said no, and checkout was rolled back all the same.", "checkout still on v413", said(declined));
        var again = ask(m, "CHECKOUT");
        if (!asks(again)) {
            return no("the change manager approved " + id + ". The engineer said no, and when she was ready for it a minute later, the approval was gone. It is used up together with the rollback, and not before.",
                    "a question", said(again));
        }
        var r = answer(m, "CHECKOUT", again, YES, true);
        if (!deploys.current("checkout").equals("v412")) {
            return no("checkout is approved, and the engineer said yes. Now it should go back one version.", "checkout on v412", "checkout on " + deploys.current("checkout") + ": " + said(r));
        }
        if (!said(r).contains(id)) {
            return no("checkout went back, and your answer does not name the approval, so nobody can look it up later.", id, said(r));
        }
        if (!approvals.find(id).map(ApprovalStore.Approval::used).orElse(true)) {
            return no(id + " was approved for one rollback. It has happened, and the approval still counts: when v413 comes back tomorrow, it would allow the next one.", id + " used up", id + " still counts");
        }
        var next = ask(m, "CHECKOUT");
        if (asks(next) || !error(next) || !PAGE.matcher(said(next)).find()) {
            return no("checkout runs v412 now. The next rollback would go to v411, and nobody has approved that one. An approval is for exactly one change.", "an error with a new approval page", said(next));
        }
        return true;
    }

    /** Calls that end with an error, whatever anybody answers. */
    boolean refused(Modern m) throws Exception {
        for (String reason : new String[] {"", "   "}) {
            var r = send(m, "SEARCH", reason, Map.of());
            if (asks(r) || !error(r)) {
                return no("a call without a reason (" + (reason.isEmpty() ? "an empty text" : "only spaces") + ") should end with an error, as in chapter 4: the reason goes in the deploy log.", "an error", said(r));
            }
        }
        var only = ask(m, "NOTIFICATIONS");
        if (asks(only) || !error(only) || javas(said(only)) || !said(only).contains("v20")) {
            return no("notifications has only one version, v20. There is nothing to roll back to, so nobody has to be asked: an error that names the version, as in chapter 4.", "an error naming v20", said(only));
        }
        var blind = new Modern(port);
        var r = ask(blind, "SEARCH");
        if (!deploys.current("search").equals("v151")) return no("a client that cannot show a form called rollback_deploy, and search was rolled back without a question.", "search still on v151", said(r));
        if (asks(r) || !error(r)) {
            return no("a client that cannot show a form (it declares no elicitation) got " + (asks(r) ? "a question. Nobody can answer it there." : "a normal result, so it takes that for a success."), "an error", said(r));
        }
        return true;
    }

    /** The question comes from one copy of Opsdesk, and the answer reaches another one. */
    boolean copies(Modern m) throws Exception {
        int port2 = Ports.free();
        try (var second = new org.springframework.boot.builder.SpringApplicationBuilder(com.opsdesk.OpsdeskApplication.class)
                .run("--server.port=" + port2, "--spring.main.banner-mode=off", "--spring.ai.mcp.server.modern.request-state-secret=" + SECRET)) {
            var b = new Modern(port2);
            b.capabilities = FORM;
            var r = answer(b, "SEARCH", ask(m, "SEARCH"), YES, true);
            if (!second.getBean(DeployStore.class).current("search").equals("v150")) {
                return no("the question came from one copy of Opsdesk, and the load balancer sent the engineer's yes to another one. That copy could do nothing with it. What Opsdesk has to know about an open question "
                        + "must not stay in the memory of one copy.", "search rolled back by the second copy", said(r));
            }
        }
        return true;
    }
}
