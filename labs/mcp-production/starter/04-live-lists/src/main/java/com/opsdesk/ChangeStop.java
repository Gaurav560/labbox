package com.opsdesk;

import java.util.ArrayList;
import java.util.List;

import io.modelcontextprotocol.modern.server.feature.McpSyncTool;

import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.stereotype.Component;

/**
 * The emergency change stop: while it is on, nobody may change production through Opsdesk, so the tools that do are
 * taken out of the tool list altogether, and put back when it ends.
 */
@Component
public class ChangeStop {

    /** The tools that change production. */
    static final List<String> CHANGE_TOOLS = List.of("draft_rollback", "rollback_deploy");

    private final InMemorySyncToolRepository tools;
    private final List<McpSyncTool> removed = new ArrayList<>();

    public ChangeStop(InMemorySyncToolRepository tools) {
        this.tools = tools;
    }

    public synchronized boolean active() {
        return !removed.isEmpty();
    }

    /** Starts the change stop. Doing it twice changes nothing. */
    public synchronized void start() {
        // TODO (task tool_list_changed): take every tool in CHANGE_TOOLS out of the tool list, and keep it in removed for later.
        // TODO (task tool_list_changed): If the change stop is on already, do nothing.
    }

    /** Ends the change stop. */
    public synchronized void end() {
        // TODO (task tool_list_changed): put every kept tool back into the list and forget it, so the next change stop works too.
    }
}
