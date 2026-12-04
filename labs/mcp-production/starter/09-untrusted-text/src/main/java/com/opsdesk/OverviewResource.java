package com.opsdesk;

import org.springframework.ai.mcp.annotation.McpResource;
import org.springframework.stereotype.Component;

/** The desk overview: every service at a glance, for the dashboard in an engineer's MCP host. */
@Component
public class OverviewResource {

    private final IncidentStore incidents;

    public OverviewResource(IncidentStore incidents) {
        this.incidents = incidents;
    }

    /** One row per service: how many incidents are open, and the worst of them. The same for every caller: public. */
    @McpResource(uri = "opsdesk://overview", name = "overview", title = "Desk overview", mimeType = "text/markdown",
            ttlMs = 60000, cacheScope = io.modelcontextprotocol.modern.McpSchema.CacheScope.PUBLIC,
            description = "Every service at a glance: how many incidents are open, and the worst one.")
    public String overview() {
        var table = new StringBuilder("| Service | Open | Worst |\n|---|---|---|\n");
        for (String service : IncidentStore.SERVICES) {
            var open = incidents.open(service);
            String worst = open.isEmpty() ? "none" : open.get(0).severity() + " " + open.get(0).id();
            table.append("| ").append(service).append(" | ").append(open.size()).append(" | ").append(worst).append(" |\n");
        }
        return table.toString();
    }
}
