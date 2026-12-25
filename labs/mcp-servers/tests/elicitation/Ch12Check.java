package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import io.modelcontextprotocol.spec.McpSchema.ElicitResult;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import com.opsdesk.ApprovalStore;
import com.opsdesk.DeployStore;

/** Chapter 7: a person in the loop, through the client. Opsdesk waits 8 seconds for an answer here, so the check can wait too. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "spring.ai.mcp.server.request-timeout=8s")
class Ch12Check {

    @LocalServerPort
    int port;

    @Autowired
    DeployStore deploys;

    @Autowired
    ApprovalStore approvals;

    /** A client that answers forms with whatever `form` holds, and URL requests with `url`, recording both. With `silent` set, nobody answers. */
    class Person {
        final AtomicReference<ElicitResult> form = new AtomicReference<>();
        final AtomicReference<ElicitResult> url = new AtomicReference<>(new ElicitResult(ElicitResult.Action.ACCEPT, null));
        final List<McpSchema.ElicitFormRequest> forms = new CopyOnWriteArrayList<>();
        final List<McpSchema.ElicitUrlRequest> urls = new CopyOnWriteArrayList<>();
        final List<String> completed = new CopyOnWriteArrayList<>();
        volatile CountDownLatch silent;
        McpSyncClient client;

        Person(boolean canAsk, boolean canOpenUrls) {
            var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
            var spec = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(45));
            if (canAsk) {
                spec.capabilities(McpSchema.ClientCapabilities.builder().elicitation(true, canOpenUrls).build())
                        .elicitation(r -> { forms.add(r); hold(); return form.get(); });
                if (canOpenUrls) {
                    spec.urlElicitation(r -> { urls.add(r); return url.get(); })
                            .elicitationCompleteConsumer(n -> completed.add(n.elicitationId()));
                }
            }
            client = spec.build();
            client.initialize();
        }

        void hold() {
            var s = silent;
            if (s == null) return;
            try {
                s.await(40, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }

        McpSchema.CallToolResult rollback(String service, String reason) {
            return client.callTool(new McpSchema.CallToolRequest("rollback_deploy", Map.of("service", service, "reason", reason)));
        }
    }

    static String text(McpSchema.CallToolResult r) {
        return r.content().stream().filter(x -> x instanceof McpSchema.TextContent)
                .map(x -> ((McpSchema.TextContent) x).text()).reduce("", (a, b) -> a + b);
    }

    static ElicitResult answer(ElicitResult.Action action, Boolean confirm) {
        return new ElicitResult(action, confirm == null ? null : Map.of("confirm", confirm));
    }

    @Test
    void confirmRollback() {
        R.task("confirm_rollback", () -> {
            String noAnswer;
            var p = new Person(true, false);
            try (var c = p.client) {
                p.form.set(answer(ElicitResult.Action.ACCEPT, true));
                var r = p.rollback("STOREFRONT", "INC-2036 slow shop pages");
                if (p.forms.isEmpty()) {
                    R.fail("confirm_rollback", deploys.current("storefront").equals("v301")
                            ? "storefront was rolled back without asking. Ask first: ctx.elicit(e -> e.message(...), RollbackConfirmation.class)."
                            : "rollback_deploy asked nothing. Add an McpSyncRequestContext parameter and ask with ctx.elicit(..., RollbackConfirmation.class).",
                            "a form elicitation", text(r));
                    return;
                }
                String msg = p.forms.get(0).message();
                if (!msg.contains("storefront") || !msg.contains("v302") || !msg.contains("v301")) {
                    R.fail("confirm_rollback", "the question must say exactly what will happen: the service and both versions, like "
                            + "\"Roll storefront back from v302 to v301 in production?\"", "storefront, v302 and v301", msg);
                    return;
                }
                if (!msg.contains("INC-2036 slow shop pages")) {
                    R.fail("confirm_rollback", "the engineer should also read why: put the reason that was given into the question.", "INC-2036 slow shop pages", msg);
                    return;
                }
                Object schema = p.forms.get(0).requestedSchema() == null ? null : p.forms.get(0).requestedSchema().get("properties");
                if (!(schema instanceof Map<?, ?> fields) || !fields.keySet().equals(java.util.Set.of("confirm"))) {
                    R.fail("confirm_rollback", "the engineer should see one checkbox, confirm, and nothing else to fill in. Ask with the form RollbackConfirmation.", "confirm",
                            schema instanceof Map<?, ?> other ? String.join(", ", other.keySet().stream().map(String::valueOf).sorted().toList()) : "no form");
                    return;
                }
                if (!deploys.current("storefront").equals("v301")) {
                    R.fail("confirm_rollback", "the engineer accepted with confirm ticked, but storefront was not rolled back.", "v301", deploys.current("storefront") + ": " + text(r));
                    return;
                }
                for (var a : List.of(ElicitResult.Action.DECLINE, ElicitResult.Action.CANCEL, ElicitResult.Action.ACCEPT)) {
                    p.form.set(a == ElicitResult.Action.ACCEPT ? answer(a, false) : answer(a, null));
                    var rr = p.rollback("SEARCH", "INC-2044 stale prices");
                    String what = a == ElicitResult.Action.ACCEPT ? "accept without confirm ticked" : a.name().toLowerCase();
                    if (!deploys.current("search").equals("v151")) {
                        R.fail("confirm_rollback", "on " + what + ", nothing may change, but search was rolled back.", "v151", deploys.current("search"));
                        return;
                    }
                    if (!text(rr).contains("v151")) {
                        R.fail("confirm_rollback", "on " + what + ", tell the model clearly that nothing changed, with the version still running (v151), "
                                + "so it does not report a rollback that never happened.", "a text with v151", text(rr));
                        return;
                    }
                    if (Boolean.TRUE.equals(rr.isError())) {
                        R.fail("confirm_rollback", "on " + what + ", your answer is an error. Nothing went wrong: the tool asked, and the person decided. Return a normal result (Results.ok); "
                                + "an error makes the model try again.", "a normal result", "an error: " + text(rr));
                        return;
                    }
                }
                // Nobody answers: Opsdesk gives up after its request timeout, and the tool must say what that means.
                p.form.set(answer(ElicitResult.Action.DECLINE, null));
                p.silent = new CountDownLatch(1);
                McpSchema.CallToolResult unanswered;
                try {
                    unanswered = p.rollback("SEARCH", "INC-2044 stale prices");
                } finally {
                    p.silent.countDown();
                }
                if (!deploys.current("search").equals("v151")) {
                    R.fail("confirm_rollback", "nobody answered the question, but search was rolled back. No answer is not a yes.", "v151", deploys.current("search"));
                    return;
                }
                if (!text(unanswered).contains("v151")) {
                    R.fail("confirm_rollback", !text(unanswered).matches("(?s).*(Exception|Did not observe|java\\.).*") ? "nobody answered the question. Your answer says so, but not which version "
                            + "still runs. The model needs that too, as for the other answers." : "nobody answered the question, and the model got the words of a Java exception. Catch what ctx.elicit throws when "
                            + "no answer comes, and say that nothing changed and which version still runs, as for the other answers.", "a text with v151", text(unanswered));
                    return;
                }
                noAnswer = text(unanswered);
                if (noAnswer.contains("Exception") || noAnswer.contains("Did not observe")) {
                    R.fail("confirm_rollback", "nobody answered the question, and the answer still holds the words of a Java exception. They tell the model nothing that it can use. Say in your own "
                            + "words what happened; the exception may go into the log.", "your own words", noAnswer);
                    return;
                }
                if (!Boolean.TRUE.equals(unanswered.isError())) {
                    R.fail("confirm_rollback", "nobody answered the question, and your tool calls that a normal result. A no is a decision; silence is not. The tool could not find out what the "
                            + "person wants, so return Results.error.", "an error", "a normal result: " + noAnswer);
                    return;
                }
            }
            var q = new Person(false, false);
            try (var c = q.client) {
                var r = q.rollback("SEARCH", "INC-2044 stale prices");
                if (!deploys.current("search").equals("v151") || !Boolean.TRUE.equals(r.isError())) {
                    R.fail("confirm_rollback", "a client without elicitation cannot ask the engineer. Check ctx.elicitEnabled() first and return "
                            + "Results.error saying nothing changed; never roll back unconfirmed.", "isError true, search on v151",
                            "isError " + r.isError() + ", search on " + deploys.current("search"));
                    return;
                }
                if (text(r).equals(noAnswer)) {
                    R.fail("confirm_rollback", "a client that cannot ask gets the same words as an engineer who did not answer. So the model will try again, and again nobody is "
                            + "asked. Check ctx.elicitEnabled() first, and say why: this client cannot ask the engineer.", "an error that gives this reason", text(r));
                    return;
                }
            }
            R.pass("confirm_rollback", "storefront went back to v301 only after the engineer confirmed. Declined, cancelled, unticked, no answer at "
                    + "all, or a client that cannot ask: search stayed on v151 every time, and the model was told so.");
        });
    }

    /** The change manager presses Approve on the page of a request. Returns the HTTP status. */
    static int approve(String page) throws Exception {
        return HttpClient.newHttpClient().send(HttpRequest.newBuilder(URI.create(page + "/approve")).POST(HttpRequest.BodyPublishers.noBody()).build(),
                HttpResponse.BodyHandlers.ofString()).statusCode();
    }

    @Test
    void urlApproval() {
        R.task("url_approval", () -> {
            String remark;
            var p = new Person(true, true);
            try (var c = p.client) {
                p.form.set(answer(ElicitResult.Action.ACCEPT, true));
                var r = p.rollback("CHECKOUT", "INC-2041 card timeouts");
                if (!deploys.current("checkout").equals("v413")) {
                    R.fail("url_approval", "checkout is in the festival sale change freeze (deploys.frozen), but it was rolled back without the change "
                            + "manager's approval.", "v413 until approved", deploys.current("checkout"));
                    return;
                }
                if (p.urls.isEmpty()) {
                    R.fail("url_approval", "during a freeze, open an approval request (approvals.request) and send its page to the client as a URL "
                            + "elicitation: ctx.elicit(new McpSchema.ElicitUrlRequest(message, url, id, null)).", "a URL elicitation", text(r));
                    return;
                }
                var u = p.urls.get(0);
                if (u.url() == null || !u.url().contains("/approvals/") || u.elicitationId() == null || u.elicitationId().isBlank()) {
                    R.fail("url_approval", "the URL elicitation needs the approval page (approvals.url) and an elicitationId (the approval's id).",
                            "/approvals/CHG-...", u.url() + ", id " + u.elicitationId());
                    return;
                }
                String wish = Words.nothingYet(text(r), "v413");
                if (!text(r).contains(u.elicitationId()) || wish == null) {
                    R.fail("url_approval", "the engineer has the page now. Your answer should tell the model two things: which request is open, and that nothing was changed yet. Without the second, "
                            + "it may report a rollback that never happened.", u.elicitationId() + " is open, nothing was changed yet", text(r));
                    return;
                }
                remark = wish;
                if (!p.forms.isEmpty()) {
                    R.fail("url_approval", "do not ask the engineer to confirm before the change is approved: stop after sending the approval page, "
                            + "and say that nothing changed yet.");
                    return;
                }
                // The model asks once more while the first request is still open. The change manager approves the first one for now.
                p.rollback("CHECKOUT", "INC-2041 card timeouts");
                int status = approve(u.url());
                for (int i = 0; i < 100 && !p.completed.contains(u.elicitationId()); i++) Thread.sleep(100); // up to ten seconds, for a very busy computer
                if (status != 200 || !p.completed.contains(u.elicitationId())) {
                    R.fail("url_approval", "approving the request on its page should reach the client as notifications/elicitation/complete for the same id. "
                            + "Pass ctx.sessionId() to approvals.request, and use the approval's id as the elicitationId.",
                            u.elicitationId(), "HTTP " + status + ", completed " + p.completed);
                    return;
                }
                p.form.set(answer(ElicitResult.Action.DECLINE, null));
                var no = p.rollback("CHECKOUT", "INC-2041 card timeouts");
                if (!deploys.current("checkout").equals("v413")) {
                    R.fail("url_approval", "the change was approved, but the engineer declined the confirmation, and checkout was rolled back all the same.",
                            "v413", deploys.current("checkout") + ": " + text(no));
                    return;
                }
                boolean asked = !p.forms.isEmpty();
                p.form.set(answer(ElicitResult.Action.ACCEPT, true));
                var again = p.rollback("CHECKOUT", "INC-2041 card timeouts");
                if (asked && deploys.current("checkout").equals("v413")) {
                    R.fail("url_approval", "the change was approved. The engineer declined the confirmation once and said yes the next time, but by then the "
                            + "approval was gone. Use it up (approvals.use) only after the rollback has happened.", "v412 after confirming",
                            deploys.current("checkout") + ": " + text(again));
                    return;
                }
                if (!deploys.current("checkout").equals("v412") || p.forms.isEmpty()) {
                    R.fail("url_approval", "once approved, the next rollback_deploy should ask the engineer to confirm and then roll back.",
                            "v412 after confirming", deploys.current("checkout") + ": " + text(again));
                    return;
                }
                var used = p.urls.stream().map(McpSchema.ElicitUrlRequest::elicitationId).filter(text(again)::contains).findFirst();
                if (used.isEmpty()) {
                    R.fail("url_approval", "the rollback worked, but its answer does not name the approval it used, so nobody can look it up later.",
                            u.elicitationId(), text(again));
                    return;
                }
                if (!approvals.find(used.get()).map(ApprovalStore.Approval::used).orElse(true)) {
                    R.fail("url_approval", used.get() + " was approved for one rollback. The rollback has happened, but the approval still counts: if v413 is "
                            + "deployed again tomorrow, it would allow the next one. Use it up after the rollback (approvals.use).",
                            used.get() + " used", used.get() + " still open");
                    return;
                }
                // The other request for v413 to v412 is approved late. The next rollback would go from v412 to v411, which nobody approved.
                for (var other : p.urls) {
                    if (!other.elicitationId().equals(used.get())) approve(other.url());
                }
                var third = p.rollback("CHECKOUT", "INC-2041 card timeouts");
                if (!deploys.current("checkout").equals("v412")) {
                    R.fail("url_approval", "the change manager approved checkout from v413 to v412. The next rollback went from v412 to v411, which nobody "
                            + "approved. An approval is for one exact change: the service, the version it runs and the version it goes back to.",
                            "v412 until a new approval", deploys.current("checkout") + ": " + text(third));
                    return;
                }
            }
            for (boolean canAsk : new boolean[] {true, false}) {
                var q = new Person(canAsk, false);
                try (var c = q.client) {
                    q.form.set(answer(ElicitResult.Action.ACCEPT, true));
                    var r = q.rollback("PAYMENTS_API", "INC-2038 settlement stuck");
                    String who = canAsk ? "a client that declared only form mode" : "a client that declared no elicitation at all";
                    if (!deploys.current("payments-api").equals("v89")) {
                        R.fail("url_approval", who + " asked for a rollback of payments-api, which is in the freeze too, and it was rolled back without an approval.",
                                "v89", deploys.current("payments-api") + ": " + text(r));
                        return;
                    }
                    String where = "In ctx.clientCapabilities(), " + (canAsk ? "elicitation().url()" : "elicitation()") + " is null for this client. ";
                    String wrong = null;
                    if (text(r).contains("must be configured with")) {
                        wrong = " did not say that it can open pages, but rollback_deploy tried to send it a URL elicitation (the specification says MUST NOT, and "
                                + "the SDK refused). " + where + "Look first, and return Results.error with the approval page's address, so that a person can still open it.";
                    } else if (text(r).contains("because the return value of")) {
                        wrong = " made rollback_deploy stop with a NullPointerException. " + where + "Look at each part before you use it, and return Results.error with "
                                + "the approval page's address.";
                    } else if (!text(r).contains("/approvals/")) {
                        wrong = " got an answer without the approval page's address, so nobody can approve the change. Put the address (approvals.url) into the error.";
                    } else if (!Boolean.TRUE.equals(r.isError())) {
                        wrong = " got the page's address, but as a normal result. Nothing was rolled back, so return Results.error.";
                    }
                    if (wrong != null) {
                        R.fail("url_approval", who + wrong, "isError true, with the page's address", "isError " + r.isError() + ": " + text(r));
                        return;
                    }
                }
            }
            R.pass("url_approval", "During the freeze, checkout's rollback opened a change approval page instead of acting; approving it told the "
                    + "client (elicitation complete), and the next call rolled back after the engineer confirmed. The approval counted for that one change only, "
                    + "and a client that cannot open pages got the address." + remark);
        });
    }
}
