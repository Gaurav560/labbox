package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import tools.jackson.databind.JsonNode;

/** Chapter 4: lists and resources that change while a client listens. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch20Check {

    static final int PORT = Ports.free();

    /** Opsdesk lets in only its own host names, port included: this check's port. */
    @org.springframework.test.context.DynamicPropertySource
    static void door(org.springframework.test.context.DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
    }

    @LocalServerPort
    int port;

    int admin(String method) throws Exception {
        var req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/admin/change-stop"))
                .header("Authorization", "Bearer " + System.getenv().getOrDefault("OPSDESK_API_KEY", ""))
                .method(method, HttpRequest.BodyPublishers.noBody()).build();
        return HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString()).statusCode();
    }

    List<String> tools(Modern m) throws Exception {
        var names = new ArrayList<String>();
        for (JsonNode t : m.call("tools/list").result().path("tools")) names.add(t.path("name").asString());
        return names;
    }

    @Test
    void toolListChanged() {
        R.task("tool_list_changed", () -> {
            var m = new Modern(port);
            try (var l = m.listen(Map.of("toolsListChanged", true))) {
                if (l.next("notifications/subscriptions/acknowledged", 5000) == null) {
                    R.fail("tool_list_changed", "subscriptions/listen was not acknowledged.");
                    return;
                }
                admin("POST");
                var changed = l.next("notifications/tools/list_changed", 5000);
                var during = tools(m);
                if (during.contains("rollback_deploy") || during.contains("draft_rollback")) {
                    R.fail("tool_list_changed", "with the change stop on, the tools that change production must leave the list: in ChangeStop.start(), "
                            + "keep each tool (tools.find(null, name)) and remove it (tools.remove(name)).", "no draft_rollback, no rollback_deploy", during.toString());
                    return;
                }
                if (changed == null) {
                    R.fail("tool_list_changed", "the tools left the list, but the listening client heard nothing (notifications/tools/list_changed).");
                    return;
                }
                admin("DELETE");
                var back = l.next("notifications/tools/list_changed", 5000);
                var after = tools(m);
                if (!after.contains("rollback_deploy") || !after.contains("draft_rollback") || back == null) {
                    R.fail("tool_list_changed", "when the change stop ends, put the kept tools back (tools.add) so clients hear the list changed again.",
                            "rollback_deploy and draft_rollback back", after.toString());
                    return;
                }
            }
            R.pass("tool_list_changed", "The change stop took draft_rollback and rollback_deploy out of the list, and its end put them back; a "
                    + "listening client heard tools/list_changed both times.");
        });
    }

    @Test
    void statusSubscription() {
        R.task("status_subscription", () -> {
            var m = new Modern(port);
            try (var l = m.listen(Map.of("resourceSubscriptions", List.of("opsdesk://status/checkout")))) {
                var ack = l.next("notifications/subscriptions/acknowledged", 5000);
                if (ack == null || !ack.path("params").path("notifications").path("resourceSubscriptions").toString().contains("opsdesk://status/checkout")) {
                    R.fail("status_subscription", "Opsdesk did not accept the resource subscription: set spring.ai.mcp.server.modern.resource-subscribe=true.",
                            "acknowledged with resourceSubscriptions", String.valueOf(ack));
                    return;
                }
                m.tool("acknowledge_incident", Map.of("id", "INC-2044", "engineer", "check"));
                if (l.next("notifications/resources/updated", 1500) != null) {
                    R.fail("status_subscription", "a search incident was acknowledged, but a checkout subscriber was told checkout changed. Pass the "
                            + "incident's own service to statusUpdates.changed(...).");
                    return;
                }
                m.tool("acknowledge_incident", Map.of("id", "INC-2041", "engineer", "check"));
                var upd = l.next("notifications/resources/updated", 5000);
                if (upd == null || !"opsdesk://status/checkout".equals(upd.path("params").path("uri").asString())) {
                    R.fail("status_subscription", "INC-2041 (checkout) was acknowledged, but the subscriber heard nothing. Implement StatusUpdates.changed "
                            + "(resourceUpdated) and call it from acknowledge_incident.", "notifications/resources/updated for opsdesk://status/checkout", String.valueOf(upd));
                    return;
                }
                var read = m.call("resources/read", Map.of("uri", "opsdesk://status/checkout"), "opsdesk://status/checkout").result();
                if (!read.path("contents").toString().contains("INC-2041 SEV2 acknowledged")) {
                    R.fail("status_subscription", "after the update, reading the status should show INC-2041 acknowledged.", "INC-2041 SEV2 acknowledged", read.toString());
                    return;
                }
            }
            String src = java.nio.file.Files.readString(java.nio.file.Path.of("src/main/java/com/opsdesk/RollbackDrafts.java"));
            if (!src.contains("statusUpdates.changed")) {
                R.fail("status_subscription", "a rollback changes the version a service runs: call statusUpdates.changed(...) after deploys.rollBack in "
                        + "RollbackDrafts too.");
                return;
            }
            R.pass("status_subscription", "A checkout subscriber heard about INC-2041's acknowledgement (and nothing about search's), then read the "
                    + "new status; rollbacks announce their change too.");
        });
    }
}
