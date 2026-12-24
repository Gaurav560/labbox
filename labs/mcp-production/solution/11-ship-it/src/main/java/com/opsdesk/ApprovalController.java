package com.opsdesk;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.HtmlUtils;

/**
 * The change manager's approval page. Not part of MCP: an ordinary web page for a person. In this lab anyone who can open it
 * may approve; a real one stands behind the company's sign-in for people.
 */
@RestController
public class ApprovalController {

    private final ApprovalStore approvals;

    public ApprovalController(ApprovalStore approvals) {
        this.approvals = approvals;
    }

    @GetMapping(value = "/approvals/{id}", produces = MediaType.TEXT_HTML_VALUE)
    public String page(@PathVariable String id) {
        return approvals.find(id).map(a -> "<!doctype html><title>" + a.id() + "</title><h1>Change approval " + a.id()
                + "</h1><p>Festival sale change freeze. Requested: " + HtmlUtils.htmlEscape(a.change()) + "</p>"
                + (a.approved() ? "<p>Approved.</p>" : "<form method=post action=/approvals/" + a.id()
                + "/approve><button>Approve as change manager</button></form>"))
                .orElse(unknown(id));
    }

    @PostMapping(value = "/approvals/{id}/approve", produces = MediaType.TEXT_HTML_VALUE)
    public String approve(@PathVariable String id) {
        return approvals.approve(id).map(a -> "<!doctype html><p>" + a.id() + " approved. You can close this page.</p>")
                .orElse(unknown(id));
    }

    private static String unknown(String id) {
        return "<!doctype html><p>No approval request " + HtmlUtils.htmlEscape(id) + ".</p>";
    }
}
