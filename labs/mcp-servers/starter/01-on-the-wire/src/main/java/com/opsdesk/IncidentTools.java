package com.opsdesk;

import org.springframework.stereotype.Component;

/** Opsdesk's MCP tools: what an engineer's AI assistant may ask Opsdesk to do. */
@Component
public class IncidentTools {

    private final IncidentStore store;

    public IncidentTools(IncidentStore store) {
        this.store = store;
    }

    // TODO (task first_tool): a tool named search_incidents, with a description, that takes a service name and returns
    // TODO (task first_tool): one line per open incident of that service (store.open(service)), or a sentence saying
    // TODO (task first_tool): there are none. Annotate the method with @McpTool (org.springframework.ai.mcp.annotation).
}
