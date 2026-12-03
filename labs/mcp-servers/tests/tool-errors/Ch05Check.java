package com.opsdesk.check;

import java.time.Duration;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Map;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Chapter 5: errors a model can fix, read as a model reads them. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch05Check {

    @LocalServerPort
    int port;

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(10)).build();
        c.initialize();
        return c;
    }

    static String text(McpSchema.CallToolResult r) {
        StringBuilder b = new StringBuilder();
        for (var c : r.content()) if (c instanceof McpSchema.TextContent t) b.append(t.text()).append('\n');
        return b.toString().strip();
    }

    static boolean doubled(String t) {
        var lines = t.lines().map(String::strip).filter(s -> !s.isEmpty()).toList();
        return lines.size() > 1 && lines.stream().distinct().count() < lines.size();
    }

    McpSchema.CallToolResult between(McpSyncClient c, String from, String to) {
        return c.callTool(new McpSchema.CallToolRequest("incidents_between", Map.of("from", from, "to", to)));
    }

    @Test
    void helpfulErrors() {
        R.task("helpful_errors", () -> {
            try (McpSyncClient c = client()) {
                var good = between(c, "2026-12-01", "2026-12-03");
                String g = text(good);
                if (Boolean.TRUE.equals(good.isError()) || !g.startsWith("INC-2030") || !g.contains("INC-2036") || !g.contains("INC-2044")) {
                    R.fail("helpful_errors", "a good range should still list every incident opened in it, oldest first.", "INC-2030 first, then the rest", g);
                    return;
                }
                String today = LocalDate.now(ZoneId.of("Asia/Kolkata")).toString();
                var bad = between(c, "yesterday", "2026-12-03");
                String b = text(bad);
                if (!Boolean.TRUE.equals(bad.isError())) {
                    R.fail("helpful_errors", "from \"yesterday\" should come back as a tool error (isError true): return Results.error(...).", "an error", b);
                    return;
                }
                if (doubled(b)) {
                    R.fail("helpful_errors", "the error text says the same thing twice: that is what a thrown exception does in Spring AI 2.1. "
                            + "Return Results.error(...) instead of letting LocalDate.parse throw.", "one clear message", b);
                    return;
                }
                if (!b.contains("from") || !b.contains("yesterday") || !b.matches("(?s).*\\d{4}-\\d{2}-\\d{2}.*") || !b.contains(today)) {
                    R.fail("helpful_errors", "the error should name the argument (from), quote what was sent, show the format with an example, "
                            + "and give today's date (" + today + ") so the model can work out \"yesterday\" itself.", "all four", b);
                    return;
                }
                var badTo = between(c, "2026-12-01", "03/12/2026");
                if (!Boolean.TRUE.equals(badTo.isError()) || !text(badTo).contains("to") || !text(badTo).contains("03/12/2026")) {
                    R.fail("helpful_errors", "a bad to date needs the same kind of error, naming to.", "an error about to", text(badTo));
                    return;
                }
                var backwards = between(c, "2026-12-03", "2026-12-01");
                String w = text(backwards);
                if (!Boolean.TRUE.equals(backwards.isError()) || !w.contains("2026-12-03") || !w.contains("2026-12-01")) {
                    R.fail("helpful_errors", "when from is after to, return an error that says so, with both dates.", "an error about the order", w);
                    return;
                }
                R.pass("helpful_errors", "Bad dates now come back once, as tool errors that say which argument, what was sent, the format "
                        + "and today's date. A model can read that and send 2026-12-03 on its next try.");
            }
        });
    }

    @Test
    void closeMatches() {
        R.task("close_matches", () -> {
            try (McpSyncClient c = client()) {
                var miss = c.callTool(new McpSchema.CallToolRequest("get_incident", Map.of("id", "INC-2042")));
                String m = text(miss);
                if (!Boolean.TRUE.equals(miss.isError())) {
                    R.fail("close_matches", "an unknown id should be a tool error (isError true), not a normal answer: return Results.error(...).", "isError true", m);
                    return;
                }
                if (!m.contains("INC-2042") || !m.contains("INC-2041") || !m.contains("INC-2043")) {
                    R.fail("close_matches", "name the id that was not found and suggest the closest real ones (closest(id)).", "INC-2042 ... INC-2041, INC-2043", m);
                    return;
                }
                var bare = c.callTool(new McpSchema.CallToolRequest("get_incident", Map.of("id", "2038")));
                if (!Boolean.TRUE.equals(bare.isError()) || !text(bare).contains("INC-2038")) {
                    R.fail("close_matches", "for \"2038\" (no prefix), the suggestions should include INC-2038.", "INC-2038 among the suggestions", text(bare));
                    return;
                }
                var hit = c.callTool(new McpSchema.CallToolRequest("get_incident", Map.of("id", "INC-2041")));
                if (Boolean.TRUE.equals(hit.isError()) || !text(hit).contains("Card payments time out")) {
                    R.fail("close_matches", "a real id should still return its details, with isError false.", "INC-2041's details", text(hit));
                    return;
                }
                R.pass("close_matches", "An unknown id is now an error that names it and offers the nearest real ones: INC-2042 led to "
                        + "INC-2041 and INC-2043, and \"2038\" to INC-2038. The model's next call can be right.");
            }
        });
    }
}
