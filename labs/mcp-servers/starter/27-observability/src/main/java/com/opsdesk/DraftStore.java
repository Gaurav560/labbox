package com.opsdesk;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * Rollback drafts, by handle, kept in a folder that every copy of Opsdesk reads (opsdesk.shared-dir). In a real company
 * this would be a database table; a shared folder is enough for two copies on one lab machine.
 */
@Component
public class DraftStore {

    /** owner: the subject of the token that made the draft (chapter 24). */
    public record Draft(String handle, String service, String from, String to, String reason, Instant expiresAt, boolean used,
                        String owner) {
    }

    private final Path dir;

    public DraftStore(@Value("${opsdesk.shared-dir}") String dir) {
        try {
            this.dir = Files.createDirectories(Path.of(dir, "drafts"));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public synchronized void save(Draft d) {
        try {
            Files.write(dir.resolve(d.handle()), List.of(d.handle(), d.service(), d.from(), d.to(), d.reason(),
                    d.expiresAt().toString(), String.valueOf(d.used()), d.owner()));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public synchronized Optional<Draft> find(String handle) {
        if (handle == null || !handle.matches("[A-Za-z0-9_-]{1,64}")) {
            return Optional.empty();
        }
        Path file = dir.resolve(handle);
        if (!Files.isRegularFile(file)) {
            return Optional.empty();
        }
        try {
            var l = Files.readAllLines(file);
            return Optional.of(new Draft(l.get(0), l.get(1), l.get(2), l.get(3), l.get(4), Instant.parse(l.get(5)), Boolean.parseBoolean(l.get(6)), l.get(7)));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** Marks a draft as carried out: a handle works once. */
    public synchronized void use(String handle) {
        find(handle).ifPresent(d -> save(new Draft(d.handle(), d.service(), d.from(), d.to(), d.reason(), d.expiresAt(), true, d.owner())));
    }
}
