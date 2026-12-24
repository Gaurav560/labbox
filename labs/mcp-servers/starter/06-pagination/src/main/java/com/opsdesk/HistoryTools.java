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

    // TODO (task cursor_pages): a read-only tool incident_history with a service and an optional cursor: the service's
    // TODO (task cursor_pages): resolved incidents, newest first, one page at a time. End a page that has more with:
    // TODO (task cursor_pages): More: call incident_history again with cursor "<cursor>".
    // TODO (task cursor_pages): The cursor is opaque and belongs to its service; a wrong one is an error.

    // TODO (task token_budget): a read-only tool incident_timeline with an id and an optional detail. CONCISE (also when
    // TODO (task token_budget): detail is left out): the key entries, and how many of how many. DETAILED: every entry that
    // TODO (task token_budget): fits in TimelineStore.BUDGET characters; when some do not fit, say "N more entries not shown"
    // TODO (task token_budget): and name the resource opsdesk://incidents/<id>/timeline. An unknown id is an error.
}
