package com.opsdesk;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import org.springframework.stereotype.Component;

/** Kaveri Cloud's written knowledge: the on-call policy and one runbook per service (not every service has one yet). */
@Component
public class RunbookStore {

    public static final String ONCALL_POLICY = """
            # On-call at Kaveri Cloud

            - Acknowledge a SEV1 or SEV2 page within 15 minutes, a SEV3 within an hour.
            - A SEV1 means shops cannot take money: page the payments lead as well, at any hour.
            - Roll back before you debug: if a deploy in the last two hours lines up with the incident, roll it back first.
            - Write a postmortem for every SEV1 and SEV2 within three working days.
            """;

    private final Map<String, String> runbooks = new LinkedHashMap<>(Map.of(
            "checkout", """
                    # checkout runbook

                    1. Open the checkout dashboard and look at the error rate by payment method.
                    2. Card timeouts only? Check payments-api first: checkout waits for it.
                    3. Errors started after a deploy? Roll checkout back (rollback_deploy), then investigate.
                    4. Coupon errors are usually the pricing cache: clear it from the admin console.
                    """,
            "payments-api", """
                    # payments-api runbook

                    1. Check the bank gateway status page: most SEV1s are a bank, not us.
                    2. Settlement batch stuck? Look at the batch job's last log line; restart it once, never twice.
                    3. Page the payments lead for any SEV1, at any hour.
                    """,
            "storefront", """
                    # storefront runbook

                    1. Slow pages in the evening are usually the image service: check its cache hit rate.
                    2. Scale storefront out (more instances) before you change anything else.
                    """));

    public Optional<String> runbook(String service) {
        return Optional.ofNullable(runbooks.get(service));
    }

    /** The services that have a runbook. */
    public Set<String> services() {
        return runbooks.keySet();
    }
}
