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
    private final SecureRandom random = new SecureRandom();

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
}
