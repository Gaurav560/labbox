package com.opsdesk;

import java.util.List;

/**
 * The health of one service, as data a program can read: Kaveri Cloud's status page and dashboards call
 * service_status and read these fields directly.
 */
// TODO (task optional_fields): a healthy service has no worst severity. With a plain field, the result for a healthy
// TODO (task optional_fields): service breaks the output schema; make worstSeverity a value that may be empty
public record ServiceStatus(String service, boolean healthy, int openIncidents, Severity worstSeverity,
                            List<IncidentSummary> incidents) {
}
