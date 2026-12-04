package com.opsdesk;

import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Component;

/**
 * Each service's application logs for 3 December, one hour at a time. Reading an hour is slow (it comes from cold
 * storage), so a 24-hour export takes about a second. Some lines contain card numbers: a payment library logs too much.
 */
@Component
public class LogStore {

    /** The log lines of one service for one hour (0 to 23), oldest first. */
    public List<String> hour(String service, int hour) {
        try {
            Thread.sleep(40); // cold storage
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        var out = new ArrayList<String>();
        for (int m = 0; m < 60; m++) {
            String t = String.format("%02d:%02d:%02d", hour, m, (m * 7) % 60);
            int order = 80000 + hour * 60 + m;
            switch (service) {
                case "checkout" -> {
                    out.add(t + " INFO  order KC-" + order + " paid, " + (m % 4 == 0 ? "1 item" : (1 + m % 4) + " items"));
                    if (m % 10 == 3) {
                        out.add(t + " DEBUG gateway request card=4111111111111111 amount=" + (299 + m * 10) + ".00");
                    }
                    if (hour >= 9 && m % 7 == 0) {
                        out.add(t + " WARN  gateway timeout for order KC-" + order + " (card 5555 5555 5555 4444) after 30000 ms");
                    }
                }
                case "payments-api" -> {
                    out.add(t + " INFO  settlement batch step " + m + " done");
                    if (m % 15 == 0) {
                        out.add(t + " INFO  refund for card 4111 1111 1111 1111 queued");
                    }
                }
                default -> out.add(t + " INFO  " + service + " healthy, " + (40 + m) + " requests a second");
            }
        }
        return out;
    }
}
