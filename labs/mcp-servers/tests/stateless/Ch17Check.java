package com.opsdesk.check;

import java.util.ArrayList;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import tools.jackson.databind.JsonNode;

/** Chapter 12: Opsdesk on the 2026-07-28 protocol, with caching hints. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch17Check {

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
                        "supportedVersions with 2026-07-28", "HTTP " + d.status() + " " + d.last());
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
                    R.fail("modern_on", "rollback_deploy is back on the list, and it changes production without asking an engineer. Leave that tool "
                            + "with its McpSyncRequestContext, so that a modern server skips it.", "no rollback_deploy in tools/list", Modern.text(back.result()));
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
}
