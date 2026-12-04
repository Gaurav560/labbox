package com.opsdesk;

import java.util.Map;

/** Which team owns each service: only that team may roll it back. */
final class Teams {

    private Teams() {
    }

    static final Map<String, String> OWNERS = Map.of("checkout", "payments", "payments-api", "payments", "search", "growth",
            "notifications", "platform", "storefront", "platform");

    static String owner(String service) {
        return OWNERS.get(service);
    }
}
