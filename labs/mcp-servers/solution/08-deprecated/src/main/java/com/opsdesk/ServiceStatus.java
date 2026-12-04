package com.opsdesk;

import java.util.List;
import java.util.Optional;

/**
 * The health of one service, as data a program can read: Kaveri Cloud's status page and dashboards call
 * service_status and read these fields directly. worstSeverity is empty when the service is healthy: in the output
 * schema it is "a severity, or null".
 */
public record ServiceStatus(String service, boolean healthy, int openIncidents, Optional<Severity> worstSeverity,
                            List<IncidentSummary> incidents) {
}
