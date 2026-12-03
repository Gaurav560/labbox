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
        if (active()) {
            return;
        }
        for (String name : CHANGE_TOOLS) {
            McpSyncTool tool = tools.find(null, name);
            if (tool != null) {
                removed.add(tool);
                tools.remove(name);
            }
        }
    }

    /** Ends the change stop. */
    public synchronized void end() {
        removed.forEach(tools::add);
        removed.clear();
    }
}
