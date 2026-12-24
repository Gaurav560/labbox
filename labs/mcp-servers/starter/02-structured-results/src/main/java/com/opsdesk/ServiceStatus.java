package com.opsdesk;

import java.util.List;

/**
 * The health of one service, as data a program can read: Kaveri Cloud's status page and dashboards call
 * service_status and read these fields directly.
 */
// TODO (task optional_fields): a healthy service has no worst severity, so its result breaks the output schema. Make the
// TODO (task optional_fields): type of worstSeverity say that it may be empty, so that the schema allows null.
public record ServiceStatus(String service, boolean healthy, int openIncidents, Severity worstSeverity,
                            List<IncidentSummary> incidents) {
}
