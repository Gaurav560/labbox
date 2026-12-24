package com.opsdesk;

import java.util.stream.Collectors;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

/** Opsdesk's MCP tools: what an engineer's AI assistant may ask Opsdesk to do. */
@Component
public class IncidentTools {

    private final IncidentStore store;

    public IncidentTools(IncidentStore store) {
        this.store = store;
    }

    @McpTool(name = "search_incidents", title = "Search incidents",
            description = "Open incidents of one Kaveri Cloud service, worst first. Use it to answer whether a service is "
                    + "broken right now. Resolved incidents are not included.")
    public String searchIncidents(
            @McpToolParam(description = "The service to search") Service service,
            @McpToolParam(description = "Only incidents at least this bad (SEV1 is the worst). Leave it out for all.",
                    required = false) Severity minSeverity) {
        var open = store.open(service.id()).stream()
                .filter(i -> minSeverity == null || Severity.valueOf(i.severity()).atLeast(minSeverity))
                .toList();
        if (open.isEmpty()) {
            return "No open incidents for " + service.id() + (minSeverity == null ? "" : " at " + minSeverity + " or worse") + ".";
        }
        return open.stream().map(IncidentTools::line).collect(Collectors.joining("\n"));
    }

    @McpTool(name = "get_incident", title = "Incident details",
            description = "Everything about one incident, open or resolved, by its id (like INC-2041): service, "
                    + "severity, status, title, team and when it was opened. Use it after search_incidents, or when "
                    + "the user names an incident.")
    public String getIncident(@McpToolParam(description = "The incident id, like INC-2041") String id) {
        return store.find(id).map(IncidentTools::details).orElse("No incident " + id + ".");
    }

    // TODO (task output_schema): a tool service_status (title "Service status") that takes a Service and returns its
    // TODO (task output_schema): ServiceStatus, with the output schema advertised: healthy when nothing is open, how many
    // TODO (task output_schema): incidents are open, the worst severity among them, and a summary of each, worst first.

    private static String details(Incident i) {
        return i.id() + " (" + i.service() + ", " + i.severity() + ", " + i.status().toLowerCase() + ")\n"
                + i.title() + "\nTeam: " + i.team() + ". Opened: " + i.openedAt() + ".";
    }

    private static String line(Incident i) {
        return i.id() + " " + i.severity() + " " + i.status().toLowerCase() + ": " + i.title()
                + " (team " + i.team() + ", since " + i.openedAt() + ")";
    }
}
