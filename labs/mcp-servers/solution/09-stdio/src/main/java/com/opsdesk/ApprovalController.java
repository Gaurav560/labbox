package com.opsdesk;

import io.modelcontextprotocol.server.McpSyncServer;
import io.modelcontextprotocol.spec.McpSchema;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.HtmlUtils;

/**
 * The change manager's approval page. Not part of MCP: an ordinary web page, which is the point of URL elicitation.
 * When a request is approved, Opsdesk tells the MCP client that asked (notifications/elicitation/complete). A model wrote
 * the reason, so the page escapes it: a tag in it is shown as text, and never runs in the change manager's browser.
 */
@RestController
public class ApprovalController {

    private static final Logger log = LoggerFactory.getLogger(ApprovalController.class);

    private final ApprovalStore approvals;
    private final ObjectProvider<McpSyncServer> mcp;

    public ApprovalController(ApprovalStore approvals, ObjectProvider<McpSyncServer> mcp) {
        this.approvals = approvals;
        this.mcp = mcp;
    }

    @GetMapping(value = "/approvals/{id}", produces = MediaType.TEXT_HTML_VALUE)
    public String page(@PathVariable String id) {
        return approvals.find(id).map(a -> "<!doctype html><title>" + a.id() + "</title><h1>Change approval " + a.id()
                + "</h1><p>Festival sale change freeze. Requested: " + HtmlUtils.htmlEscape(a.change()) + "</p>"
                + (a.approved() ? "<p>Approved.</p>" : "<form method=post action=/approvals/" + a.id()
                + "/approve><button>Approve as change manager</button></form>"))
                .orElse("<!doctype html><p>No approval request " + HtmlUtils.htmlEscape(id) + ".</p>");
    }

    @PostMapping(value = "/approvals/{id}/approve", produces = MediaType.TEXT_HTML_VALUE)
    public String approve(@PathVariable String id) {
        var a = approvals.approve(id);
        mcp.ifAvailable(server -> tell(server, a));
        return "<!doctype html><p>" + a.id() + " approved. You can close this page.</p>";
    }

    /** Tells the client that asked. It may be gone, or not listening: the approval counts all the same. */
    private static void tell(McpSyncServer server, ApprovalStore.Approval a) {
        try {
            server.sendElicitationComplete(a.sessionId(), new McpSchema.ElicitationCompleteNotification(a.id()));
        } catch (RuntimeException e) {
            log.info("approval id={} the client that asked is not listening: {}", a.id(), e.getMessage());
        }
    }
}
