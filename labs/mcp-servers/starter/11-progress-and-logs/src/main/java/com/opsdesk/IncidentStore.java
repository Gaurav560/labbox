package com.opsdesk;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Component;

/** Kaveri Cloud's incidents. In a real company this would be a database; here it is a list in memory. */
@Component
public class IncidentStore {

    private final List<Incident> incidents = new ArrayList<>(List.of(
            new Incident("INC-2038", "payments-api", "SEV1", "OPEN", "Settlement batch stuck since 02:00", "payments", "2026-12-03T02:07"),
            new Incident("INC-2041", "checkout", "SEV2", "OPEN", "Card payments time out for some shops", "payments", "2026-12-03T09:12"),
            new Incident("INC-2043", "checkout", "SEV3", "ACKNOWLEDGED", "Coupon codes rejected on the mobile app", "growth", "2026-12-03T10:40"),
            new Incident("INC-2044", "search", "SEV4", "OPEN", "Search shows yesterday's prices for some products", "growth", "2026-12-03T11:05"),
            new Incident("INC-2030", "notifications", "SEV3", "RESOLVED", "Order SMS delayed by up to 20 minutes", "platform", "2026-12-01T18:22"),
            new Incident("INC-2036", "storefront", "SEV2", "RESOLVED", "Shop pages slow in the evening rush", "platform", "2026-12-02T19:48")));

    /** The services Opsdesk knows about. */
    public static final List<String> SERVICES = List.of("checkout", "payments-api", "notifications", "search", "storefront");

    public List<Incident> all() {
        return List.copyOf(incidents);
    }

    /** Incidents of one service that are not resolved yet, worst first. */
    public List<Incident> open(String service) {
        return incidents.stream()
                .filter(i -> i.service().equals(service) && i.isOpen())
                .sorted((a, b) -> a.severity().compareTo(b.severity()))
                .toList();
    }

    public Optional<Incident> find(String id) {
        return incidents.stream().filter(i -> i.id().equals(id)).findFirst();
    }

    private final java.util.Map<String, String> acknowledgedBy = new java.util.HashMap<>();

    /** Who acknowledged an incident, if Opsdesk knows (incidents acknowledged before Opsdesk kept track have no name). */
    public Optional<String> acknowledgedBy(String id) {
        return Optional.ofNullable(acknowledgedBy.get(id));
    }

    /** Marks an incident ACKNOWLEDGED by an engineer. */
    public void acknowledge(String id, String engineer) {
        find(id).ifPresent(i -> {
            incidents.replaceAll(x -> x.id().equals(id)
                    ? new Incident(x.id(), x.service(), x.severity(), "ACKNOWLEDGED", x.title(), x.team(), x.openedAt()) : x);
            acknowledgedBy.put(id, engineer);
        });
    }
}
