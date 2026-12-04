package com.opsdesk;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

/**
 * Kaveri Cloud's change approvals. During a change freeze, the change manager approves each production change on a
 * web page (ApprovalController); Opsdesk only opens the request and checks whether it was approved.
 */
@Component
public class ApprovalStore {

    public record Approval(String id, String service, String change, String sessionId, boolean approved, boolean used) {}

    private final List<Approval> approvals = new ArrayList<>();
    private final Environment env;
    private int next = 5012;

    public ApprovalStore(Environment env) {
        this.env = env;
    }

    /** Opens an approval request for a change, remembering which MCP session asked, and returns it. */
    public synchronized Approval request(String service, String change, String sessionId) {
        var a = new Approval("CHG-" + next++, service, change, sessionId, false, false);
        approvals.add(a);
        return a;
    }

    /** The page where the change manager approves a request. */
    public String url(Approval a) {
        return "http://localhost:" + env.getProperty("local.server.port", "8080") + "/approvals/" + a.id();
    }

    /** An approved request for this service that no change has used yet. */
    public synchronized Optional<Approval> approved(String service) {
        return approvals.stream().filter(a -> a.service().equals(service) && a.approved() && !a.used()).findFirst();
    }

    public synchronized Optional<Approval> find(String id) {
        return approvals.stream().filter(a -> a.id().equals(id)).findFirst();
    }

    synchronized Approval approve(String id) {
        return replace(id, a -> new Approval(a.id(), a.service(), a.change(), a.sessionId(), true, a.used()));
    }

    /** Marks an approval as used: one approval, one change. */
    public synchronized void use(String id) {
        replace(id, a -> new Approval(a.id(), a.service(), a.change(), a.sessionId(), a.approved(), true));
    }

    private Approval replace(String id, java.util.function.UnaryOperator<Approval> change) {
        for (int i = 0; i < approvals.size(); i++) {
            if (approvals.get(i).id().equals(id)) {
                approvals.set(i, change.apply(approvals.get(i)));
                return approvals.get(i);
            }
        }
        throw new IllegalArgumentException("No approval request " + id);
    }
}
