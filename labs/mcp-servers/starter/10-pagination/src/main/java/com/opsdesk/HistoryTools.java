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

    // TODO (task cursor_pages): a read-only tool incident_history(Service service, String cursor) that lists the
    // TODO (task cursor_pages): service's resolved incidents (history.resolved), newest first, HistoryStore.PAGE_SIZE at a
    // TODO (task cursor_pages): time. End a page that has more with: More: call incident_history again with cursor "<cursor>".
    // TODO (task cursor_pages): The cursor is opaque and belongs to its service; refuse a bad one with Results.error.

    // TODO (task token_budget): a read-only tool incident_timeline(String id, Detail detail). CONCISE (the default, also
    // TODO (task token_budget): when detail is left out): only the key entries. DETAILED: every entry, but stop before the
    // TODO (task token_budget): text passes TimelineStore.BUDGET characters, and say how many entries were left out and
    // TODO (task token_budget): that the full timeline is the resource opsdesk://incidents/<id>/timeline.
}
