package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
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

import com.opsdesk.DeployStore;

/** Chapter 7: a person in the loop, through the client. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch12Check {

    @LocalServerPort
    int port;

    @Autowired
    DeployStore deploys;

    /** A client that answers forms with whatever `form` holds, and URL requests with `url`, recording both. */
    class Person {
        final AtomicReference<ElicitResult> form = new AtomicReference<>();
        final AtomicReference<ElicitResult> url = new AtomicReference<>(new ElicitResult(ElicitResult.Action.ACCEPT, null));
        final List<McpSchema.ElicitFormRequest> forms = new CopyOnWriteArrayList<>();
        final List<McpSchema.ElicitUrlRequest> urls = new CopyOnWriteArrayList<>();
        final List<String> completed = new CopyOnWriteArrayList<>();
        McpSyncClient client;

        Person(boolean canAsk, boolean canOpenUrls) {
            var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
            var spec = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(10));
            if (canAsk) {
                spec.capabilities(McpSchema.ClientCapabilities.builder().elicitation(true, canOpenUrls).build())
                        .elicitation(r -> { forms.add(r); return form.get(); });
                if (canOpenUrls) {
                    spec.urlElicitation(r -> { urls.add(r); return url.get(); })
                            .elicitationCompleteConsumer(n -> completed.add(n.elicitationId()));
                }
            }
            client = spec.build();
            client.initialize();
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
            }
            R.pass("confirm_rollback", "storefront went back to v301 only after the engineer confirmed. Declined, cancelled, unticked, or a "
                    + "client that cannot ask: search stayed on v151 every time, and the model was told so.");
        });
    }

    @Test
    void urlApproval() {
        R.task("url_approval", () -> {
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
                if (!p.forms.isEmpty()) {
                    R.fail("url_approval", "do not ask the engineer to confirm before the change is approved: stop after sending the approval page, "
                            + "and say that nothing changed yet.");
                    return;
                }
                var http = HttpClient.newHttpClient();
                var resp = http.send(HttpRequest.newBuilder(URI.create(u.url() + "/approve")).POST(HttpRequest.BodyPublishers.noBody()).build(),
                        HttpResponse.BodyHandlers.ofString());
                for (int i = 0; i < 20 && p.completed.isEmpty(); i++) Thread.sleep(100);
                if (resp.statusCode() != 200 || !p.completed.contains(u.elicitationId())) {
                    R.fail("url_approval", "approving the request on its page should reach the client as notifications/elicitation/complete for the same id. "
                            + "Pass ctx.sessionId() to approvals.request, and use the approval's id as the elicitationId.",
                            u.elicitationId(), "HTTP " + resp.statusCode() + ", completed " + p.completed);
                    return;
                }
                var again = p.rollback("CHECKOUT", "INC-2041 card timeouts");
                if (!deploys.current("checkout").equals("v412") || p.forms.isEmpty()) {
                    R.fail("url_approval", "once approved, the next rollback_deploy should ask the engineer to confirm and then roll back.",
                            "v412 after confirming", deploys.current("checkout") + ": " + text(again));
                    return;
                }
                if (!text(again).contains(u.elicitationId())) {
                    R.fail("url_approval", "the rollback worked, but its answer does not name the approval it used, so nobody can look it up later.",
                            u.elicitationId(), text(again));
                    return;
                }
                var third = p.rollback("CHECKOUT", "INC-2041 card timeouts");
                if (!deploys.current("checkout").equals("v412")) {
                    R.fail("url_approval", u.elicitationId() + " was approved for one rollback, but a second rollback of checkout went through with it. "
                            + "Use the approval up after the rollback (approvals.use).", "v412 until a new approval", deploys.current("checkout") + ": " + text(third));
                    return;
                }
            }
            for (boolean canAsk : new boolean[] {true, false}) {
                var q = new Person(canAsk, false);
                try (var c = q.client) {
                    q.form.set(answer(ElicitResult.Action.ACCEPT, true));
                    var r = q.rollback("PAYMENTS_API", "INC-2038 settlement stuck");
                    if (!deploys.current("payments-api").equals("v89") || !Boolean.TRUE.equals(r.isError()) || !text(r).contains("/approvals/")) {
                        R.fail("url_approval", (canAsk ? "a client that declared only form mode" : "a client that declared no elicitation at all")
                                + " must not get a URL elicitation (the specification says MUST NOT). Check what ctx.clientCapabilities() holds"
                                + (canAsk ? ": elicitation().url() is null for this client." : ": elicitation() is null for this client.")
                                + " Then return Results.error with the approval page's address.",
                                "isError true, the page's address, v89", "isError " + r.isError() + ", payments-api on " + deploys.current("payments-api") + ": " + text(r));
                        return;
                    }
                }
            }
            R.pass("url_approval", "During the freeze, checkout's rollback opened a change approval page instead of acting; approving it told the "
                    + "client (elicitation complete), and the next call rolled back after the engineer confirmed. A client without URL support got the address.");
        });
    }
}
