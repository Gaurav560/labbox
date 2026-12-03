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

    // TODO (task postmortem_prompt): a prompt write_postmortem (title "Write a postmortem") with arguments service
    // TODO (task postmortem_prompt): (optional), incident_id (required) and audience (optional, engineers by default).
    // TODO (task postmortem_prompt): Return a GetPromptResult: one user message with the incident's facts and the sections to
    // TODO (task postmortem_prompt): write (summary, impact, timeline, root cause, actions), then the service's runbook as an
    // TODO (task postmortem_prompt): embedded resource when there is one. A missing or unknown incident_id is an error.

    // TODO (task completions): completions for write_postmortem: incident ids that start with what was typed (only that
    // TODO (task completions): service's when the service argument is already chosen), and audiences; and for the runbook
    // TODO (task completions): template opsdesk://runbooks/{service}, the services that have a runbook
}
