package com.opsdesk;

import java.util.List;
import java.util.Map;
import java.util.Optional;

import io.modelcontextprotocol.modern.McpSchema;

import org.springframework.ai.mcp.annotation.McpClientCapability;
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.ai.mcp.annotation.context.McpModernSyncRequestContext;
import org.springframework.stereotype.Component;

/** The rollback for clients without a session. Which versions run, and what is approved, is where it was in chapter 7. */
@Component
public class ModernRollback {

    /** The form the engineer answers: one checkbox. */
    static final Map<String, Object> CONFIRM = Map.of("type", "object",
            "properties", Map.of("confirm", Map.of("type", "boolean", "description", "Tick to roll back now")),
            "required", List.of("confirm"));

    private final DeployStore deploys;
    private final ApprovalStore approvals;

    public ModernRollback(DeployStore deploys, ApprovalStore approvals) {
        this.deploys = deploys;
        this.approvals = approvals;
    }

    @McpTool(name = "rollback_deploy", title = "Roll back a deploy",
            annotations = @McpTool.McpAnnotations(readOnlyHint = false, destructiveHint = true, idempotentHint = false,
                    openWorldHint = false),
            description = "Rolls a service back to the version it ran before, in production, after the engineer has confirmed "
                    + "it. Each call goes back one more version, so call it once. Give the reason, for the deploy log.",
            requiredCapabilities = McpClientCapability.ELICITATION_FORM)
    public McpSchema.CallToolOutcome rollbackDeploy(
            McpModernSyncRequestContext ctx,
            @McpToolParam(description = "The service to roll back") Service service,
            @McpToolParam(description = "Why, for the deploy log, like INC-2041 card timeouts") String reason) {
        if (reason == null || reason.isBlank()) {
            return ModernResults.error("Give a reason for the rollback, like the incident it fixes (INC-2041). It goes in the deploy log.");
        }
        String id = service.id();
        String from = deploys.current(id);
        if (deploys.previous(id).isEmpty()) {
            return ModernResults.error(id + " runs " + from + ", its only version. There is nothing to roll back to.");
        }
        String to = deploys.previous(id).get();
        String change = id + " back from " + from + " to " + to;

        // The state is the change that the engineer read. A yes is good for this one change, as production is now, and for no other.
        var answer = ctx.inputResponse("confirm", McpSchema.ElicitResult.class);
        if (answer != null && !change.equals(ctx.requestState())) {
            return ModernResults.error("Nothing was changed: this answer was not given for rolling " + change + ". " + id + " runs "
                    + from + " now. Call rollback_deploy again without an answer, and the engineer is asked.");
        }

        Optional<ApprovalStore.Approval> approval = Optional.empty();
        if (deploys.frozen(id)) {
            approval = approvals.approved(id, from, to);
            if (approval.isEmpty()) {
                var a = approvals.request(id, from, to, reason, null);
                return ModernResults.error("Nothing was changed: " + id + " is in the festival sale change freeze, so the change manager "
                        + "must approve this rollback first. Approval request " + a.id() + " is open at " + approvals.url(a)
                        + ". Once it is approved, call rollback_deploy again.");
            }
        }

        if (answer == null) {
            var form = McpSchema.ElicitFormRequest.builder("Roll " + change + " in production? Reason: " + reason, CONFIRM).build();
            return McpSchema.InputRequiredResult.builder().elicit("confirm", form).requestState(change).build();
        }
        boolean ticked = answer.content() != null && Boolean.TRUE.equals(answer.content().get("confirm"));
        if (answer.action() != McpSchema.ElicitResult.Action.ACCEPT || !ticked) {
            return ModernResults.ok("Not rolled back: the engineer did not say yes. " + id + " still runs " + from + ".");
        }
        String now = deploys.rollBack(id, reason);
        approval.ifPresent(a -> approvals.use(a.id()));
        return ModernResults.ok(id + " rolled back from " + from + " to " + now + "."
                + approval.map(a -> " Change approval: " + a.id() + ".").orElse(""));
    }
}
