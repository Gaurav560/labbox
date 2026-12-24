package com.opsdesk;

import java.util.List;
import java.util.Optional;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

/**
 * Kaveri Cloud's change approvals. During a change freeze, the change manager approves each draft on a web page
 * (ApprovalController); Opsdesk only opens the request and checks whether it was approved. An approval is for one draft and
 * no other. Every copy of Opsdesk sees the same ones (SharedFolder): the manager may approve on another copy.
 */
@Component
public class ApprovalStore {

    public record Approval(String id, String draft, String change, boolean approved) {
    }

    private static final int FIRST = 5012;

    private final SharedFolder shared;
    private final Environment env;

    public ApprovalStore(SharedFolder shared, Environment env) {
        this.shared = shared;
        this.env = env;
    }

    /** Opens an approval request for a draft, or returns the one that is already open for it. */
    public Approval request(String draft, String change) {
        return shared.alone(() -> {
            int n = FIRST;
            for (var a = find("CHG-" + n); a.isPresent(); a = find("CHG-" + ++n)) {
                if (a.get().draft().equals(draft)) {
                    return a.get();
                }
            }
            return save(new Approval("CHG-" + n, draft, change, false));
        });
    }

    /** The page where the change manager approves a request. It is opened from outside, so on a platform it needs the public address. */
    public String url(Approval a) {
        String here = "http://localhost:" + env.getProperty("local.server.port", "8080");
        return env.getProperty("opsdesk.public-address", here) + "/approvals/" + a.id();
    }

    /** The change manager's approval of this draft, if there is one. */
    public Optional<Approval> approved(String draft) {
        int n = FIRST;
        for (var a = find("CHG-" + n); a.isPresent(); a = find("CHG-" + ++n)) {
            if (a.get().draft().equals(draft) && a.get().approved()) {
                return a;
            }
        }
        return Optional.empty();
    }

    /** The approval request with this id, like CHG-5012. */
    public Optional<Approval> find(String id) {
        if (!id.matches("CHG-\\d{1,9}")) {
            return Optional.empty();
        }
        return shared.read("approvals", id).map(l -> new Approval(l.get(0), l.get(1), l.get(2), Boolean.parseBoolean(l.get(3))));
    }

    /** The change manager says yes. */
    Optional<Approval> approve(String id) {
        return find(id).map(a -> save(new Approval(a.id(), a.draft(), a.change(), true)));
    }

    private Approval save(Approval a) {
        shared.write("approvals", a.id(), List.of(a.id(), a.draft(), a.change(), String.valueOf(a.approved())));
        return a;
    }
}
