package com.opsdesk;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.stereotype.Component;

/**
 * What each service runs in production, newest last. Rolling back means going to the version before the current one;
 * in a real company this would trigger a deployment pipeline, here it changes a list and keeps a log.
 */
@Component
public class DeployStore {

    private final Map<String, List<String>> versions = new LinkedHashMap<>(Map.of(
            "checkout", new ArrayList<>(List.of("v411", "v412", "v413")),
            "payments-api", new ArrayList<>(List.of("v88", "v89")),
            "notifications", new ArrayList<>(List.of("v20")),
            "search", new ArrayList<>(List.of("v150", "v151")),
            "storefront", new ArrayList<>(List.of("v301", "v302"))));

    private final List<String> log = new ArrayList<>();

    public String current(String service) {
        var v = versions.get(service);
        return v.get(v.size() - 1);
    }

    /** The version a rollback would go to, if there is one. */
    public Optional<String> previous(String service) {
        var v = versions.get(service);
        return v.size() < 2 ? Optional.empty() : Optional.of(v.get(v.size() - 2));
    }

    /** Removes the current version, so the previous one runs. Returns the version now running. */
    public String rollBack(String service, String reason) {
        var v = versions.get(service);
        String from = v.remove(v.size() - 1);
        log.add(service + ": " + from + " -> " + current(service) + " (" + reason + ")");
        return current(service);
    }

    public List<String> log() {
        return List.copyOf(log);
    }

    /** The festival sale change freeze, 1 to 7 December: changes to these services need the change manager's approval. */
    public static final List<String> FROZEN = List.of("checkout", "payments-api");

    public boolean frozen(String service) {
        return FROZEN.contains(service);
    }
}
