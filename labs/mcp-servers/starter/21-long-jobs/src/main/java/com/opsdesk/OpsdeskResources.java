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
    private final IncidentStore incidents;
    private final DeployStore deploys;

    public OpsdeskResources(RunbookStore runbooks, ScreenshotStore screenshots, TimelineStore timelines,
                            IncidentStore incidents, DeployStore deploys) {
        this.runbooks = runbooks;
        this.screenshots = screenshots;
        this.timelines = timelines;
        this.incidents = incidents;
        this.deploys = deploys;
    }

    @McpResource(uri = "opsdesk://oncall-policy", name = "oncall-policy", title = "On-call policy", mimeType = "text/markdown",
            ttlMs = 3600000, cacheScope = io.modelcontextprotocol.modern.McpSchema.CacheScope.PUBLIC,
            description = "Kaveri Cloud's on-call rules: how fast to acknowledge, when to page, when to roll back.")
    public String oncallPolicy() {
        return RunbookStore.ONCALL_POLICY;
    }

    @McpResource(uri = "opsdesk://runbooks/{service}", name = "runbook", title = "Service runbook", mimeType = "text/markdown",
            ttlMs = 3600000, cacheScope = io.modelcontextprotocol.modern.McpSchema.CacheScope.PUBLIC,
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

    @McpResource(uri = "opsdesk://status/{service}", name = "service-status", title = "Service status", mimeType = "text/plain",
            ttlMs = 30000, cacheScope = io.modelcontextprotocol.modern.McpSchema.CacheScope.PUBLIC,
            description = "One service's status right now (like checkout): open incidents and the version it runs. Subscribe to "
                    + "hear when it changes.")
    public String status(String service) {
        if (!IncidentStore.SERVICES.contains(service)) {
            throw new IllegalArgumentException("No service " + service + ". Services: " + String.join(", ", IncidentStore.SERVICES) + ".");
        }
        var open = incidents.open(service);
        String list = open.isEmpty() ? "no open incidents" : open.size() + " open: " + open.stream()
                .map(i -> i.id() + " " + i.severity() + " " + i.status().toLowerCase()).collect(java.util.stream.Collectors.joining(", "));
        return service + ": " + list + "; running " + deploys.current(service) + ".";
    }
}
