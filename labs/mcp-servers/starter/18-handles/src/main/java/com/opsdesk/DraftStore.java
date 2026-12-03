package com.opsdesk;

import java.time.Instant;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Component;

/**
 * Rollback drafts, by handle. A draft says exactly what a rollback would do; nothing changes until it is carried out
 * (chapter 19). In a real company this would be a database table, shared by every copy of Opsdesk.
 */
@Component
public class DraftStore {

    public record Draft(String handle, String service, String from, String to, String reason, Instant expiresAt, boolean used) {
    }

    private final Map<String, Draft> drafts = new ConcurrentHashMap<>();

    public void save(Draft d) {
        drafts.put(d.handle(), d);
    }

    public Optional<Draft> find(String handle) {
        return Optional.ofNullable(handle == null ? null : drafts.get(handle));
    }

    /** Marks a draft as carried out: a handle works once. */
    public void use(String handle) {
        drafts.computeIfPresent(handle, (h, d) -> new Draft(d.handle(), d.service(), d.from(), d.to(), d.reason(), d.expiresAt(), true));
    }
}
