package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;

import com.opsdesk.DeployStore;
import com.opsdesk.DraftStore;
import com.opsdesk.OpsdeskApplication;
import com.opsdesk.SharedFolder;

/** Chapter 3: a confirmation that travels in the requests, and two copies of Opsdesk that share what they must agree on. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch19Check {

    static final int PORT = Ports.free();

    static final Path SHARED;
    static ConfigurableApplicationContext second;

    static {
        try {
            SHARED = Files.createTempDirectory("ch19-shared");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        System.setProperty("OPSDESK_STATE_SECRET", "check-secret-6f1c0b2e9d4a4f7e8b3c5d6e7f8a9b0c");
        // A key that is written the wrong way can keep Opsdesk from starting at all, so the reason has to come before that.
        String[] problem = keyProblem();
        if (problem != null) R.fail("two_replicas", problem[0], problem[1], problem[2]);
    }

    /** Opsdesk lets in only its own host names, port included: this check's port. */
    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
        r.add("opsdesk.shared-dir", SHARED::toString);
    }

    @AfterAll
    static void stop() {
        if (second != null) second.close();
    }

    static final String RACE = "two copies at once";

    /** The deploy store as it is, but with this one reason another copy of Opsdesk is always a few milliseconds faster. */
    @TestConfiguration
    static class AnotherCopyIsFaster {
        @Bean
        @Primary
        DeployStore racing(SharedFolder shared) {
            return new DeployStore(shared) {
                @Override
                public java.util.Optional<String> rollBack(String service, String from, String reason) {
                    if (RACE.equals(reason)) super.rollBack(service, from, "the other copy");
                    return super.rollBack(service, from, reason);
                }
            };
        }
    }

    @LocalServerPort
    int port;

    @Autowired
    DeployStore deploys;

    @Autowired
    DraftStore drafts;

    static final Pattern HANDLE = Pattern.compile("\\b(rb_[A-Za-z0-9_-]+)");
    static final Pattern CHANGE = Pattern.compile("CHG-\\d+");
    static final Map<String, Object> FORM = Map.of("elicitation", Map.of("form", Map.of()));

    static String draft(Modern m, String service) throws Exception {
        return draft(m, service, "check");
    }

    static String draft(Modern m, String service, String reason) throws Exception {
        var r = m.tool("draft_rollback", Map.of("service", service, "reason", reason));
        Matcher h = HANDLE.matcher(Modern.text(r.result()));
        if (!h.find()) throw new IllegalStateException("draft_rollback made no draft for " + service + ": " + r.last());
        return h.group(1);
    }

    static Modern.Reply ask(Modern m, String handle) throws Exception {
        return m.tool("rollback_deploy", Map.of("handle", handle));
    }

    /** The retry: same tool, the answer under "confirm", and the request state echoed back unchanged. */
    static Modern.Reply retry(Modern m, String handle, Map<String, Object> answer, String state) throws Exception {
        return m.call("tools/call", Map.of("name", "rollback_deploy", "arguments", Map.of("handle", handle),
                "inputResponses", Map.of("confirm", answer), "requestState", state), "rollback_deploy");
    }

    static final Map<String, Object> YES = Map.of("action", "accept", "content", Map.of("confirm", true));
    static final Map<String, Object> UNTICKED = Map.of("action", "accept", "content", Map.of("confirm", false));

    static boolean asks(Modern.Reply r) {
        return "input_required".equals(r.result().path("resultType").asString(""));
    }

    static String state(Modern.Reply r) {
        return r.result().path("requestState").asString("");
    }

    /** The tool ran and refused: isError with a sentence, not a crash. */
    static boolean refused(Modern.Reply r) {
        return r.result().path("isError").asBoolean(false);
    }

    /** What a caller reads: the text of the answer, or the whole message when there is none. */
    static String said(Modern.Reply r) {
        String t = Modern.text(r.result());
        return t.isEmpty() ? r.last().toString() : t;
    }

    /** The change manager presses the button on the approval page. */
    static void approve(int port, String change) throws Exception {
        HttpClient.newHttpClient().send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/approvals/" + change + "/approve"))
                .POST(HttpRequest.BodyPublishers.noBody()).build(), HttpResponse.BodyHandlers.ofString());
    }

    /** The id in the answer to a frozen draft, or null. */
    static String change(Modern.Reply r) {
        Matcher c = CHANGE.matcher(said(r));
        return refused(r) && c.find() ? c.group() : null;
    }

    @Test
    void inputRequired() {
        R.task("input_required", () -> {
            var m = new Modern(port);
            m.capabilities = FORM;
            if (asking(m) && answers(m) && replay(m) && freezeAndVersion(m) && faster(m) && label(m)) {
                R.pass("input_required", "rollback_deploy asks first, with the draft as request state. It rolls back on a ticked yes and on nothing "
                        + "else, and it refuses a confirmation for another draft, a replay, a draft that is out of date, and a frozen service "
                        + "without an approval for this draft.");
            }
        });
    }

    /** The first call: a form, the state, and nothing changed. */
    boolean asking(Modern m) throws Exception {
        String handle = draft(m, "STOREFRONT");
        var first = ask(m, handle);
        if (!asks(first)) {
            R.fail("input_required", "rollback_deploy should first ask the engineer: return an InputRequiredResult with a \"confirm\" form and "
                    + "the handle as requestState.", "resultType input_required", first.last().toString());
            return false;
        }
        JsonNode form = first.result().path("inputRequests").path("confirm");
        String message = form.path("params").path("message").asString("");
        if (!"elicitation/create".equals(form.path("method").asString("")) || !message.contains("storefront") || !message.contains("v302")
                || !message.contains("v301") || !message.contains("check") || state(first).isEmpty()) {
            R.fail("input_required", "the input request \"confirm\" should be an elicitation form whose message names the service, both "
                    + "versions and the reason, with requestState set.", "confirm: Roll storefront back from v302 to v301 ... Reason: check",
                    first.result().toString());
            return false;
        }
        if (!deploys.current("storefront").equals("v302")) {
            R.fail("input_required", "nothing may change before the engineer answers, but storefront was rolled back by the first call.");
            return false;
        }
        String inside = opened(state(first));
        if (inside != null && !inside.equals(handle)) {
            R.fail("input_required", "the sealed state should hold the draft's handle, because the retry has to name the draft that was confirmed. Yours holds something else.", handle, inside);
            return false;
        }
        return true;
    }

    /** What the sealed state holds: the part before the dot is base64 JSON, and "s" is the server's own text. Null when it cannot be read. */
    static String opened(String sealed) {
        try {
            var json = new String(java.util.Base64.getUrlDecoder().decode(sealed.split("\\.")[0]), java.nio.charset.StandardCharsets.UTF_8);
            return tools.jackson.databind.json.JsonMapper.builder().build().readTree(json).path("s").asString(null);
        } catch (RuntimeException e) {
            return null;
        }
    }

    /** Between the look and the change, another copy rolls the same service back: rollBack changes nothing and says so. */
    boolean faster(Modern m) throws Exception {
        Path versions = SHARED.resolve("versions").resolve("search");
        Files.deleteIfExists(versions);
        String h = draft(m, "SEARCH", RACE);
        var late = retry(m, h, YES, state(ask(m, h)));
        String runs = deploys.current("search"), said = said(late);
        Files.deleteIfExists(versions);
        if (!refused(late) || !said.contains(runs)) {
            R.fail("input_required", "another copy of Opsdesk was a few milliseconds faster: after your look and before your change it rolled search back to " + runs
                    + ". So deploys.rollBack changed nothing and returned an empty Optional, and your answer sounds like a success. Look at what rollBack returns.",
                    "isError: ... search runs " + runs + " by now", said);
            return false;
        }
        return true;
    }

    /** What the tool says about itself: it needs a client with forms, and it changes production. */
    boolean label(Modern m) throws Exception {
        var blind = new Modern(port);          // a client that cannot show a form
        var r = ask(blind, draft(blind, "CHECKOUT"));
        if (r.error().path("code").asInt() != -32021) {
            R.fail("input_required", "a client that cannot show a form called rollback_deploy, and your method ran: it got as far as the change freeze, for a rollback that nobody can "
                    + "confirm there. Say in @McpTool what the client must be able to do, with requiredCapabilities. Then Spring AI refuses the call before your code runs.",
                    "error -32021: Missing required client capability", said(r));
            return false;
        }
        for (JsonNode t : m.call("tools/list").result().path("tools")) {
            JsonNode hints = t.path("annotations");
            if ("rollback_deploy".equals(t.path("name").asString("")) && (hints.path("readOnlyHint").asBoolean(false) || !hints.path("destructiveHint").asBoolean(true))) {
                R.fail("input_required", "the list of tools calls rollback_deploy harmless, and a host may then run it without asking anybody. It changes production: "
                        + "destructiveHint = true and readOnlyHint = false in its annotations.", "destructiveHint true, readOnlyHint false",
                        "destructiveHint " + hints.path("destructiveHint") + ", readOnlyHint " + hints.path("readOnlyHint"));
                return false;
            }
        }
        return true;
    }

    /** Another draft under the same state, then the four answers an engineer can give. A new draft each time. */
    boolean answers(Modern m) throws Exception {
        String h = draft(m, "STOREFRONT");
        String sealed = state(ask(m, h));
        String other = draft(m, "SEARCH");
        var swapped = retry(m, other, YES, sealed);
        if (!deploys.current("search").equals("v151") || !deploys.current("storefront").equals("v302") || !refused(swapped)) {
            R.fail("input_required", "the engineer confirmed the storefront draft, and the retry named the search draft with that confirmation. It must be "
                    + "refused. Spring AI's sealed state is bound to the tool, not to its arguments: compare ctx.requestState() with the handle.",
                    "isError, storefront still v302, search still v151",
                    "storefront " + deploys.current("storefront") + ", search " + deploys.current("search") + ": " + said(swapped));
            return false;
        }
        var silent = m.call("tools/call", Map.of("name", "rollback_deploy", "arguments", Map.of("handle", h), "requestState", sealed), "rollback_deploy");
        boolean crashed = refused(silent) && said(silent).matches("(?s).*(Cannot invoke|NullPointer|No value present|\\bnull\\b).*");
        if (!deploys.current("storefront").equals("v302") || crashed || !asks(silent) && !refused(silent)) {
            R.fail("input_required", "a retry brought the state back without an answer to the form. ctx.inputResponse(\"confirm\", ...) is null then, and " + (crashed ? "your method crashed on it."
                    : "your method went on as if somebody had answered.") + " Ask again, as on the first call.", "resultType input_required", said(silent));
            return false;
        }
        var answers = List.of(Map.entry("declined", Map.<String, Object>of("action", "decline")),
                Map.entry("closed the form without an answer (action cancel)", Map.<String, Object>of("action", "cancel")),
                Map.entry("sent the form back with the box not ticked (confirm is false)", UNTICKED));
        for (var a : answers) {
            String d = draft(m, "STOREFRONT");
            var no = retry(m, d, a.getValue(), state(ask(m, d)));
            if (!deploys.current("storefront").equals("v302")) {
                R.fail("input_required", "the engineer " + a.getKey() + ", and storefront was rolled back all the same. Only accept with confirm true is a yes.",
                        "storefront still v302", "storefront " + deploys.current("storefront") + ": " + said(no));
                return false;
            }
            if (refused(no) && said(no).matches("(?s).*(Cannot invoke|NullPointer|No value present).*")) {
                R.fail("input_required", "the engineer " + a.getKey() + ", and your method crashed. Only an accept brings a filled form: for the other two, answer.content() is null. "
                        + "Look at answer.action() first.", "... still runs v302", said(no));
                return false;
            }
            if (!said(no).contains("v302")) {
                R.fail("input_required", "the engineer " + a.getKey() + ". Nothing changed, which is right; the answer should also say which version "
                        + "storefront still runs.", "... still runs v302", said(no));
                return false;
            }
        }
        return true;
    }

    /** A ticked yes rolls back, once. */
    boolean replay(Modern m) throws Exception {
        String h = draft(m, "STOREFRONT");
        String sealed = state(ask(m, h));
        var yes = retry(m, h, YES, sealed);
        if (!deploys.current("storefront").equals("v301") || refused(yes)) {
            R.fail("input_required", "on accept with confirm ticked, roll back. The answer is ctx.inputResponse(\"confirm\", McpSchema.ElicitResult.class).",
                    "storefront on v301", deploys.current("storefront") + ": " + said(yes));
            return false;
        }
        if (!said(yes).contains("v301")) {
            R.fail("input_required", "the rollback worked, and the answer does not say so: name the version that storefront runs now, so that the assistant can tell the engineer.",
                    "storefront rolled back from v302 to v301.", said(yes));
            return false;
        }
        // Later that day the fixed v302 is released again. The old confirmation is still sealed and not yet expired.
        Path versions = SHARED.resolve("versions").resolve("storefront");
        if (Files.exists(versions)) Files.write(versions, List.of("v301", "v302"));
        String before = deploys.current("storefront");
        var again = retry(m, h, YES, sealed);
        if (!refused(again) || !deploys.current("storefront").equals(before)) {
            boolean used = drafts.find(h).map(DraftStore.Draft::used).orElse(false);
            R.fail("input_required", "one confirmation rolled storefront back twice: after v302 was released again, the same retry was sent once more and "
                    + "accepted. Sealed state can be replayed until it expires. " + (used
                    ? "The draft is marked as carried out, but the retry did not look: ask problem(handle) on both calls, not only on the first."
                    : "Use the draft up when the rollback is done (drafts.use)."), "isError: already carried out", said(again));
            return false;
        }
        return true;
    }

    /** payments-api is frozen: each draft needs its own approval, at the question and at the answer, and must not be out of date. */
    boolean freezeAndVersion(Modern m) throws Exception {
        String a = draft(m, "PAYMENTS_API"), b = draft(m, "PAYMENTS_API");
        var frozen = ask(m, a);
        String changeA = change(frozen);
        if (changeA == null && !refused(frozen) && CHANGE.matcher(said(frozen)).find()) {
            R.fail("input_required", "payments-api is frozen, and your answer says so and gives the address. But isError is false, so a client takes it for a success. Every refusal is a "
                    + "ModernResults.error.", "isError true", "isError false: " + said(frozen));
            return false;
        }
        if (changeA == null) {
            R.fail("input_required", "payments-api is in the change freeze and nobody has approved this draft: refuse, and give the address of the approval "
                    + "page (deploys.frozen, approvals.approved, approvals.request, approvals.url).", "isError, with .../approvals/CHG-...", said(frozen));
            return false;
        }
        approve(port, changeA);
        String changeB = change(ask(m, b));
        if (changeB == null) {
            R.fail("input_required", "the change manager approved one draft for payments-api, and another draft went through with that approval. "
                    + "Ask approvals.approved for the handle of this draft.", "isError: this draft needs its own approval", "no refusal");
            return false;
        }
        approve(port, changeB);
        var askA = ask(m, a);
        var askB = ask(m, b);
        if (!asks(askA) || !asks(askB)) {
            R.fail("input_required", "the change manager approved the draft, so rollback_deploy should ask the engineer now "
                    + "(approvals.approved takes the draft's handle).", "resultType input_required",
                    said(asks(askA) ? askB : askA));
            return false;
        }
        Path approval = SHARED.resolve("approvals").resolve(changeA);
        if (Files.exists(approval)) {
            Files.write(approval, Files.readAllLines(approval).stream().map(l -> l.equals("true") ? "false" : l).toList());
            var withdrawn = retry(m, a, YES, state(askA));
            if (!refused(withdrawn) || !deploys.current("payments-api").equals("v89")) {
                R.fail("input_required", "the change manager took the approval back while the form was open, and the retry rolled payments-api back all the same. "
                        + "Look at the freeze and its approval on the retry too, not only on the first call.", "isError, payments-api still v89",
                        "payments-api " + deploys.current("payments-api") + ": " + said(withdrawn));
                return false;
            }
            approve(port, changeA);
        }
        var yes = retry(m, a, YES, state(askA));
        if (!deploys.current("payments-api").equals("v88")) {
            R.fail("input_required", "payments-api is frozen, the draft is approved and the engineer confirmed: now it should roll back.",
                    "payments-api on v88", deploys.current("payments-api") + ": " + said(yes));
            return false;
        }
        var late = retry(m, b, YES, state(askB));
        if (!refused(late) || !deploys.current("payments-api").equals("v88") || !said(late).contains("v88")) {
            R.fail("input_required", "two drafts said \"from v89 to v88\" and both were confirmed. After the first one payments-api runs v88, so the second is out "
                    + "of date: refuse it and say which version runs now. Compare deploys.current(...) with the draft's from() before you act, and look "
                    + "at what deploys.rollBack returns.", "isError: ... runs v88 now", said(late));
            return false;
        }
        var stale = ask(m, b);
        if (asks(stale) || !refused(stale)) {
            R.fail("input_required", "a draft that is out of date still asks the engineer for a confirmation. Compare the versions on the first call too, so "
                    + "nobody confirms something that can no longer happen.", "isError: ... runs v88 now", said(stale));
            return false;
        }
        return true;
    }

    static final String KEY = "spring.ai.mcp.server.modern.request-state-secret";

    /** What is wrong with the sealing key in application.properties: {message, expected, actual}, or null when every copy gets it from the right variable. */
    static String[] keyProblem() {
        var props = new java.util.Properties();
        try (var in = Files.newBufferedReader(Path.of("src/main/resources/application.properties"))) {
            props.load(in);
        } catch (Exception e) {
            return new String[] {"application.properties cannot be read: " + e.getMessage(), KEY + "=${OPSDESK_STATE_SECRET}", "no file"};
        }
        String value = props.getProperty(KEY), want = KEY + "=${OPSDESK_STATE_SECRET}";
        for (int i = 0; i < 3 && value != null && value.matches("\\$\\{[^}:]+}") && props.containsKey(value.substring(2, value.length() - 1)); i++) {
            value = props.getProperty(value.substring(2, value.length() - 1));       // a setting of one's own in between
        }
        if (value == null || value.isBlank()) {
            return new String[] {"set " + KEY + " in application.properties, so every copy seals and opens state with the same key.", want, "no such setting"};
        }
        if (value.contains("$") && !value.contains("${")) {
            return new String[] {"Spring reads a variable only between ${ and }. Without the curly brackets, the key is the word itself, and anybody who reads this file knows it.", want, KEY + "=" + value};
        }
        if (!value.contains("${")) {
            return new String[] {"the request-state key is written in application.properties. Secrets come from the environment: name the variable instead, between ${ and }.", want,
                    KEY + "=(a key in the file)"};
        }
        if (value.matches("(?s).*\\$\\{[^}:]*:.*")) {
            return new String[] {"the placeholder has a default after the colon. A copy started without the variable would run with that default and break confirmations later; without a "
                    + "default it stops at once and says why.", "${OPSDESK_STATE_SECRET}", value};
        }
        if (value.contains("${random.")) {
            return new String[] {"${random...} gives every copy another key, and that is what Opsdesk does already. All copies need the same one: it comes from the environment variable "
                    + "OPSDESK_STATE_SECRET.", "${OPSDESK_STATE_SECRET}", value};
        }
        if (!value.equals("${OPSDESK_STATE_SECRET}")) {
            String name = value.substring(value.indexOf("${") + 2).replaceAll("}.*", "");
            return new String[] {System.getenv(name) == null ? "there is no environment variable " + name + ". The one with the key is called OPSDESK_STATE_SECRET."
                    : "the key comes from " + name + ", which is there for something else. A key seals one thing only: whoever gets that one must not be able to forge confirmations with it.",
                    "${OPSDESK_STATE_SECRET}", value};
        }
        return null;
    }

    @Test
    void twoReplicas() {
        R.task("two_replicas", () -> {
            String[] problem = keyProblem();
            if (problem != null) {
                R.fail("two_replicas", problem[0], problem[1], problem[2]);
                return;
            }
            Files.deleteIfExists(SHARED.resolve("versions").resolve("search"));  // search runs v151 again, whatever the first task did
            int port2 = Ports.free();
            second = new SpringApplicationBuilder(OpsdeskApplication.class)
                    .run("--server.port=" + port2, "--opsdesk.allowed-hosts=127.0.0.1:" + port2, "--opsdesk.shared-dir=" + SHARED,
                            "--spring.main.banner-mode=off");
            var a = new Modern(port);
            var b = new Modern(port2);
            a.capabilities = FORM;
            b.capabilities = FORM;
            var deploysB = second.getBean(DeployStore.class);
            String h = draft(a, "SEARCH");
            var first = ask(a, h);
            if (!asks(first)) {
                R.fail("two_replicas", "rollback_deploy did not ask for a confirmation, so there is nothing to finish on the other copy. Do the first task "
                        + "of this chapter first.", "resultType input_required", said(first));
                return;
            }
            var done = retry(b, h, YES, state(first));
            if (done.error().has("code") || !deploysB.current("search").equals("v150")) {
                R.fail("two_replicas", "one copy asked for the confirmation, and the retry went to the other copy, which could not finish it.",
                        "search rolled back by the second copy", said(done));
                return;
            }
            // The change manager approves on one copy, and the rollback of a frozen service finishes on the other.
            if (Files.isDirectory(SHARED.resolve("versions"))) {
                if (!deploys.current("search").equals("v150")) {
                    R.fail("two_replicas", "copy B rolled search back, and copy A still says it runs " + deploys.current("search")
                            + ". DeployStore keeps the versions in opsdesk.shared-dir; leave that as it was.", "v150", deploys.current("search"));
                    return;
                }
                String c = draft(a, "CHECKOUT");
                String change = change(ask(a, c));
                if (change != null) approve(port2, change);
                var askC = ask(a, c);
                var doneC = retry(b, c, YES, state(askC));
                if (!asks(askC) || !deploys.current("checkout").equals("v412")) {
                    R.fail("two_replicas", "the change manager approved the checkout draft on copy B. Copy A should then ask, and copy B should finish. "
                            + "ApprovalStore keeps the approvals in opsdesk.shared-dir; leave that as it was.", "checkout on v412",
                            deploys.current("checkout") + ": " + said(asks(askC) ? doneC : askC));
                    return;
                }
            }
            R.pass("two_replicas", "Copy A asked for the confirmation, copy B finished the rollback: the same key opened A's sealed state, and both read "
                    + "the same drafts, approvals and versions. The key itself comes from the environment.");
        });
    }
}
