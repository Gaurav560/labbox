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

    @McpTool(name = "search_incidents", description = "Open incidents of one Kaveri Cloud service, worst first.")
    public String searchIncidents(String service) {
        var open = store.open(service);
        if (open.isEmpty()) {
            return "No open incidents for " + service + ".";
        }
        return open.stream()
                .map(i -> i.id() + " " + i.severity() + " " + i.status().toLowerCase() + ": " + i.title()
                        + " (team " + i.team() + ", since " + i.openedAt() + ")")
                .collect(Collectors.joining("\n"));
    }
}
