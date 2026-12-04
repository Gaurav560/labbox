package com.opsdesk;

/** One incident, short: what a status report lists. */
public record IncidentSummary(String id, Severity severity, String status, String title) {

    static IncidentSummary of(Incident i) {
        return new IncidentSummary(i.id(), Severity.valueOf(i.severity()), i.status(), i.title());
    }
}
