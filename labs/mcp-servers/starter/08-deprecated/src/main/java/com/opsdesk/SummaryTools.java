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
    public CallToolResult summariseIncident(McpSyncRequestContext ctx,
                                            @McpToolParam(description = "The incident id, like INC-2041") String id) {
        var incident = store.find(id);
        if (incident.isEmpty() || timelines.timeline(id).isEmpty()) {
            return Results.error("No timeline for " + id + ". Incident ids look like INC-2041.");
        }
        // TODO (task summarise_logs): make this work for every client, also one without sampling: Opsdesk's own model (chat)
        // TODO (task summarise_logs): writes the summary from the facts in brief(...), under the rules in SYSTEM. When the
        // TODO (task summarise_logs): model fails, the engineer still gets the incident's key events, and the log the reason.
        if (!ctx.sampleEnabled()) {
            return Results.error("This client does not offer sampling, so Opsdesk cannot write a summary.");
        }
        var answer = ctx.sample(s -> s.systemPrompt(SYSTEM).message(brief(incident.get())).maxTokens(200));
        return Results.ok(((McpSchema.TextContent) answer.content()).text());
    }
}
