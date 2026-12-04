package com.opsdesk;

import java.util.ArrayList;
import java.util.List;

import io.modelcontextprotocol.spec.McpSchema;
import org.springframework.ai.mcp.annotation.McpArg;
import org.springframework.ai.mcp.annotation.McpComplete;
import org.springframework.ai.mcp.annotation.McpPrompt;
import org.springframework.stereotype.Component;

/**
 * Opsdesk's MCP prompts: ready-made instructions an engineer picks from a menu in their assistant, with arguments to
 * fill in. And completions: suggestions while they type those arguments.
 */
@Component
public class OpsdeskPrompts {

    /** Who a postmortem can be written for. */
    static final List<String> AUDIENCES = List.of("engineers", "leadership", "customers");

    private final IncidentStore store;
    private final RunbookStore runbooks;

    public OpsdeskPrompts(IncidentStore store, RunbookStore runbooks) {
        this.store = store;
        this.runbooks = runbooks;
    }

    @McpPrompt(name = "write_postmortem", title = "Write a postmortem",
            description = "Drafts a blameless postmortem for one incident, with the facts from Opsdesk and the service's runbook.")
    public McpSchema.GetPromptResult writePostmortem(
            @McpArg(name = "service", description = "The service, like checkout (helps pick the incident)") String service,
            @McpArg(name = "incident_id", description = "The incident, like INC-2041", required = true) String incidentId,
            @McpArg(name = "audience", description = "Who will read it: engineers, leadership or customers") String audience) {
        if (incidentId == null || incidentId.isBlank()) {
            throw new IllegalArgumentException("incident_id is required, like INC-2041.");
        }
        var incident = store.find(incidentId).orElseThrow(() -> new IllegalArgumentException("No incident " + incidentId + "."));
        String reader = (audience == null || audience.isBlank()) ? "engineers" : audience;
        String ask = "Draft a blameless postmortem for " + incident.id() + ", written for " + reader + ".\n\n"
                + "Facts from Opsdesk: " + incident.title() + ". Service: " + incident.service() + ". Severity: "
                + incident.severity() + ". Status: " + incident.status().toLowerCase() + ". Team: " + incident.team()
                + ". Opened: " + incident.openedAt() + ".\n\n"
                + "Write these sections: summary, impact, timeline, root cause, actions. Do not guess facts that are "
                + "not given; mark them TO CONFIRM.";
        var messages = new ArrayList<McpSchema.PromptMessage>();
        messages.add(new McpSchema.PromptMessage(McpSchema.Role.USER, new McpSchema.TextContent(ask)));
        runbooks.runbook(incident.service()).ifPresent(text -> messages.add(new McpSchema.PromptMessage(McpSchema.Role.USER,
                new McpSchema.EmbeddedResource(null, new McpSchema.TextResourceContents(
                        "opsdesk://runbooks/" + incident.service(), "text/markdown", text)))));
        return new McpSchema.GetPromptResult("Postmortem for " + incident.id(), messages);
    }

    @McpComplete(prompt = "write_postmortem")
    public List<String> completePostmortem(McpSchema.CompleteRequest request) {
        String typed = request.argument().value() == null ? "" : request.argument().value().toLowerCase();
        return switch (request.argument().name()) {
            case "incident_id" -> {
                Object chosen = request.context() == null || request.context().arguments() == null
                        ? null : request.context().arguments().get("service");
                yield store.all().stream()
                        .filter(i -> chosen == null || i.service().equals(chosen))
                        .map(Incident::id)
                        .filter(id -> id.toLowerCase().startsWith(typed))
                        .sorted()
                        .toList();
            }
            case "audience" -> AUDIENCES.stream().filter(a -> a.startsWith(typed)).toList();
            case "service" -> IncidentStore.SERVICES.stream().filter(s -> s.startsWith(typed)).toList();
            default -> List.of();
        };
    }

    @McpComplete(uri = "opsdesk://runbooks/{service}")
    public List<String> completeRunbook(String value) {
        String typed = value == null ? "" : value.toLowerCase();
        return runbooks.services().stream().filter(s -> s.startsWith(typed)).sorted().toList();
    }
}
