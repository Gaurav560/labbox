package com.opsdesk;

import org.springframework.ai.mcp.modern.InMemorySyncResourceRepository;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

/** Tells subscribed clients that a service's status resource (opsdesk://status/{service}) has changed. */
@Component
public class StatusUpdates {

    private final ObjectProvider<InMemorySyncResourceRepository> resources;

    public StatusUpdates(ObjectProvider<InMemorySyncResourceRepository> resources) {
        this.resources = resources;
    }

    /** Call this whenever something a service's status shows has changed. */
    public void changed(String service) {
        resources.ifAvailable(r -> r.resourceUpdated("opsdesk://status/" + service));
    }
}
