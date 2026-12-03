package com.opsdesk;

import org.springframework.stereotype.Component;

/**
 * Opsdesk's MCP resources: documents a client can list and read, without calling a tool. Text that a person or a
 * model reads as context: the on-call policy and the runbooks.
 */
@Component
public class OpsdeskResources {

    private final RunbookStore runbooks;

    public OpsdeskResources(RunbookStore runbooks) {
        this.runbooks = runbooks;
    }

    // TODO (task runbooks): a resource at opsdesk://oncall-policy (name, description, mimeType "text/markdown") that
    // TODO (task runbooks): returns RunbookStore.ONCALL_POLICY; then a resource template opsdesk://runbooks/{service}
    // TODO (task runbooks): that returns the service's runbook, and for a service without one throws an exception whose
    // TODO (task runbooks): message says so and lists the services that do have a runbook (runbooks.services())
}
