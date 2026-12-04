package com.opsdesk.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import com.opsdesk.IncidentStore;
import tools.jackson.databind.JsonNode;

/** Chapter 1: the desk overview resource, and a clean start on the 2026 protocol. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class OpsdeskTodayCheck {

    static final int PORT = Ports.free();
    static final String URI = "opsdesk://overview";

    @DynamicPropertySource
    static void door(DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
    }

    @Autowired
    IncidentStore incidents;

    @Test
    void deskOverview() {
        R.task("desk_overview", () -> {
            var m = new Modern(PORT);
            var read = m.call("resources/read", Map.of("uri", URI), URI);
            if (read.error().has("code")) {
                R.fail("desk_overview", "there is no resource at " + URI + " yet. Add an @McpResource with that uri to OverviewResource.",
                        "the overview table", read.error().toString());
                return;
            }
            JsonNode r = read.result();
            String text = r.path("contents").path(0).path("text").asString("");
            String mime = r.path("contents").path(0).path("mimeType").asString("");
            if (!"text/markdown".equals(mime)) {
                R.fail("desk_overview", "say what the text is: mimeType = \"text/markdown\", so a host can show it as a table.", "text/markdown", mime);
                return;
            }
            for (String service : IncidentStore.SERVICES) {
                var open = incidents.open(service);
                String worst = open.isEmpty() ? "none" : open.get(0).severity() + " " + open.get(0).id();
                String row = "| " + service + " | " + open.size() + " | " + worst + " |";
                if (!text.contains(row)) {
                    R.fail("desk_overview", "every service needs its row: name, open incidents, the worst one (or none).", row, text.strip());
                    return;
                }
            }
            if (r.path("ttlMs").asLong() != 60_000 || !"public".equals(r.path("cacheScope").asString())) {
                R.fail("desk_overview", "the overview is the same for everyone and may be a minute old: ttlMs = 60000, cacheScope PUBLIC.",
                        "ttlMs 60000, public", "ttlMs " + r.path("ttlMs") + ", " + r.path("cacheScope"));
                return;
            }
            R.pass("desk_overview", "opsdesk://overview gives one row per service (" + IncidentStore.SERVICES.size()
                    + "), with the right counts and worst incidents, public for a minute.");
        });
    }

    @Test
    void cleanStart() {
        R.task("clean_start", () -> {
            String src = Files.readString(Path.of("src/main/java/com/opsdesk/IncidentTools.java"));
            if (src.contains("McpSyncRequestContext")) {
                R.fail("clean_start", "IncidentTools still has a method that takes McpSyncRequestContext (the old rollback_deploy). A MODERN "
                        + "server skips it, so it is code nobody can call. Delete it, askForApproval, and the import.");
                return;
            }
            if (Files.exists(Path.of("src/main/java/com/opsdesk/RollbackConfirmation.java"))) {
                R.fail("clean_start", "RollbackConfirmation.java was only used by the old rollback_deploy: delete it too.");
                return;
            }
            var names = new ArrayList<String>();
            for (JsonNode t : new Modern(PORT).call("tools/list").result().path("tools")) names.add(t.path("name").asString());
            if (!names.contains("search_incidents") || !names.contains("acknowledge_incident")) {
                R.fail("clean_start", "delete only the old rollback: the other tools must stay.", "search_incidents, acknowledge_incident, ...", names.toString());
                return;
            }
            R.pass("clean_start", "No session-era method is left: Opsdesk's code now shows exactly the " + names.size()
                    + " tools a client sees.");
        });
    }
}
