package com.opsdesk;

import java.util.stream.Collectors;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.stereotype.Component;

/** Opsdesk's MCP tools: what an engineer's AI assistant may ask Opsdesk to do. */
@Component
public class IncidentTools {

    private final IncidentStore store;

    public IncidentTools(IncidentStore store) {
        this.store = store;
    }

    // TODO (task tool_params): take the service as a Service (Service.java) instead of a String, describe each parameter
    // TODO (task tool_params): with @McpToolParam, and add an optional Severity minSeverity: only incidents at least that bad
    @McpTool(name = "search_incidents", description = "Open incidents of one Kaveri Cloud service, worst first.")
    public String searchIncidents(String service) {
        var open = store.open(service);
        if (open.isEmpty()) {
            return "No open incidents for " + service + ".";
        }
        return open.stream().map(IncidentTools::line).collect(Collectors.joining("\n"));
    }

    // TODO (task tool_names): an old tool from a hackathon. Rename it get_incident, give it a title, and a description
    // TODO (task tool_names): that says what it returns and when to use it (an incident id, like INC-2041)
    @McpTool(name = "getData", description = "Gets data.")
    public String getData(String x) {
        return store.find(x).map(IncidentTools::details).orElse("not found");
    }

    private static String details(Incident i) {
        return i.id() + " (" + i.service() + ", " + i.severity() + ", " + i.status().toLowerCase() + ")\n"
                + i.title() + "\nTeam: " + i.team() + ". Opened: " + i.openedAt() + ".";
    }

    private static String line(Incident i) {
        return i.id() + " " + i.severity() + " " + i.status().toLowerCase() + ": " + i.title()
                + " (team " + i.team() + ", since " + i.openedAt() + ")";
    }
}
