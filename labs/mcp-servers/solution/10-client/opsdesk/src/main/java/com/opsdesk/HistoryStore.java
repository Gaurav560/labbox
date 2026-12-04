package com.opsdesk;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Component;

/** Incidents resolved before December: INC-1870 to INC-2029, from September to November 2026. */
@Component
public class HistoryStore {

    /** How many incidents one page of incident_history holds. */
    public static final int PAGE_SIZE = 10;

    public record Past(String id, String service, String severity, String title, LocalDate resolvedOn) {}

    private static final String[] SERVICE_PATTERN = {"checkout", "checkout", "checkout", "payments-api", "payments-api",
            "search", "storefront", "storefront", "notifications", "checkout"};

    private static final List<List<String>> TITLES = List.of(
            List.of("Card payments slow for some shops", "UPI payments not confirmed", "Cart totals wrong after a coupon", "Checkout page blank on old phones"),
            List.of("Refunds stuck in the queue", "Settlement report late", "Bank callback signatures rejected", "Duplicate payout for some shops"),
            List.of("Search returns no results for Hindi words", "Search index a day behind", "Filters missing on mobile", "Slow search at lunch time"),
            List.of("Product images not loading", "Shop pages slow in the evening", "Wrong prices after a bulk update", "Sitemap missing new shops"),
            List.of("Order SMS delayed", "Email receipts sent twice", "WhatsApp messages not delivered", "Push notifications silent on Android"));

    private final List<Past> past = new ArrayList<>();

    public HistoryStore() {
        LocalDate last = LocalDate.of(2026, 11, 30);
        for (int k = 0; k < 160; k++) {
            String service = SERVICE_PATTERN[k % SERVICE_PATTERN.length];
            List<String> titles = TITLES.get(IncidentStore.SERVICES.indexOf(service));
            String severity = k % 31 == 0 ? "SEV1" : k % 7 == 0 ? "SEV2" : k % 3 == 0 ? "SEV3" : "SEV4";
            past.add(new Past("INC-" + (1870 + k), service, severity, titles.get((k / 3) % titles.size()),
                    last.minusDays((159 - k) * 90L / 160)));
        }
    }

    /** Resolved incidents of one service, newest first. */
    public List<Past> resolved(String service) {
        return past.stream().filter(p -> p.service().equals(service)).sorted((a, b) -> b.id().compareTo(a.id())).toList();
    }
}
