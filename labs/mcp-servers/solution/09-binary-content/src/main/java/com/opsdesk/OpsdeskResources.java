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

    @McpResource(uri = "opsdesk://incidents/{id}/screenshot", name = "incident-screenshot", mimeType = "image/png",
            description = "The screenshot an engineer attached to an incident (like INC-2041), as a PNG image.")
    public McpSchema.ReadResourceResult screenshot(String id) {
        byte[] png = screenshots.screenshot(id).orElseThrow(() -> new IllegalArgumentException(
                "No screenshot for " + id + ". Incidents with a screenshot: " + String.join(", ", screenshots.incidents()) + "."));
        return new McpSchema.ReadResourceResult(List.of(new McpSchema.BlobResourceContents(
                "opsdesk://incidents/" + id + "/screenshot", "image/png", Base64.getEncoder().encodeToString(png))));
    }
}
