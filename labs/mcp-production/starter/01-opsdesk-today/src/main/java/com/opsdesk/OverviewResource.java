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

    // TODO (task desk_overview): add an @McpResource with uri opsdesk://overview, name overview, mimeType text/markdown,
    // TODO (task desk_overview): a one-minute public caching hint (ttlMs 60000, cacheScope PUBLIC), returning a Markdown
    // TODO (task desk_overview): table with one row per service in IncidentStore.SERVICES: | service | open | worst |, where
    // TODO (task desk_overview): open is the number of open incidents and worst is the worst one (like "SEV1 INC-2038"),
    // TODO (task desk_overview): or "none". incidents.open(service) gives them worst first.
}
