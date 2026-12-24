package com.opsdesk;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.stream.Collectors;

import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

/** Tools for looking back: past incidents, a page at a time, and what happened during an incident. */
@Component
public class HistoryTools {

    private final HistoryStore history;
    private final TimelineStore timelines;
    private final IncidentStore store;

    public HistoryTools(HistoryStore history, TimelineStore timelines, IncidentStore store) {
        this.history = history;
        this.timelines = timelines;
        this.store = store;
    }

    @McpTool(name = "incident_history", title = "Past incidents",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "Resolved incidents of one service from September to November 2026, newest first, "
                    + HistoryStore.PAGE_SIZE + " per page. When there are more, the answer ends with a cursor: pass it "
                    + "back unchanged to get the next page.")
    public CallToolResult incidentHistory(
            @McpToolParam(description = "The service") Service service,
            @McpToolParam(description = "The cursor from the previous page; leave it out for the first page",
                    required = false) String cursor) {
        var all = history.resolved(service.id());
        int from = 0;
        if (cursor != null && !cursor.isBlank()) {
            from = offset(cursor, service);
            if (from <= 0 || from >= all.size()) {
                return Results.error("That cursor does not belong to " + service.id() + "'s history. Pass back the cursor "
                        + "from the previous page unchanged, or leave cursor out to start from the first page.");
            }
        }
        int to = Math.min(from + HistoryStore.PAGE_SIZE, all.size());
        var text = new StringBuilder(service.id() + ": " + all.size() + " resolved incidents, newest first. Showing "
                + (from + 1) + " to " + to + ".\n");
        for (var p : all.subList(from, to)) {
            text.append(p.id()).append(" ").append(p.severity()).append(" resolved ").append(p.resolvedOn())
                    .append(": ").append(p.title()).append("\n");
        }
        text.append(to < all.size()
                ? "More: call incident_history again with cursor \"" + cursor(service, to) + "\"."
                : "That is all " + all.size() + ".");
        return Results.ok(text.toString());
    }

    /** An opaque cursor: the service and where the next page starts, base64-encoded. */
    private static String cursor(Service service, int offset) {
        String plain = service.id() + ":" + offset;
        return Base64.getUrlEncoder().withoutPadding().encodeToString(plain.getBytes(StandardCharsets.UTF_8));
    }

    /** Where a cursor's page starts, or -1 when the cursor is not one of ours or belongs to another service. */
    private static int offset(String cursor, Service service) {
        try {
            String plain = new String(Base64.getUrlDecoder().decode(cursor), StandardCharsets.UTF_8);
            String prefix = service.id() + ":";
            return plain.startsWith(prefix) ? Integer.parseInt(plain.substring(prefix.length())) : -1;
        } catch (IllegalArgumentException e) {
            return -1;
        }
    }

    @McpTool(name = "incident_timeline", title = "Incident timeline",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "What happened on one incident, and when: opened, alerts, notes, acknowledged, cause, decisions, "
                    + "oldest first. CONCISE (the default) gives only the key events, DETAILED every entry, up to about "
                    + "1,000 tokens.")
    public CallToolResult incidentTimeline(
            @McpToolParam(description = "The incident id, like INC-2041") String id,
            @McpToolParam(description = "CONCISE for the key events (the default), DETAILED for every entry",
                    required = false) Detail detail) {
        var entries = timelines.timeline(id);
        if (store.find(id).isEmpty() || entries.isEmpty()) {
            return Results.error("No timeline for " + id + ". Incident ids look like INC-2041.");
        }
        if (detail != Detail.DETAILED) {
            var key = entries.stream().filter(TimelineStore.Entry::key).toList();
            return Results.ok(key.stream().map(TimelineStore.Entry::line).collect(Collectors.joining("\n"))
                    + "\n(" + key.size() + " key events of " + entries.size() + " entries. Ask with detail DETAILED for every one.)");
        }
        var text = new StringBuilder();
        int room = TimelineStore.BUDGET - 200; // leave room for the note at the end
        int shown = 0;
        for (var e : entries) {
            if (text.length() + e.line().length() + 1 > room) {
                break;
            }
            text.append(e.line()).append("\n");
            shown++;
        }
        if (shown < entries.size()) {
            text.append("(").append(entries.size() - shown).append(" more entries not shown: answers are limited to ")
                    .append(TimelineStore.BUDGET).append(" characters. The full timeline is the resource opsdesk://incidents/")
                    .append(id).append("/timeline.)");
        }
        return Results.ok(text.toString().strip());
    }
}
