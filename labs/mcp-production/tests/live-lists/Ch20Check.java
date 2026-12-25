package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import io.modelcontextprotocol.modern.server.feature.McpChangeFeed;
import io.modelcontextprotocol.modern.server.feature.ServerChange;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import tools.jackson.databind.JsonNode;

/** Chapter 4: lists and resources that change while a client listens. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch20Check {

    static final int PORT = Ports.free();

    /** Opsdesk lets in only its own host names, port included: this check's port. */
    @org.springframework.test.context.DynamicPropertySource
    static void door(org.springframework.test.context.DynamicPropertyRegistry r) throws Exception {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
        String shared = java.nio.file.Files.createTempDirectory("ch20-shared").toString();  // every service runs its newest version
        r.add("opsdesk.shared-dir", () -> shared);
    }

    @LocalServerPort
    int port;

    /** Every change that Opsdesk announces goes through this feed. It calls us before resourceUpdated(...) comes back. */
    @Autowired
    McpChangeFeed feed;

    /** What a client could read at the very moment of the last announcement, for each URI, while the check looks. */
    final Map<String, String> atTheNews = new java.util.concurrent.ConcurrentHashMap<>();
    volatile boolean looking;

    /** The addresses of all resources that were announced. */
    final List<String> announced = new java.util.concurrent.CopyOnWriteArrayList<>();

    void readAtTheNews(ServerChange change) {
        if (!(change instanceof ServerChange.ResourceUpdated news)) return;
        announced.add(news.uri());
        if (!looking) return;
        try {
            atTheNews.put(news.uri(), java.util.concurrent.CompletableFuture.supplyAsync(() -> {
                try {
                    return new Modern(port).call("resources/read", Map.of("uri", news.uri()), news.uri()).result().path("contents").toString();
                } catch (Exception e) {
                    return "";
                }
            }).get(4, java.util.concurrent.TimeUnit.SECONDS));
        } catch (Exception e) {
            atTheNews.remove(news.uri());  // nobody could read it in this moment, so there is nothing to say about the order
        }
    }

    int admin(String method) throws Exception {
        var req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/admin/change-stop"))
                .header("Authorization", "Bearer " + System.getenv().getOrDefault("OPSDESK_API_KEY", ""))
                .method(method, HttpRequest.BodyPublishers.noBody()).build();
        return HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString()).statusCode();
    }

    /** What tools/list says about every tool, by name. */
    Map<String, JsonNode> definitions(Modern m) throws Exception {
        var all = new java.util.TreeMap<String, JsonNode>();
        for (JsonNode t : m.call("tools/list").result().path("tools")) all.put(t.path("name").asString(), t);
        return all;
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
            var before = definitions(m);
            // Who cannot show a form is refused before the tool runs. That belongs to the tool, not to its definition in the list.
            var guard = m.tool("rollback_deploy", Map.of("handle", "rb_check")).error().path("code");
            try (var l = m.listen(Map.of("toolsListChanged", true))) {
                if (l.next("notifications/subscriptions/acknowledged", 5000) == null) {
                    R.fail("tool_list_changed", "subscriptions/listen was not acknowledged.");
                    return;
                }
                admin("POST");
                var changed = l.next("notifications/tools/list_changed", 5000);
                var during = tools(m);
                if (during.contains("rollback_deploy") || during.contains("draft_rollback")) {
                    R.fail("tool_list_changed", "with the change stop on, the tools that change production must leave the list: in ChangeStop.start(), keep "
                            + "each tool of CHANGE_TOOLS in removed, and take it out of the repository.", "no draft_rollback, no rollback_deploy", during.toString());
                    return;
                }
                var gone = new ArrayList<>(before.keySet());
                gone.removeAll(during);
                gone.removeAll(List.of("draft_rollback", "rollback_deploy"));
                if (!gone.isEmpty()) {
                    R.fail("tool_list_changed", "the change stop also took " + String.join(", ", gone) + " away. In the middle of an incident people still have to read, and to say who is on it. Only the two "
                            + "names in CHANGE_TOOLS leave the list.", "every other tool stays", String.join(", ", during));
                    return;
                }
                if (changed == null) {
                    R.fail("tool_list_changed", "the tools left the list, but the listening client heard nothing (notifications/tools/list_changed).");
                    return;
                }
                while (l.next("notifications/tools/list_changed", 600) != null) { }        // one for each tool that left
                int twice = admin("POST");
                if (twice != 200) {
                    R.fail("tool_list_changed", "the platform lead pressed the switch twice, and the second POST /admin/change-stop failed. When the change stop is "
                            + "on already, start() must do nothing.", "200", String.valueOf(twice));
                    return;
                }
                if (l.next("notifications/tools/list_changed", 800) != null) {
                    R.fail("tool_list_changed", "the platform lead pressed the switch twice, and the second press changed the list once more. For a moment the two tools were back, and a client that asked just then "
                            + "could roll back. When the change stop is on already, start() does nothing at all.", "no change", "notifications/tools/list_changed");
                    return;
                }
                int ended = admin("DELETE");
                var back = l.next("notifications/tools/list_changed", 5000);
                var after = tools(m);
                if (ended != 200 || !after.contains("rollback_deploy") || !after.contains("draft_rollback") || back == null) {
                    R.fail("tool_list_changed", "the change stop was started twice and ended once. Now both tools must be back in the list. Put every kept tool "
                            + "back in end(), and let a second start() do nothing (it must not keep a tool that is not there).",
                            "DELETE answers 200; rollback_deploy and draft_rollback are back", "DELETE answered " + ended + "; " + after);
                    return;
                }
            }
            var restored = definitions(m);
            var now = m.tool("rollback_deploy", Map.of("handle", "rb_check")).error().path("code");
            if (!restored.equals(before) || !now.equals(guard)) {
                R.fail("tool_list_changed", "the tools are back, and they are not the same as before: " + (now.equals(guard) ? "the list describes them in another way." : "rollback_deploy no longer refuses a "
                        + "client that cannot show a form (chapter 3).") + " Put back the very objects that find(...) gave you.", "the same tools as before",
                        now.equals(guard) ? "another definition" : "error " + (now.isMissingNode() ? "(none)" : now));
                return;
            }
            // The next night: the switch must work again.
            int again = admin("POST");
            var secondStop = tools(m);
            int end = admin("DELETE");
            var secondEnd = tools(m);
            int idle = admin("DELETE");
            if (again != 200 || secondStop.contains("rollback_deploy") || end != 200 || !secondEnd.contains("rollback_deploy")) {
                R.fail("tool_list_changed", "the second change stop did not work. Forget the kept tools at the end of end() (removed must be empty again), or the "
                        + "next start() believes that the stop is still on.", "out of the list, then back again",
                        "POST " + again + ", during " + secondStop.contains("rollback_deploy") + ", DELETE " + end + ", after " + secondEnd.contains("rollback_deploy"));
                return;
            }
            if (idle != 200 || !tools(m).contains("rollback_deploy")) {
                R.fail("tool_list_changed", "DELETE /admin/change-stop without a change stop should change nothing.", "200", String.valueOf(idle));
                return;
            }
            R.pass("tool_list_changed", "The change stop took draft_rollback and rollback_deploy out of the list, and its end put them back, also when the "
                    + "switch is pressed twice and on the next night. A listening client heard tools/list_changed each time.");
        });
    }

    @Test
    void statusSubscription() {
        R.task("status_subscription", () -> {
            var m = new Modern(port);
            feed.changes().subscribe(this::readAtTheNews);
            try (var l = m.listen(Map.of("resourceSubscriptions", List.of("opsdesk://status/checkout")))) {
                var ack = l.next("notifications/subscriptions/acknowledged", 5000);
                if (ack == null || !ack.path("params").path("notifications").path("resourceSubscriptions").toString().contains("opsdesk://status/checkout")) {
                    R.fail("status_subscription", "Opsdesk did not accept the resource subscription. Turn it on in application.properties "
                            + "(spring.ai.mcp.server.modern.resource-subscribe).",
                            "acknowledged with resourceSubscriptions", String.valueOf(ack));
                    return;
                }
                m.tool("acknowledge_incident", Map.of("id", "INC-2044", "engineer", "check"));
                if (l.next("notifications/resources/updated", 1500) != null) {
                    var told = new java.util.TreeSet<>(announced);
                    R.fail("status_subscription", "a search incident was acknowledged, but a checkout subscriber was told checkout changed. " + (told.size() > 1
                            ? "StatusUpdates.changed announces several services at once: announce only the one that it is given." : "Pass the incident's own service to statusUpdates.changed(...)."),
                            "opsdesk://status/search", String.join(", ", told));
                    return;
                }
                looking = true;
                m.tool("acknowledge_incident", Map.of("id", "INC-2041", "engineer", "check"));
                looking = false;
                var upd = l.next("notifications/resources/updated", 5000);
                if (upd == null || !"opsdesk://status/checkout".equals(upd.path("params").path("uri").asString())) {
                    R.fail("status_subscription", "INC-2041 (checkout) was acknowledged, but checkout's subscriber did not hear that opsdesk://status/checkout was "
                            + "updated. " + (announced.isEmpty() ? "Finish StatusUpdates.changed, and call it from acknowledge_incident after the incident is acknowledged."
                            : "Opsdesk did announce something, but with another address, and a client hears only about the address that it follows, letter by letter."),
                            "opsdesk://status/checkout", announced.isEmpty() ? "nothing was announced" : String.join(", ", new java.util.TreeSet<>(announced)));
                    return;
                }
                var read = m.call("resources/read", Map.of("uri", "opsdesk://status/checkout"), "opsdesk://status/checkout").result();
                if (!read.path("contents").toString().contains("INC-2041 SEV2 acknowledged")) {
                    R.fail("status_subscription", "after the update, reading the status should show INC-2041 acknowledged.", "INC-2041 SEV2 acknowledged", read.toString());
                    return;
                }
                if (atTheNews.getOrDefault("opsdesk://status/checkout", "").contains("INC-2041 SEV2 open")) {
                    R.fail("status_subscription", "checkout's subscriber got the news before the change. A fast client reads the status in this moment, still sees INC-2041 "
                            + "open, and nobody tells it again. Call statusUpdates.changed(...) after store.acknowledge(...).", "first the change, then the news", "first the news, then the change");
                    return;
                }
            }
            try (var l = m.listen(Map.of("resourceSubscriptions", List.of("opsdesk://status/checkout")))) {
                l.next("notifications/subscriptions/acknowledged", 5000);
                String again = Modern.text(m.tool("acknowledge_incident", Map.of("id", "INC-2041", "engineer", "somebody else")).result());
                if (l.next("notifications/resources/updated", 1000) != null) {
                    R.fail("status_subscription", "INC-2041 was acknowledged already, and the second call changed nothing. Its subscriber was told all the same, and read the same status again. Call "
                            + "statusUpdates.changed(...) right after store.acknowledge(...), and nowhere else in this method.", "no news", "news, after the answer: " + again);
                    return;
                }
            }
            m.capabilities = Map.of("elicitation", Map.of("form", Map.of()));
            try (var l = m.listen(Map.of("resourceSubscriptions", List.of("opsdesk://status/storefront")))) {
                l.next("notifications/subscriptions/acknowledged", 5000);
                String draft = Modern.text(m.tool("draft_rollback", Map.of("service", "STOREFRONT", "reason", "check")).result());
                var h = java.util.regex.Pattern.compile("rb_[A-Za-z0-9_-]+").matcher(draft);
                String handle = h.find() ? h.group() : "";
                var asked = m.tool("rollback_deploy", Map.of("handle", handle));
                if (l.next("notifications/resources/updated", 1000) != null) {
                    R.fail("status_subscription", "nobody has confirmed the rollback of storefront yet, and its subscriber was told already that something changed. "
                            + "Call statusUpdates.changed after deploys.rollBack has changed the version.");
                    return;
                }
                m.call("tools/call", Map.of("name", "rollback_deploy", "arguments", Map.of("handle", handle), "inputResponses", Map.of("confirm", Map.of("action", "decline")),
                        "requestState", asked.result().path("requestState").asString("")), "rollback_deploy");
                if (l.next("notifications/resources/updated", 1000) != null) {
                    R.fail("status_subscription", "the engineer said no, storefront still runs v302, and its subscriber was told that something changed. The news belongs right after the change: below "
                            + "deploys.rollBack(...), where it has worked.", "no news", "news about storefront");
                    return;
                }
                asked = m.tool("rollback_deploy", Map.of("handle", handle));
                looking = true;
                m.call("tools/call", Map.of("name", "rollback_deploy", "arguments", Map.of("handle", handle),
                        "inputResponses", Map.of("confirm", Map.of("action", "accept", "content", Map.of("confirm", true))),
                        "requestState", asked.result().path("requestState").asString("")), "rollback_deploy");
                looking = false;
                var upd = l.next("notifications/resources/updated", 5000);
                if (upd == null || !"opsdesk://status/storefront".equals(upd.path("params").path("uri").asString())) {
                    R.fail("status_subscription", "storefront was rolled back, so its status shows another version now, and its subscriber heard nothing. Call "
                            + "statusUpdates.changed(...) in RollbackDrafts too, after the rollback.", "notifications/resources/updated for opsdesk://status/storefront",
                            String.valueOf(upd));
                    return;
                }
                var read = m.call("resources/read", Map.of("uri", "opsdesk://status/storefront"), "opsdesk://status/storefront").result();
                if (!read.path("contents").toString().contains("v301")) {
                    R.fail("status_subscription", "after the rollback, reading the status should show v301.", "running v301", read.toString());
                    return;
                }
                if (!atTheNews.getOrDefault("opsdesk://status/storefront", "v301").contains("v301")) {
                    R.fail("status_subscription", "storefront's subscriber got the news before the change. A fast client reads the status in this moment, still sees the old version, "
                            + "and nobody tells it again. Call statusUpdates.changed(...) after deploys.rollBack(...).", "first the change, then the news", "first the news, then the change");
                    return;
                }
            }
            R.pass("status_subscription", "A checkout subscriber heard about INC-2041's acknowledgement (and nothing about search's), then read the "
                    + "new status. A storefront subscriber heard about its rollback, and only once it had happened.");
        });
    }
}
