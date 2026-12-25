package com.opsdesk.check;

import java.time.Duration;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Map;
import java.util.regex.Pattern;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Chapter 3: errors a model can fix, read as a model reads them. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch05Check {

    @LocalServerPort
    int port;

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(20)).build();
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

    static final String TWICE = "the error text says the same thing twice: that is what a thrown exception does in Spring AI 2.1. "
            + "Return Results.error(...) instead of letting the exception out of your method.";

    /** What a model would miss in an error about one bad date, or null when everything is there. */
    static String missing(String error, String argument, String sent, String today) {
        if (!error.matches("(?s).*(?<![A-Za-z])" + argument + "(?![A-Za-z]).*")) return "the name of the argument (" + argument + ")";
        if (!error.contains(sent)) return "what was sent (" + sent + ")";
        if (!error.contains(today)) return "today's date (" + today + ", from TODAY.get())";
        String rest = error.replace(sent, "");
        long dates = Pattern.compile("\\d{4}-\\d{2}-\\d{2}").matcher(rest).results().count();
        boolean format = dates > 1
                || rest.matches("(?is).*(year|y{2,4})\\W{0,3}(month|m{2})\\W{0,3}(day|d{2}).*")
                || rest.matches("(?is).*(like|such as|e\\.g\\.|example|written|format)[^.]{0,20}\\d{4}-\\d{2}-\\d{2}.*");
        return format ? null : "the format with an example (like 2026-12-03)";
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
                if (Boolean.TRUE.equals(good.isError()) && g.startsWith("INC-2030")) {
                    R.fail("helpful_errors", "a good range gives the right list, but marked as an error. Nothing went wrong there: return it with Results.ok.", "isError false", "isError true");
                    return;
                }
                if (Boolean.TRUE.equals(good.isError()) || !g.startsWith("INC-2030") || !g.contains("INC-2036") || !g.contains("INC-2044")) {
                    R.fail("helpful_errors", "a good range should still list every incident opened in it, oldest first.", "INC-2030 first, then the rest", g);
                    return;
                }
                String today = LocalDate.now(ZoneId.of("Asia/Kolkata")).toString();
                var bad = between(c, "yesterday", "2026-11-19");
                String b = text(bad);
                if (!Boolean.TRUE.equals(bad.isError())) {
                    R.fail("helpful_errors", "from \"yesterday\" should come back as a tool error (isError true): return Results.error(...).", "an error", b);
                    return;
                }
                if (doubled(b)) {
                    R.fail("helpful_errors", TWICE, "one clear message", b);
                    return;
                }
                String gap = missing(b, "from", "yesterday", today);
                if (gap != null) {
                    R.fail("helpful_errors", "the error about from \"yesterday\" leaves out " + gap + ". A model can only use what is written in the "
                            + "error.", "the argument, what was sent, the format with an example, and today's date", b);
                    return;
                }
                var badTo = between(c, "2026-11-17", "03/12/2026");
                String t = text(badTo);
                if (!Boolean.TRUE.equals(badTo.isError())) {
                    R.fail("helpful_errors", "to \"03/12/2026\" should come back as a tool error too, as from \"yesterday\" does.", "an error", t);
                    return;
                }
                if (doubled(t)) {
                    R.fail("helpful_errors", TWICE, "one clear message about to", t);
                    return;
                }
                if (b.replace("yesterday", "<from>").replace("2026-11-19", "<to>").equals(t.replace("2026-11-17", "<from>").replace("03/12/2026", "<to>"))) {
                    R.fail("helpful_errors", "a bad from and a bad to get one and the same text, so the model cannot tell which of the two it must repair. Look at each argument by itself, and name "
                            + "the one that is wrong.", "an error about to alone", t);
                    return;
                }
                gap = missing(t, "to", "03/12/2026", today);
                if (gap != null) {
                    R.fail("helpful_errors", "the error about to \"03/12/2026\" leaves out " + gap + ".",
                            "the argument, what was sent, the format with an example, and today's date", t);
                    return;
                }
                var backwards = between(c, "2026-12-03", "2026-12-01");
                String w = text(backwards);
                if (!Boolean.TRUE.equals(backwards.isError()) || !w.contains("2026-12-03") || !w.contains("2026-12-01")) {
                    R.fail("helpful_errors", "when from is after to, return an error that says so, with both dates.", "an error about the order", w);
                    return;
                }
                if (doubled(w)) {
                    R.fail("helpful_errors", TWICE, "one clear message about the order", w);
                    return;
                }
                var oneDay = between(c, "2026-12-01", "2026-12-01");
                if (Boolean.TRUE.equals(oneDay.isError()) || !text(oneDay).contains("INC-2030") || text(oneDay).contains("INC-2036")) {
                    R.fail("helpful_errors", "one single day is a good range too: from 2026-12-01 to 2026-12-01 means that day. Only a from that is later than to is an error.",
                            "INC-2030, opened on 2026-12-01", text(oneDay));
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
                if (doubled(m)) {
                    R.fail("close_matches", TWICE, "one clear message", m);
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
                String other = text(c.callTool(new McpSchema.CallToolRequest("get_incident", Map.of("id", "INC-2031"))));
                if (!other.contains("INC-2030") || !other.contains("INC-2036") || other.contains("INC-2044")) {
                    R.fail("close_matches", "for INC-2031 the closest real ids are INC-2030, INC-2036 and INC-2038. Suggest what closest(id) gives for the id that was sent: the same three, or "
                            + "all there are, help nobody.", "INC-2030, INC-2036, INC-2038", other);
                    return;
                }
                var hit = c.callTool(new McpSchema.CallToolRequest("get_incident", Map.of("id", "INC-2041")));
                if (Boolean.TRUE.equals(hit.isError()) || !text(hit).contains("Card payments time out")) {
                    R.fail("close_matches", "a real id should still return its details, with isError false.", "INC-2041's details", text(hit));
                    return;
                }
                if (!text(hit).contains("SEV2") || !text(hit).contains("checkout") || !text(hit).contains("2026-12-03T09:12")) {
                    R.fail("close_matches", "a real id is a success, but its answer says less than before. Keep all the details: details(incident) writes them.",
                            "INC-2041 (checkout, SEV2, open) ... Team: payments. Opened: 2026-12-03T09:12.", text(hit));
                    return;
                }
                R.pass("close_matches", "An unknown id is now an error that names it and offers the nearest real ones: INC-2042 led to "
                        + "INC-2041 and INC-2043, and \"2038\" to INC-2038. The model's next call can be right.");
            }
        });
    }
}
