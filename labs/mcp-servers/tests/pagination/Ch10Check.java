package com.opsdesk.check;

import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import com.opsdesk.HistoryStore;
import com.opsdesk.TimelineStore;

/** Chapter 6: pages a client can walk, and answers sized to the question. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch10Check {

    static final Pattern CURSOR = Pattern.compile("cursor \"([^\"]+)\"");
    static final Pattern ENTRY = Pattern.compile("(?m)^\\d\\d:\\d\\d ");
    static final Pattern MORE = Pattern.compile("(\\d+) more entries");

    @LocalServerPort
    int port;

    @Autowired
    HistoryStore history;

    @Autowired
    TimelineStore timelines;

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(20)).build();
        c.initialize();
        return c;
    }

    static String text(McpSchema.CallToolResult r) {
        return r.content().stream().filter(x -> x instanceof McpSchema.TextContent)
                .map(x -> ((McpSchema.TextContent) x).text()).reduce("", (a, b) -> a + b);
    }

    static McpSchema.CallToolResult call(McpSyncClient c, String tool, Map<String, Object> args) {
        return c.callTool(new McpSchema.CallToolRequest(tool, args));
    }

    static List<String> ids(String text) {
        return text.lines().filter(l -> l.matches("^INC-\\d{4}\\b.*")).map(l -> l.substring(0, 8)).toList();
    }

    static String cursor(String text) {
        Matcher m = CURSOR.matcher(text);
        return m.find() ? m.group(1) : null;
    }

    /** The times at the beginning of the entry lines, in the order in which they stand in the answer. */
    static List<String> times(String text) {
        return text.lines().filter(l -> ENTRY.matcher(l).find()).map(l -> l.substring(0, 5)).toList();
    }

    /** Everything the list of tools says about the cursor: the tool's description and the parameter's. */
    static String aboutCursor(McpSchema.Tool tool) {
        Object props = tool.inputSchema().get("properties");
        Object param = props instanceof Map<?, ?> m ? m.get("cursor") : null;
        return tool.description() + " " + (param instanceof Map<?, ?> p ? p.get("description") : "");
    }

    static String decoded(String cursor) {
        for (var decoder : List.of(java.util.Base64.getUrlDecoder(), java.util.Base64.getDecoder())) {
            try {
                return new String(decoder.decode(cursor), java.nio.charset.StandardCharsets.UTF_8);
            } catch (IllegalArgumentException e) {
                // the other alphabet, or no base64 at all
            }
        }
        return "";
    }

    /** Cursors that Opsdesk never made: two that are nonsense, and two that look like the learner's own, with another place in them. */
    static List<String> madeUp(String real) {
        var made = new ArrayList<>(List.of("not-a-cursor", "page 2"));
        String text = real == null ? "" : decoded(real);
        if (text.matches("(?s)[\\x20-\\x7e]*\\d[\\x20-\\x7e]*")) {
            var encoder = real.contains("=") || real.contains("+") || real.contains("/") ? java.util.Base64.getEncoder() : java.util.Base64.getUrlEncoder().withoutPadding();
            for (String place : List.of("x", "99999")) {
                made.add(encoder.encodeToString(text.replaceAll("\\d+(?!.*\\d)", place).getBytes(java.nio.charset.StandardCharsets.UTF_8)));
            }
        }
        return made;
    }

    /** What a base64 cursor of the check says, for the message. */
    static String inside(String cursor) {
        String text = decoded(cursor);
        return text.matches("[\\x20-\\x7e]{4,}") ? ", which says " + text : "";
    }

    static int count(Pattern p, String text) {
        Matcher m = p.matcher(text);
        int n = 0;
        while (m.find()) n++;
        return n;
    }

    static McpSchema.Tool tool(McpSyncClient c, String name) {
        return c.listTools().tools().stream().filter(t -> t.name().equals(name)).findFirst().orElse(null);
    }

    static boolean readOnly(McpSchema.Tool tool) {
        return tool.annotations() != null && Boolean.TRUE.equals(tool.annotations().readOnlyHint());
    }

    static boolean optional(McpSchema.Tool tool, String param) {
        Object props = tool.inputSchema().get("properties");
        Object required = tool.inputSchema().get("required");
        return props instanceof Map<?, ?> m && m.containsKey(param)
                && !(required instanceof List<?> l && l.contains(param));
    }

    @Test
    void cursorPages() {
        R.task("cursor_pages", () -> {
            try (McpSyncClient c = client()) {
                var t = tool(c, "incident_history");
                if (t == null) {
                    R.fail("cursor_pages", "no tool named incident_history yet.");
                    return;
                }
                if (!readOnly(t)) {
                    R.fail("cursor_pages", "incident_history only reads, but its label does not say so. Add the annotations of a read tool, as in chapter 4.",
                            "readOnlyHint true", "readOnlyHint " + (t.annotations() == null ? "not set" : t.annotations().readOnlyHint()));
                    return;
                }
                if (!optional(t, "cursor")) {
                    R.fail("cursor_pages", "incident_history needs a parameter named cursor that may be left out (required = false): the first page has none.");
                    return;
                }
                String about = aboutCursor(t);
                if (!about.toLowerCase().contains("cursor") || !about.matches("(?is).*\\b(unchanged|back|as (it )?is|as you|exactly|same|verbatim|untouched|unmodified|copy|"
                        + "(do not|don.?t|never|without) (chang|edit|modify|build|alter)\\w*)\\b.*")) {
                    R.fail("cursor_pages", "the description does not say what to do with a cursor, so a model may try to build one itself. Tell it to pass the cursor back "
                            + "unchanged.", "a description that says so", about.strip());
                    return;
                }
                var expected = history.resolved("checkout").stream().map(HistoryStore.Past::id).toList();
                var seen = new ArrayList<String>();
                Map<String, Object> args = new HashMap<>(Map.of("service", "CHECKOUT"));
                int pages = 0;
                String last = "", firstCursor = null;
                while (pages < 20) {
                    var r = call(c, "incident_history", args);
                    last = text(r);
                    if (Boolean.TRUE.equals(r.isError())) {
                        R.fail("cursor_pages", "page " + (pages + 1) + " of checkout's history came back as an error.", "a page", last);
                        return;
                    }
                    var page = ids(last);
                    pages++;
                    if (page.size() > HistoryStore.PAGE_SIZE) {
                        R.fail("cursor_pages", "a page should hold at most HistoryStore.PAGE_SIZE (" + HistoryStore.PAGE_SIZE + ") incidents: that is the point of a page.",
                                "up to " + HistoryStore.PAGE_SIZE, page.size() + " on page " + pages);
                        return;
                    }
                    seen.addAll(page);
                    String next = cursor(last);
                    if (next == null) break;
                    if (firstCursor == null) firstCursor = next;
                    if (page.size() < HistoryStore.PAGE_SIZE) {
                        R.fail("cursor_pages", "page " + pages + " holds only " + page.size() + " incidents, and more are waiting. A page that is not the last one is full: HistoryStore.PAGE_SIZE ("
                                + HistoryStore.PAGE_SIZE + ") incidents.", String.valueOf(HistoryStore.PAGE_SIZE), page.size() + " on page " + pages);
                        return;
                    }
                    if (seen.equals(expected)) {
                        R.fail("cursor_pages", "page " + pages + " holds the last of checkout's " + expected.size() + " incidents, and it still ends with a cursor. "
                                + "Only a page that has more behind it ends with More.", "no cursor on page " + pages, last.lines().reduce((a, b) -> b).orElse(""));
                        return;
                    }
                    if (next.toLowerCase().contains("checkout")) {
                        R.fail("cursor_pages", "the cursor " + next + " can be read, so somebody will build one by hand. Make it opaque: "
                                + "encode it with base64, as in the worked example.", "a cursor like Y2hlY2tvdXQ6MTA", next);
                        return;
                    }
                    args.put("cursor", next);
                }
                if (!seen.equals(expected)) {
                    String hint = seen.size() == HistoryStore.PAGE_SIZE
                            ? "only one page came back. End a page that has more with: More: call incident_history again with cursor \"<cursor>\"."
                            : "walking every page should give each of checkout's " + expected.size() + " resolved incidents once, newest first (one line each, starting with the id).";
                    R.fail("cursor_pages", hint, expected.size() + " incidents, " + expected.get(0) + " first",
                            seen.size() + " incidents" + (seen.isEmpty() ? "" : ", " + seen.get(0) + " first"));
                    return;
                }
                if (!last.matches("(?is).*\\b(all|every|last|end|ends|no (more|other|further|older|next)|nothing|final|complete|done|finished|oldest)\\b.*")) {
                    R.fail("cursor_pages", "the last page simply stops, so a model cannot tell whether something is missing. Say on it that this is all.",
                            "for example: That is all " + expected.size() + ".", last.substring(Math.max(0, last.length() - 200)));
                    return;
                }
                // The first one can be decoded, into nonsense; the second one, with its blank, makes a base64 decoder throw.
                for (String made : madeUp(firstCursor)) {
                    var bad = call(c, "incident_history", Map.of("service", "CHECKOUT", "cursor", made));
                    if (!Boolean.TRUE.equals(bad.isError())) {
                        R.fail("cursor_pages", "a cursor Opsdesk never made (\"" + made + "\"" + inside(made) + ") should be refused with Results.error, saying how to start again.",
                                "isError true", text(bad));
                        return;
                    }
                    if (!text(bad).toLowerCase().contains("cursor") || !text(bad).matches("(?is).*\\b((re)?start\\w*|first|again|leave|leaving|without|omit|begin\\w*|previous|unchanged|drop|empty|newest|page (one|1)"
                            + "|(only|just)( the| a| its| your)? service|(with no|remove|skip|clear)\\b.{0,12}\\bcursor)\\b.*")) {
                        R.fail("cursor_pages", "the cursor \"" + made + "\"" + inside(made) + " is refused, but the words do not help the model to go on (when your code throws, they are Java's words). "
                                + "Say that this cursor is not one of Opsdesk's, and how to start again.", "an error about the cursor that says how to start again", text(bad));
                        return;
                    }
                }
                String searchCursor = cursor(text(call(c, "incident_history", Map.of("service", "SEARCH"))));
                if (searchCursor != null) {
                    var cross = call(c, "incident_history", Map.of("service", "CHECKOUT", "cursor", searchCursor));
                    if (!Boolean.TRUE.equals(cross.isError())) {
                        R.fail("cursor_pages", "a cursor from search's history was accepted for checkout. A cursor belongs to its query: put the service in it, "
                                + "and refuse it for another service.", "isError true", text(cross));
                        return;
                    }
                }
                R.pass("cursor_pages", "A client walked checkout's " + expected.size() + " past incidents in " + pages
                        + " pages by passing back your cursors, and a made-up cursor or another service's was refused.");
            }
        });
    }

    @Test
    void tokenBudget() {
        R.task("token_budget", () -> {
            try (McpSyncClient c = client()) {
                var t = tool(c, "incident_timeline");
                if (t == null) {
                    R.fail("token_budget", "no tool named incident_timeline yet.");
                    return;
                }
                if (!readOnly(t)) {
                    R.fail("token_budget", "incident_timeline only reads, but its label does not say so. Add the annotations of a read tool, as in chapter 4.",
                            "readOnlyHint true", "readOnlyHint " + (t.annotations() == null ? "not set" : t.annotations().readOnlyHint()));
                    return;
                }
                if (!optional(t, "detail")) {
                    R.fail("token_budget", "incident_timeline needs a parameter named detail (a Detail) that may be left out: CONCISE is the default.");
                    return;
                }
                var all = timelines.timeline("INC-2041");
                long key = all.stream().filter(TimelineStore.Entry::key).count();
                String concise = text(call(c, "incident_timeline", Map.of("id", "INC-2041")));
                if (count(ENTRY, concise) != key) {
                    R.fail("token_budget", "with detail left out, answer with the key entries only (Entry.key()), one line each (Entry.line()).",
                            key + " entry lines", count(ENTRY, concise) + " entry lines");
                    return;
                }
                if (!times(concise).equals(all.stream().filter(TimelineStore.Entry::key).map(TimelineStore.Entry::time).toList())) {
                    R.fail("token_budget", "with detail left out, " + key + " entries came back, but not the key ones (Entry.key()), oldest first.",
                            "from 09:12 to 13:00", String.join(", ", times(concise)));
                    return;
                }
                if (!concise.contains(String.valueOf(all.size())) || !concise.contains("DETAILED")) {
                    R.fail("token_budget", "the " + key + " key events are there, but nothing says that they are not everything. End with a note: how many "
                            + "key events of how many entries, and that DETAILED gives every one.", key + " of " + all.size() + " entries, and DETAILED",
                            concise.substring(Math.max(0, concise.length() - 200)));
                    return;
                }
                String detailed = text(call(c, "incident_timeline", Map.of("id", "INC-2041", "detail", "DETAILED")));
                int shown = count(ENTRY, detailed);
                if (detailed.length() > TimelineStore.BUDGET + 300 || shown < 20) {
                    R.fail("token_budget", "DETAILED should add entries, oldest first, until the next one would pass TimelineStore.BUDGET ("
                            + TimelineStore.BUDGET + ") characters, then stop.",
                            "at most about " + TimelineStore.BUDGET + " characters", detailed.length() + " characters, " + shown + " entries");
                    return;
                }
                if (detailed.length() > TimelineStore.BUDGET) {
                    R.fail("token_budget", "the detailed answer has " + detailed.length() + " characters, and TimelineStore.BUDGET allows " + TimelineStore.BUDGET
                            + ". The note at the end counts too: keep room for it.", "at most " + TimelineStore.BUDGET + " characters", detailed.length() + " characters");
                    return;
                }
                if (detailed.length() < TimelineStore.BUDGET - 400) {
                    R.fail("token_budget", "the detailed answer stops too early: it has " + detailed.length() + " characters, and TimelineStore.BUDGET allows " + TimelineStore.BUDGET + ". Go on adding "
                            + "entries as long as the next one and the note still fit.", "close to " + TimelineStore.BUDGET + " characters", detailed.length() + " characters, " + shown + " entries");
                    return;
                }
                if (!times(detailed).equals(all.stream().limit(shown).map(TimelineStore.Entry::time).toList())) {
                    R.fail("token_budget", "DETAILED should begin with the oldest entry (09:12) and go on without a gap until the budget is used up. Yours shows other entries.",
                            "09:12 first", times(detailed).getFirst() + " first, " + times(detailed).getLast() + " last");
                    return;
                }
                Matcher m = MORE.matcher(detailed);
                if (!m.find() || Integer.parseInt(m.group(1)) != all.size() - shown || !detailed.contains("opsdesk://incidents/INC-2041/timeline")) {
                    R.fail("token_budget", "after the last entry that fits, say how many were left out (\"N more entries not shown\") and name the full "
                            + "timeline resource, opsdesk://incidents/INC-2041/timeline, so the model knows the answer is cut and where the rest is.",
                            (all.size() - shown) + " more entries not shown ... opsdesk://incidents/INC-2041/timeline",
                            detailed.substring(Math.max(0, detailed.length() - 200)));
                    return;
                }
                String small = text(call(c, "incident_timeline", Map.of("id", "INC-2044", "detail", "DETAILED")));
                int smallAll = timelines.timeline("INC-2044").size();
                if (count(ENTRY, small) != smallAll || MORE.matcher(small).find()) {
                    R.fail("token_budget", "INC-2044's whole timeline fits in the budget: DETAILED should show all " + smallAll
                            + " entries with no note about entries left out.", smallAll + " entries, no such note",
                            count(ENTRY, small) + " entries" + (MORE.matcher(small).find() ? ", and: " + small.lines().reduce((a, b) -> b).orElse("") : ""));
                    return;
                }
                String batch = text(call(c, "incident_timeline", Map.of("id", "INC-2038", "detail", "DETAILED")));
                int left = timelines.timeline("INC-2038").size() - count(ENTRY, batch);
                Matcher n = MORE.matcher(batch);
                if (!n.find() || Integer.parseInt(n.group(1)) != left || !batch.contains("opsdesk://incidents/INC-2038/timeline")) {
                    R.fail("token_budget", "INC-2041 is right. For INC-2038, whose timeline does not fit either, the note is not about that incident: it has its own number of entries left out, and "
                            + "its own address.", left + " more entries not shown ... opsdesk://incidents/INC-2038/timeline", batch.substring(Math.max(0, batch.length() - 200)));
                    return;
                }
                var unknown = call(c, "incident_timeline", Map.of("id", "INC-9999"));
                if (!Boolean.TRUE.equals(unknown.isError())) {
                    R.fail("token_budget", "INC-9999 does not exist, so its timeline should be an error, not an empty answer.", "isError true", text(unknown));
                    return;
                }
                R.pass("token_budget", "INC-2041's timeline has " + all.size() + " entries (" + all.stream().mapToInt(e -> e.line().length() + 1).sum()
                        + " characters). Concise gives the " + key + " that matter; detailed gives " + shown + " in " + detailed.length()
                        + " characters, says " + (all.size() - shown) + " were left out, and points to the full timeline.");
            }
        });
    }
}
