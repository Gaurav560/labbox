package com.opsdesk;

/**
 * Kaveri Cloud's services, as a closed list. In a tool's input schema an enum becomes {"enum": [...]}: the model
 * can only choose one of these values, and cannot invent "payments" for payments-api.
 */
public enum Service {
    CHECKOUT("checkout"),
    PAYMENTS_API("payments-api"),
    NOTIFICATIONS("notifications"),
    SEARCH("search"),
    STOREFRONT("storefront");

    private final String id;

    Service(String id) {
        this.id = id;
    }

    /** The service's id in Opsdesk's data, like payments-api. */
    public String id() {
        return id;
    }
}
