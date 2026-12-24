package com.opsdesk;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Component;

/** Rollback drafts, by handle. Every copy of Opsdesk sees the same ones (SharedFolder). */
@Component
public class DraftStore {

    /** owner: the subject of the token that made the draft (chapter 7). */
    public record Draft(String handle, String service, String from, String to, String reason, Instant expiresAt, boolean used,
                        String owner) {
    }

    private final SharedFolder shared;

    public DraftStore(SharedFolder shared) {
        this.shared = shared;
    }

    public void save(Draft d) {
        shared.write("drafts", d.handle(), List.of(d.handle(), d.service(), d.from(), d.to(), d.reason(),
                d.expiresAt().toString(), String.valueOf(d.used()), d.owner()));
    }

    /** The draft with this handle. A handle is also a file name here, so anything that does not look like one is unknown. */
    public Optional<Draft> find(String handle) {
        if (handle == null || !handle.matches("[A-Za-z0-9_-]{1,64}")) {
            return Optional.empty();
        }
        return shared.read("drafts", handle).map(l -> new Draft(l.get(0), l.get(1), l.get(2), l.get(3), l.get(4),
                Instant.parse(l.get(5)), Boolean.parseBoolean(l.get(6)), l.get(7)));
    }

    /** Marks a draft as carried out: a handle works once. */
    public void use(String handle) {
        find(handle).ifPresent(d -> save(new Draft(d.handle(), d.service(), d.from(), d.to(), d.reason(), d.expiresAt(), true, d.owner())));
    }
}
