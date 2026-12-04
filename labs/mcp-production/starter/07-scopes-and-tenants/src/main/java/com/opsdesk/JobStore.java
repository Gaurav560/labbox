package com.opsdesk;

import java.time.Instant;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Component;

/** Background jobs, by id. Status names follow MCP's Tasks extension: working, completed, failed, cancelled. */
@Component
public class JobStore {

    public record Job(String id, String service, int hours, String status, int done, String result,
                      boolean cancelRequested, Instant expiresAt) {

        public boolean finished() {
            return !status.equals("working");
        }
    }

    private final Map<String, Job> jobs = new ConcurrentHashMap<>();

    public void save(Job j) {
        jobs.put(j.id(), j);
    }

    public Optional<Job> find(String id) {
        return Optional.ofNullable(id == null ? null : jobs.get(id));
    }

    /** Records progress: hours done so far. */
    public void progress(String id, int done) {
        jobs.computeIfPresent(id, (k, j) -> new Job(j.id(), j.service(), j.hours(), j.status(), done, j.result(), j.cancelRequested(), j.expiresAt()));
    }

    /** Asks a working job to stop at its next chance. */
    public void requestCancel(String id) {
        jobs.computeIfPresent(id, (k, j) -> new Job(j.id(), j.service(), j.hours(), j.status(), j.done(), j.result(), true, j.expiresAt()));
    }

    public boolean cancelRequested(String id) {
        return find(id).map(Job::cancelRequested).orElse(true);
    }

    /** Ends a job: completed, failed or cancelled, with its result, kept until expiresAt. */
    public void finish(String id, String status, String result, Instant expiresAt) {
        jobs.computeIfPresent(id, (k, j) -> new Job(j.id(), j.service(), j.hours(), status, j.done(), result, j.cancelRequested(), expiresAt));
    }
}
