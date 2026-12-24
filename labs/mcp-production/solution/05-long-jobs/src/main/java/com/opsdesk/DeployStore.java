package com.opsdesk;

import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.stereotype.Component;

/**
 * What each service runs in production, newest last. In a real company this is the deploy system, one for everybody; here
 * the versions are in the folder that every copy of Opsdesk reads, and a rollback changes a list and writes a log line.
 */
@Component
public class DeployStore {

    private static final Logger log = LoggerFactory.getLogger(DeployStore.class);

    /** What runs before anyone has rolled anything back. */
    private static final Map<String, List<String>> AT_FIRST = Map.of(
            "checkout", List.of("v411", "v412", "v413"),
            "payments-api", List.of("v88", "v89"),
            "notifications", List.of("v20"),
            "search", List.of("v150", "v151"),
            "storefront", List.of("v301", "v302"));

    private final SharedFolder shared;

    public DeployStore(SharedFolder shared) {
        this.shared = shared;
    }

    private List<String> versions(String service) {
        return shared.read("versions", service).orElse(AT_FIRST.get(service));
    }

    /** The version a service runs now. */
    public String current(String service) {
        return versions(service).getLast();
    }

    /** The version a rollback would go to, if there is one. */
    public Optional<String> previous(String service) {
        var v = versions(service);
        return v.size() < 2 ? Optional.empty() : Optional.of(v.get(v.size() - 2));
    }

    /**
     * Goes back one version, but only if the service still runs {@code from}. The comparison and the change are one step, so
     * of two rollbacks at the same moment only one succeeds. Returns the version that runs now, or empty: nothing changed.
     */
    public Optional<String> rollBack(String service, String from, String reason) {
        return shared.alone(() -> {
            var v = versions(service);
            if (v.size() < 2 || !v.getLast().equals(from)) {
                return Optional.empty();
            }
            shared.write("versions", service, v.subList(0, v.size() - 1));
            log.info("{}: {} -> {} ({})", service, from, current(service), reason);
            return Optional.of(current(service));
        });
    }

    /** The festival sale change freeze, 1 to 7 December: changes to these services need the change manager's approval. */
    public static final List<String> FROZEN = List.of("checkout", "payments-api");

    public boolean frozen(String service) {
        return FROZEN.contains(service);
    }
}
