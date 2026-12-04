package com.opsdesk;

import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.Comparator;
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Collectors;

import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

/** Opsdesk's MCP tools: what an engineer's AI assistant may ask Opsdesk to do. */
@Component
public class IncidentTools {

    private final IncidentStore store;
    private final DeployStore deploys;

    public IncidentTools(IncidentStore store, DeployStore deploys) {
        this.store = store;
        this.deploys = deploys;
    }

    @McpTool(name = "search_incidents", title = "Search incidents",
            description = "Open incidents of one Kaveri Cloud service, worst first. Use it to answer whether a service is "
                    + "broken right now. Resolved incidents are not included.")
    public String searchIncidents(
            @McpToolParam(description = "The service to search") Service service,
            @McpToolParam(description = "Only incidents at least this bad (SEV1 is the worst). Leave it out for all.",
                    required = false) Severity minSeverity) {
        var open = store.open(service.id()).stream()
                .filter(i -> minSeverity == null || Severity.valueOf(i.severity()).atLeast(minSeverity))
                .toList();
        if (open.isEmpty()) {
            return "No open incidents for " + service.id() + (minSeverity == null ? "" : " at " + minSeverity + " or worse") + ".";
        }
        return open.stream().map(IncidentTools::line).collect(Collectors.joining("\n"));
    }

    @McpTool(name = "get_incident", title = "Incident details",
            description = "Everything about one incident, open or resolved, by its id (like INC-2041): service, "
                    + "severity, status, title, team and when it was opened. Use it after search_incidents, or when "
                    + "the user names an incident.")
    public CallToolResult getIncident(@McpToolParam(description = "The incident id, like INC-2041") String id) {
        return store.find(id)
                .map(i -> Results.ok(details(i)))
                .orElseGet(() -> Results.error("No incident " + id + ". Incident ids look like INC-2041. The closest are: "
                        + String.join(", ", closest(id)) + "."));
    }

    /** Up to three real incident ids nearest to the one asked for (by number: INC-2042 is near INC-2041 and INC-2043). */
    List<String> closest(String id) {
        int wanted = number(id);
        return store.all().stream()
                .map(Incident::id)
                .sorted(Comparator.comparingInt((String other) -> Math.abs(number(other) - wanted)).thenComparing(other -> other))
                .limit(3)
                .toList();
    }

    private static int number(String id) {
        String digits = id.replaceAll("\\D", "");
        return digits.isEmpty() ? 0 : Integer.parseInt(digits.substring(0, Math.min(digits.length(), 9)));
    }

    @McpTool(name = "service_status", title = "Service status", generateOutputSchema = true,
            description = "The health of one Kaveri Cloud service as structured data: healthy or not, how many incidents "
                    + "are open, the worst severity among them, and a short list of them.")
    public ServiceStatus serviceStatus(@McpToolParam(description = "The service") Service service) {
        var open = store.open(service.id());
        var summaries = open.stream().map(IncidentSummary::of).toList();
        var worst = summaries.stream().map(IncidentSummary::severity).min(Enum::compareTo);
        return new ServiceStatus(service.id(), open.isEmpty(), open.size(), worst, summaries);
    }

    @McpTool(name = "incidents_between", title = "Incidents between two dates",
            description = "All incidents opened between two dates (inclusive), open or resolved, oldest first.")
    public CallToolResult incidentsBetween(@McpToolParam(description = "The first day, like 2026-12-01") String from,
                                           @McpToolParam(description = "The last day, like 2026-12-03") String to) {
        LocalDate start = date(from);
        if (start == null) {
            return Results.error(badDate("from", from));
        }
        LocalDate end = date(to);
        if (end == null) {
            return Results.error(badDate("to", to));
        }
        if (start.isAfter(end)) {
            return Results.error("from (" + from + ") is after to (" + to + "). Swap them: from is the first day.");
        }
        return Results.ok(between(start, end));
    }

    private static LocalDate date(String s) {
        try {
            return LocalDate.parse(s);
        } catch (DateTimeParseException e) {
            return null;
        }
    }

    private static String badDate(String argument, String sent) {
        return argument + " must be a date written like 2026-12-03 (year-month-day). You sent \"" + sent
                + "\". Today is " + TODAY.get() + " in Bengaluru.";
    }

    /** Today in Bengaluru (Kaveri Cloud's time zone). */
    static final Supplier<LocalDate> TODAY = () -> LocalDate.now(ZoneId.of("Asia/Kolkata"));

    private String between(LocalDate start, LocalDate end) {
        var found = store.all().stream()
                .filter(i -> {
                    LocalDate d = LocalDate.parse(i.openedAt().substring(0, 10));
                    return !d.isBefore(start) && !d.isAfter(end);
                })
                .sorted((a, b) -> a.openedAt().compareTo(b.openedAt()))
                .map(IncidentTools::line)
                .toList();
        return found.isEmpty() ? "No incidents opened between " + start + " and " + end + "." : String.join("\n", found);
    }

    // TODO (task idempotent_ack): every read tool above should say it only reads (annotations = ...readOnlyHint = true
    // TODO (task idempotent_ack): and openWorldHint = false). Then a tool acknowledge_incident(id, engineer): mark the
    // TODO (task idempotent_ack): incident ACKNOWLEDGED (store.acknowledge); a second call must change nothing and say who
    // TODO (task idempotent_ack): acknowledged it; resolved or unknown incidents are errors. Label it idempotent, not destructive.

    // TODO (task destructive_rollback): a tool rollback_deploy(Service service, String reason): roll the service back to
    // TODO (task destructive_rollback): its previous version (deploys.previous / deploys.rollBack) and say from what to what;
    // TODO (task destructive_rollback): an error when there is no previous version or no reason. Label it honestly:
    // TODO (task destructive_rollback): destructive, and not idempotent (a second call rolls back again).

    private static String details(Incident i) {
        return i.id() + " (" + i.service() + ", " + i.severity() + ", " + i.status().toLowerCase() + ")\n"
                + i.title() + "\nTeam: " + i.team() + ". Opened: " + i.openedAt() + ".";
    }

    private static String line(Incident i) {
        return i.id() + " " + i.severity() + " " + i.status().toLowerCase() + ": " + i.title()
                + " (team " + i.team() + ", since " + i.openedAt() + ")";
    }
}
