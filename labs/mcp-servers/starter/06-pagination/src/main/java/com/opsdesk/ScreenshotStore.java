package com.opsdesk;

import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;

import org.springframework.stereotype.Component;

/** Screenshots engineers attached to incidents (drawn here at start-up, so the lab needs no image files). */
@Component
public class ScreenshotStore {

    private final Map<String, byte[]> shots = new TreeMap<>(Map.of(
            "INC-2041", Charts.screen("Payment failed", "The bank did not answer in time (timeout after 30 s).", "Order KC-88412, Mysuru, 09:14"),
            "INC-2043", Charts.screen("Coupon not valid", "DIWALI10 could not be applied to this order.", "Mobile app 7.3.1, 10:41")));

    public Optional<byte[]> screenshot(String incidentId) {
        return Optional.ofNullable(shots.get(incidentId));
    }

    /** The incidents that have a screenshot. */
    public Set<String> incidents() {
        return shots.keySet();
    }
}
