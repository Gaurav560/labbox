package com.opsdesk;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.List;
import java.util.Map;

import io.modelcontextprotocol.modern.McpSchema;
import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.ai.mcp.annotation.context.McpModernSyncRequestContext;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Rollbacks in two steps: a draft first (this chapter), carried out later with its handle (chapter 19). */
@Component
public class RollbackDrafts {

    private final DraftStore drafts;
    private final DeployStore deploys;
    private final Duration ttl;
    private final ApprovalStore approvals;
    private final SecureRandom random = new SecureRandom();

    public RollbackDrafts(DraftStore drafts, DeployStore deploys, @Value("${opsdesk.draft-ttl}") Duration ttl,
                          ApprovalStore approvals) {
        this.drafts = drafts;
        this.deploys = deploys;
        this.ttl = ttl;
        this.approvals = approvals;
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
        String handle = newHandle();
        Instant expires = Instant.now().plus(ttl).truncatedTo(ChronoUnit.SECONDS);
        drafts.save(new DraftStore.Draft(handle, service.id(), from, to.get(), reason, expires, false));
        return Results.ok("Draft " + handle + ": roll " + service.id() + " back from " + from + " to " + to.get() + " (" + reason
                + "). Nothing has changed yet. The draft is valid until " + expires + ".");
    }

    @McpTool(name = "draft_status", title = "Rollback draft",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "What a rollback draft would do, and whether it can still be carried out.")
    public CallToolResult draftStatus(@McpToolParam(description = "The draft's handle, from draft_rollback") String handle) {
        var d = drafts.find(handle);
        if (d.isEmpty()) {
            return Results.error("No draft " + handle + ". Drafts last " + lifetime() + "; make a new one with draft_rollback.");
        }
        if (Instant.now().isAfter(d.get().expiresAt())) {
            return Results.error("Draft " + handle + " expired at " + d.get().expiresAt() + ". Make a new one with draft_rollback.");
        }
        if (d.get().used()) {
            return Results.error("Draft " + handle + " was already carried out. Make a new one with draft_rollback if needed.");
        }
        var x = d.get();
        return Results.ok("Draft " + x.handle() + ": roll " + x.service() + " back from " + x.from() + " to " + x.to() + " ("
                + x.reason() + "). Valid until " + x.expiresAt() + ".");
    }

    /** The draft lifetime in words: "10 minutes", or "5 seconds" for short test settings. */
    private String lifetime() {
        return ttl.toMinutes() > 0 ? ttl.toMinutes() + " minutes" : ttl.toSeconds() + " seconds";
    }

    /** 16 random bytes (128 bits): nobody can guess another draft's handle. */
    private String newHandle() {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return "rb_" + Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    /** The form the engineer answers: one required checkbox. */
    static final Map<String, Object> CONFIRM_SCHEMA = Map.of("type", "object",
            "properties", Map.of("confirm", Map.of("type", "boolean", "description", "Tick to roll back now")),
            "required", List.of("confirm"));

    /** Why a handle cannot be used (unknown, expired, already used), or null when it can. */
    private McpSchema.CallToolResult problem(String handle) {
        var d = drafts.find(handle);
        if (d.isEmpty()) {
            return ModernResults.error("No draft " + handle + ". Drafts last " + lifetime() + "; make a new one with draft_rollback.");
        }
        if (Instant.now().isAfter(d.get().expiresAt())) {
            return ModernResults.error("Draft " + handle + " expired at " + d.get().expiresAt() + ". Make a new one with draft_rollback.");
        }
        if (d.get().used()) {
            return ModernResults.error("Draft " + handle + " was already carried out. Make a new one with draft_rollback if needed.");
        }
        return null;
    }

    // TODO (task input_required): a tool rollback_deploy(McpModernSyncRequestContext ctx, String handle) that returns
    // TODO (task input_required): McpSchema.CallToolOutcome. First call: check the draft (problem(handle)), then return an
    // TODO (task input_required): InputRequiredResult with a "confirm" form (CONFIRM_SCHEMA) naming the service and both
    // TODO (task input_required): versions, and the handle as requestState. Retry (ctx.isRetry()): the handle comes from
    // TODO (task input_required): ctx.requestState(); refuse if the argument differs; roll back only on accept with confirm.
}
