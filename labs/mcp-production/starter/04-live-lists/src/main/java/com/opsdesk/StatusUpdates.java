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
        // TODO (task status_subscription): send notifications/resources/updated for opsdesk://status/<service>:
        // TODO (task status_subscription): resources.ifAvailable(r -> r.resourceUpdated(...)). Then call changed(...) where
        // TODO (task status_subscription): an incident is acknowledged (IncidentTools) and where a rollback happens (RollbackDrafts),
        // TODO (task status_subscription): and set spring.ai.mcp.server.modern.resource-subscribe=true.
    }
}
