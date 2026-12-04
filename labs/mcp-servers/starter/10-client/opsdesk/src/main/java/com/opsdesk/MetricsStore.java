package com.opsdesk;

import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Component;

/** Each service's error rate (percent of requests that failed), one value per hour of 3 December, 00:00 to 23:00. */
@Component
public class MetricsStore {

    private static final Map<String, List<Double>> ERROR_RATE = Map.of(
            "checkout", List.of(0.3, 0.3, 0.4, 0.3, 0.3, 0.4, 0.4, 0.5, 0.6, 4.6, 4.2, 3.9, 3.8, 3.8, 3.6, 3.9, 3.8, 3.7, 3.8, 3.9, 3.8, 3.8, 3.8, 3.8),
            "payments-api", List.of(0.2, 0.2, 2.9, 3.1, 3.0, 3.2, 3.1, 3.0, 3.3, 3.4, 3.2, 3.1, 3.0, 3.1, 3.2, 3.0, 3.1, 3.0, 3.1, 3.0, 3.2, 3.1, 3.0, 3.1),
            "notifications", List.of(0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1),
            "search", List.of(0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.6, 0.6, 0.5, 0.6, 0.6, 0.5, 0.6, 0.6, 0.5, 0.6, 0.6, 0.6, 0.6),
            "storefront", List.of(0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.4, 0.4, 0.3, 0.3, 0.3, 0.3));

    /** 24 hourly values, 00:00 first. */
    public List<Double> errorRate(String service) {
        return ERROR_RATE.get(service);
    }
}
