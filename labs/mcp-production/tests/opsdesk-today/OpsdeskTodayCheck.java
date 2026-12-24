package com.opsdesk.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import com.opsdesk.ApiKeyFilter;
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
            var rows = text.lines().map(OpsdeskTodayCheck::cells).filter(c -> !c.isEmpty()).toList();
            if (rows.size() < 2 || !rows.get(0).equals("service | open | worst") || !rows.get(1).replace(":", "").matches("-{3,} \\| -{3,} \\| -{3,}")) {
                R.fail("desk_overview", "a Markdown table starts with its header and a line of dashes. Without them a host shows plain text.",
                        "| Service | Open | Worst |, then |---|---|---|", text.lines().limit(2).collect(java.util.stream.Collectors.joining(" / ")));
                return;
            }
            for (String service : IncidentStore.SERVICES) {
                var open = incidents.open(service);
                String worst = open.isEmpty() ? "none" : open.get(0).severity() + " " + open.get(0).id();
                String row = "| " + service + " | " + open.size() + " | " + worst + " |";
                if (!rows.contains(cells(row))) {
                    String got = text.lines().filter(l -> cells(l).startsWith(service + " |")).findFirst().orElse("(no row for " + service + ")");
                    R.fail("desk_overview", "the row for " + service + " should be " + row + " and yours is " + got.strip() + ". A row has the name, the number of "
                            + "incidents that are still open (incidents.open leaves the resolved ones out), and the worst of them, or none.", row, got.strip());
                    return;
                }
            }
            if (r.path("ttlMs").asLong() != 60_000 || !"public".equals(r.path("cacheScope").asString())) {
                R.fail("desk_overview", "the overview is the same for everyone and may be a minute old: ttlMs = 60000, cacheScope PUBLIC.",
                        "ttlMs 60000, public", "ttlMs " + r.path("ttlMs") + ", " + r.path("cacheScope"));
                return;
            }
            // The title is not looked at: Spring AI 2.1.1 leaves it out of resources/list.
            JsonNode entry = listed(m);
            String name = entry.path("name").asString("");
            if (!name.equals("overview")) {
                R.fail("desk_overview", "the table is right, but the list of resources has it under another name. Its name is overview.",
                        "name overview", "name " + name);
                return;
            }
            String description = entry.path("description").asString("").strip();
            if (description.length() < 10) {
                R.fail("desk_overview", "the resource needs a description: whoever looks through the list should read there what it holds.",
                        "one sentence about the overview", description.isEmpty() ? "(nothing)" : description);
                return;
            }
            R.pass("desk_overview", "opsdesk://overview gives one row per service (" + IncidentStore.SERVICES.size()
                    + "), with the right counts and worst incidents, public for a minute.");
        });
    }

    /** The overview's entry in resources/list, which may come in pages. */
    static JsonNode listed(Modern m) throws Exception {
        String cursor = null;
        for (int page = 0; page < 20; page++) {
            JsonNode list = m.call("resources/list", cursor == null ? Map.of() : Map.of("cursor", cursor), null).result();
            for (JsonNode r : list.path("resources")) if (URI.equals(r.path("uri").asString(""))) return r;
            cursor = list.path("nextCursor").asString("");
            if (cursor.isEmpty()) break;
        }
        return tools.jackson.databind.node.JsonNodeFactory.instance.objectNode();
    }

    /** One table line as its cells, so extra spaces do not matter: "| checkout |  2 | ... |" is "checkout | 2 | ...". */
    static String cells(String line) {
        String l = line.strip();
        if (!l.startsWith("|")) return "";
        return java.util.Arrays.stream(l.substring(1).split("\\|", -1)).map(String::strip).filter(c -> !c.isEmpty())
                .collect(java.util.stream.Collectors.joining(" | ")).replace("Service | Open | Worst", "service | open | worst");
    }

    @Test
    void cleanStart() {
        R.task("clean_start", () -> {
            String src = Files.readString(Path.of("src/main/java/com/opsdesk/IncidentTools.java"));
            String code = src.replaceAll("(?s)/\\*.*?\\*/", "").replaceAll("(?m)//.*$", "");
            String left = code.contains("rollbackDeploy(") || code.contains("rollback_deploy") ? "the method of rollback_deploy"
                    : code.contains("askForApproval(") ? "the helper askForApproval"
                    : code.contains("McpSyncRequestContext") ? "the import of McpSyncRequestContext" : null;
            if (left != null) {
                R.fail("clean_start", "IncidentTools still has " + left + ". A MODERN server skips a method that takes McpSyncRequestContext, so it is code "
                        + "nobody can call. Delete all three: the method, askForApproval, and the import.");
                return;
            }
            var lines = src.lines().toList();
            for (int i = 0; i < lines.size(); i++) {
                if (lines.get(i).contains("McpSyncRequestContext") || lines.get(i).contains("rollback_deploy") || lines.get(i).contains("rollbackDeploy(")) {
                    R.fail("clean_start", "the old rollback can no longer run, but a comment still talks about it (IncidentTools.java, line " + (i + 1) + "): the TODO, or "
                            + "code that you commented out. Delete the comment too. The history keeps the old code.");
                    return;
                }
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
            if (emptyKeyLetsIn()) {
                R.fail("clean_start", "the tools are clean, but the door is not: with an empty OPSDESK_API_KEY, Opsdesk starts, and a request without any key gets in. "
                        + "ApiKeyFilter's constructor should throw an exception when the key is blank, so that Opsdesk does not start.");
                return;
            }
            R.pass("clean_start", "No session-era method is left: Opsdesk's code now shows exactly the " + names.size()
                    + " tools a client sees. And with an empty API key it lets nobody in.");
        });
    }

    /** Opsdesk's door with an empty key: does a request get through that brings no key, or an empty one? */
    static boolean emptyKeyLetsIn() throws Exception {
        ApiKeyFilter door;
        try {
            door = new ApiKeyFilter("");
        } catch (RuntimeException e) {
            return false; // it refuses to start: the best answer
        }
        for (String header : new String[] {null, "Bearer "}) {
            var request = new MockHttpServletRequest("POST", "/mcp");
            if (header != null) request.addHeader("Authorization", header);
            var in = new boolean[1];
            door.doFilter(request, new MockHttpServletResponse(), (q, a) -> in[0] = true);
            if (in[0]) return true;
        }
        return false;
    }
}
