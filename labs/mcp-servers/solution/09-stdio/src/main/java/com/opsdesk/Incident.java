package com.opsdesk;

/**
 * One incident: something that went wrong in one of Kaveri Cloud's services.
 * severity: SEV1 (the worst: shops cannot take money) to SEV4 (a small annoyance).
 * status: OPEN, ACKNOWLEDGED (an engineer is on it) or RESOLVED.
 */
public record Incident(String id, String service, String severity, String status, String title, String team, String openedAt) {

    public boolean isOpen() {
        return !"RESOLVED".equals(status);
    }
}
