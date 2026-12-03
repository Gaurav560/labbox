package com.opsdesk;

import java.util.Base64;
import java.util.List;

import io.modelcontextprotocol.spec.McpSchema;
import org.springframework.ai.mcp.annotation.McpResource;
import org.springframework.stereotype.Component;

/**
 * Opsdesk's MCP resources: documents a client can list and read, without calling a tool. Text that a person or a
 * model reads as context: the on-call policy and the runbooks.
 */
@Component
public class OpsdeskResources {

    private final RunbookStore runbooks;
    private final ScreenshotStore screenshots;

    public OpsdeskResources(RunbookStore runbooks, ScreenshotStore screenshots) {
        this.runbooks = runbooks;
        this.screenshots = screenshots;
    }

    @McpResource(uri = "opsdesk://oncall-policy", name = "oncall-policy", title = "On-call policy", mimeType = "text/markdown",
            description = "Kaveri Cloud's on-call rules: how fast to acknowledge, when to page, when to roll back.")
    public String oncallPolicy() {
        return RunbookStore.ONCALL_POLICY;
    }

    @McpResource(uri = "opsdesk://runbooks/{service}", name = "runbook", title = "Service runbook", mimeType = "text/markdown",
            description = "The runbook of one service (like checkout): what to check first, and what to do, during an incident.")
    public String runbook(String service) {
        return runbooks.runbook(service).orElseThrow(() -> new IllegalArgumentException(
                "There is no runbook for " + service + " yet. Runbooks exist for: " + String.join(", ", runbooks.services()) + "."));
    }

    // TODO (task blob_resource): a resource template opsdesk://incidents/{id}/screenshot (mimeType image/png) that returns
    // TODO (task blob_resource): a ReadResourceResult holding McpSchema.BlobResourceContents (base64 of the PNG); for an
    // TODO (task blob_resource): incident without one, throw with a message listing the incidents that have a screenshot
}
