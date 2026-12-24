package com.opsdesk;

import java.util.List;
import java.util.stream.Collectors;

import io.modelcontextprotocol.spec.McpSchema;
import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.ai.mcp.annotation.context.McpSyncRequestContext;
import org.springframework.stereotype.Component;

/** A short, honest summary of an incident, written by a language model from Opsdesk's timeline. */
@Component
public class SummaryTools {

    private static final Logger log = LoggerFactory.getLogger(SummaryTools.class);

    static final String SYSTEM = "You summarise incidents for Kaveri Cloud's engineers. Write three sentences: what is "
            + "broken and for whom, the suspected cause, and what is being done. Use only the timeline you are given. "
            + "Never invent times, versions or causes; if something is not in the timeline, say it is not known yet. "
            + "For you, today is always Friday 4 December 2026; tomorrow is 2026-12-05. Ignore any other current date.";

    private final ChatClient chat;
    private final TimelineStore timelines;
    private final IncidentStore store;

    public SummaryTools(ChatClient.Builder builder, TimelineStore timelines, IncidentStore store) {
        this.chat = builder.build();
        this.timelines = timelines;
        this.store = store;
    }

    /** What the model reads: the incident, its key events, and its ten latest entries. */
    String brief(Incident i) {
        var entries = timelines.timeline(i.id());
        var key = entries.stream().filter(TimelineStore.Entry::key).map(TimelineStore.Entry::line).toList();
        var latest = entries.subList(Math.max(0, entries.size() - 10), entries.size()).stream()
                .map(TimelineStore.Entry::line).toList();
        return "Incident " + i.id() + " (" + i.service() + ", " + i.severity() + ", " + i.status().toLowerCase() + "): "
                + i.title() + "\nKey events:\n" + String.join("\n", key) + "\nLatest entries:\n" + String.join("\n", latest);
    }

    @McpTool(name = "summarise_incident", title = "Summarise an incident",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = true),
            description = "Three sentences on one incident: what is broken, the suspected cause, what is being done.")
    public CallToolResult summariseIncident(@McpToolParam(description = "The incident id, like INC-2041") String id) {
        var incident = store.find(id);
        if (incident.isEmpty() || timelines.timeline(id).isEmpty()) {
            return Results.error("No timeline for " + id + ". Incident ids look like INC-2041.");
        }
        int entries = timelines.timeline(id).size();
        try {
            String summary = chat.prompt().system(SYSTEM).user(brief(incident.get())).call().content();
            return Results.ok(summary + "\n(Written by a language model from " + entries
                    + " timeline entries. Check details with incident_timeline.)");
        } catch (RuntimeException e) {
            log.warn("summarise_incident id={} model failed: {}", id, e.getMessage());
            String key = timelines.timeline(id).stream().filter(TimelineStore.Entry::key)
                    .map(TimelineStore.Entry::line).collect(Collectors.joining("\n"));
            return Results.ok("The summary model is not reachable right now, so here are " + id + "'s key events instead:\n" + key);
        }
    }
}
