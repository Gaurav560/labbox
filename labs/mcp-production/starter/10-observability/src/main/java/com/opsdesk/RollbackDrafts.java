package com.opsdesk;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import io.modelcontextprotocol.modern.McpSchema;
import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.springframework.ai.mcp.annotation.McpClientCapability;
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.ai.mcp.annotation.context.McpModernSyncRequestContext;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Rollbacks in two steps: first a draft with a handle (chapter 2), then the draft is confirmed and carried out (chapter 3). */
@Component
public class RollbackDrafts {

    private final DraftStore drafts;
    private final DeployStore deploys;
    private final Duration ttl;
    private final ApprovalStore approvals;
    private final StatusUpdates statusUpdates;
    private final Caller caller;
    private final SecureRandom random = new SecureRandom();

    public RollbackDrafts(DraftStore drafts, DeployStore deploys, @Value("${opsdesk.draft-ttl}") Duration ttl,
                          ApprovalStore approvals, StatusUpdates statusUpdates, Caller caller) {
        this.drafts = drafts;
        this.deploys = deploys;
        this.ttl = ttl;
        this.approvals = approvals;
        this.statusUpdates = statusUpdates;
        this.caller = caller;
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
        String owner = Teams.owner(service.id());
        if (caller.team().filter(owner::equals).isEmpty()) {
            return Results.error(service.id() + " belongs to the " + owner + " team; only its engineers may roll it back. Nothing was drafted.");
        }
        String from = deploys.current(service.id());
        var to = deploys.previous(service.id());
        if (to.isEmpty()) {
            return Results.error(service.id() + " runs " + from + ", its only version. There is nothing to roll back to.");
        }
        String handle = newHandle();
        Instant expires = Instant.now().plus(ttl).truncatedTo(ChronoUnit.SECONDS);
        drafts.save(new DraftStore.Draft(handle, service.id(), from, to.get(), reason, expires, false, caller.subject()));
        return Results.ok("Draft " + handle + ": roll " + service.id() + " back from " + from + " to " + to.get() + " (" + reason
                + "). Nothing has changed yet. The draft is valid until " + expires + ".");
    }

    @McpTool(name = "draft_status", title = "Rollback draft",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "What a rollback draft would do, and whether it can still be carried out.")
    public CallToolResult draftStatus(@McpToolParam(description = "The draft's handle, from draft_rollback") String handle) {
        var d = mine(handle);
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
        var d = mine(handle);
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

    @McpTool(name = "rollback_deploy", title = "Roll back a deploy",
            annotations = @McpTool.McpAnnotations(readOnlyHint = false, destructiveHint = true, idempotentHint = false, openWorldHint = false),
            description = "Carries out a rollback draft (from draft_rollback) in production, after the engineer confirms. "
                    + "Give the draft's handle.",
            requiredCapabilities = McpClientCapability.ELICITATION_FORM)
    public McpSchema.CallToolOutcome rollbackDeploy(McpModernSyncRequestContext ctx,
                                                    @McpToolParam(description = "The draft's handle, from draft_rollback") String handle) {
        // The state is sealed: it names the draft the engineer was asked about. The argument is only what the client sent now.
        if (ctx.isRetry() && !handle.equals(ctx.requestState())) {
            return ModernResults.error("Nothing was changed: this confirmation was not given for draft " + handle
                    + ". Call rollback_deploy again without a confirmation to ask for this draft.");
        }
        // On both calls: minutes pass between the question and the answer, and other people work in those minutes.
        var refusal = refusal(handle);
        if (refusal != null) {
            return refusal;
        }
        var d = drafts.find(handle).get();
        var answer = ctx.inputResponse("confirm", McpSchema.ElicitResult.class);
        return answer == null ? ask(d) : carryOut(d, answer);
    }

    /** Why this draft may not be carried out right now, or null when it may. */
    private McpSchema.CallToolResult refusal(String handle) {
        var problem = problem(handle);
        if (problem != null) {
            return problem;
        }
        var d = drafts.find(handle).get();
        if (!deploys.current(d.service()).equals(d.from())) {
            return outOfDate(d);
        }
        if (deploys.frozen(d.service()) && approvals.approved(handle).isEmpty()) {
            var a = approvals.request(handle, "roll " + d.service() + " back from " + d.from() + " to " + d.to() + " (" + d.reason() + ")");
            return ModernResults.error("Nothing was changed: " + d.service() + " is in the festival sale change freeze, so the change "
                    + "manager must approve this draft first. Approval request " + a.id() + " is open at " + approvals.url(a)
                    + ". Once it is approved, call rollback_deploy again with the same handle.");
        }
        return null;
    }

    /** The draft describes a world that is gone: its service runs another version now. */
    private McpSchema.CallToolResult outOfDate(DraftStore.Draft d) {
        return ModernResults.error("Nothing was changed: draft " + d.handle() + " is out of date. " + d.service() + " runs "
                + deploys.current(d.service()) + " now, not " + d.from() + ". Make a new one with draft_rollback.");
    }

    /** The question, and the draft's handle as state for the retry. Nothing about this call stays on the server. */
    private McpSchema.InputRequiredResult ask(DraftStore.Draft d) {
        var form = McpSchema.ElicitFormRequest.builder("Roll " + d.service() + " back from " + d.from() + " to " + d.to()
                + " in production? Reason: " + d.reason(), CONFIRM_SCHEMA).build();
        return McpSchema.InputRequiredResult.builder().elicit("confirm", form).requestState(d.handle()).build();
    }

    /** The engineer has answered: roll back on "accept" with the box ticked, and on nothing else. */
    private McpSchema.CallToolResult carryOut(DraftStore.Draft d, McpSchema.ElicitResult answer) {
        String unchanged = " " + d.service() + " still runs " + d.from() + ".";
        if (answer.action() == McpSchema.ElicitResult.Action.DECLINE) {
            return ModernResults.ok("Not rolled back: the engineer declined." + unchanged + " Do not try again unless they ask.");
        }
        boolean ticked = answer.content() != null && Boolean.TRUE.equals(answer.content().get("confirm"));
        if (answer.action() != McpSchema.ElicitResult.Action.ACCEPT || !ticked) {
            return ModernResults.ok("Not rolled back: the engineer did not confirm." + unchanged + " The draft stays valid until "
                    + d.expiresAt() + ".");
        }
        var now = deploys.rollBack(d.service(), d.from(), d.reason());
        if (now.isEmpty()) {
            return outOfDate(d);  // another copy was faster, after our look a moment ago
        }
        drafts.use(d.handle());
        statusUpdates.changed(d.service());
        return ModernResults.ok(d.service() + " rolled back from " + d.from() + " to " + now.get() + "."
                + approvals.approved(d.handle()).map(a -> " Change approval: " + a.id() + ".").orElse(""));
    }

    /** The caller's own draft. Someone else's handle looks exactly like one that never existed. */
    private Optional<DraftStore.Draft> mine(String handle) {
        return drafts.find(handle).filter(d -> d.owner().equals(caller.subject()));
    }
}
