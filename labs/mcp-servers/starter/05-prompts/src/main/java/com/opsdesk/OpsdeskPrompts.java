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

    // TODO (task postmortem_prompt): a prompt write_postmortem, with a title and a description. Its arguments: incident_id
    // TODO (task postmortem_prompt): (required), service and audience (optional). The first message is the brief: the facts
    // TODO (task postmortem_prompt): of the incident, who reads it (engineers, if nobody is named), the sections to write
    // TODO (task postmortem_prompt): (summary, impact, timeline, root cause, actions), and not to guess. A second message
    // TODO (task postmortem_prompt): holds the service's runbook, when there is one. A missing or unknown id is an error.

    // TODO (task completions): suggest values for the three arguments of write_postmortem while the engineer types (only the
    // TODO (task completions): chosen service's incidents, when a service is chosen already), and for the runbook template
    // TODO (task completions): opsdesk://runbooks/{service} only the services that have a runbook.
}
