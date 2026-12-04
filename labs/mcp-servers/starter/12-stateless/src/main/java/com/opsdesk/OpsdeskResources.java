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
    private final TimelineStore timelines;

    public OpsdeskResources(RunbookStore runbooks, ScreenshotStore screenshots, TimelineStore timelines) {
        this.runbooks = runbooks;
        this.screenshots = screenshots;
        this.timelines = timelines;
    }

    // TODO (task discovery_cache): the policy and the runbooks are the same for everyone and change rarely: add
    // TODO (task discovery_cache): ttlMs = 3600000 and cacheScope = io.modelcontextprotocol.modern.McpSchema.CacheScope.PUBLIC
    // TODO (task discovery_cache): to both @McpResource annotations. Leave the screenshots private: they can show customers.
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

    @McpResource(uri = "opsdesk://incidents/{id}/timeline", name = "incident-timeline", mimeType = "text/plain",
            description = "Everything that happened during one incident (like INC-2041), every alert and note, oldest first.")
    public String timeline(String id) {
        var entries = timelines.timeline(id);
        if (entries.isEmpty()) {
            throw new IllegalArgumentException("No timeline for " + id + ". Incident ids look like INC-2041.");
        }
        return entries.stream().map(TimelineStore.Entry::line).collect(java.util.stream.Collectors.joining("\n"));
    }
}
