package com.opsdesk;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;

import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Rollbacks in two steps: a draft first (this chapter), carried out later with its handle (chapter 19). */
@Component
public class RollbackDrafts {

    private final DraftStore drafts;
    private final DeployStore deploys;
    private final Duration ttl;
    private int next = 1;

    public RollbackDrafts(DraftStore drafts, DeployStore deploys, @Value("${opsdesk.draft-ttl}") Duration ttl) {
        this.drafts = drafts;
        this.deploys = deploys;
        this.ttl = ttl;
    }

    @McpTool(name = "draft_rollback", title = "Draft a rollback",
            annotations = @McpTool.McpAnnotations(readOnlyHint = false, destructiveHint = false, idempotentHint = false, openWorldHint = false),
            description = "Prepares a rollback of one service to its previous version, without changing anything. Returns a "
                    + "handle; the rollback happens only when the draft is carried out.")
    public CallToolResult draftRollback(@McpToolParam(description = "The service to roll back") Service service,
                                        @McpToolParam(description = "Why, for the deploy log, like INC-2041 card timeouts") String reason) {
        if (reason == null || reason.isBlank()) {
            return Results.error("Give a reason for the rollback, like the incident it fixes (INC-2041). It goes in the deploy log.");
        }
        String from = deploys.current(service.id());
        var to = deploys.previous(service.id());
        if (to.isEmpty()) {
            return Results.error(service.id() + " runs " + from + ", its only version. There is nothing to roll back to.");
        }
        // TODO (task draft_handle): handles like rb-1, rb-2 can be guessed, and these drafts never expire. Make the handle
        // TODO (task draft_handle): "rb_" + 16 random bytes from a SecureRandom, base64url without padding, and let the draft
        // TODO (task draft_handle): expire after ttl. Say in the answer until when it is valid (to the second).
        String handle = "rb-" + next++;
        drafts.save(new DraftStore.Draft(handle, service.id(), from, to.get(), reason, Instant.MAX, false));
        return Results.ok("Draft " + handle + ": roll " + service.id() + " back from " + from + " to " + to.get() + " (" + reason
                + "). Nothing has changed yet.");
    }

    @McpTool(name = "draft_status", title = "Rollback draft",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "What a rollback draft would do, and whether it can still be carried out.")
    public CallToolResult draftStatus(@McpToolParam(description = "The draft's handle, from draft_rollback") String handle) {
        // TODO (task handle_checks): an unknown handle throws here, and an expired draft is reported as if it were fine.
        // TODO (task handle_checks): Refuse both with Results.error, saying that drafts last a limited time and that
        // TODO (task handle_checks): draft_rollback makes a new one.
        var d = drafts.find(handle).orElseThrow();
        return Results.ok("Draft " + d.handle() + ": roll " + d.service() + " back from " + d.from() + " to " + d.to() + " ("
                + d.reason() + ").");
    }
}
