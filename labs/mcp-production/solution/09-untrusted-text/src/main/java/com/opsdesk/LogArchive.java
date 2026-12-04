package com.opsdesk;

import java.util.function.BooleanSupplier;
import java.util.function.IntConsumer;

import org.springframework.stereotype.Component;

/**
 * The log archive: logs older than a day are moved here, and reading them back is slow (half a second per hour of
 * logs), so a 24-hour export takes about 12 seconds.
 */
@Component
public class LogArchive {

    private final LogStore logs;

    public LogArchive(LogStore logs) {
        this.logs = logs;
    }

    /**
     * Exports the last hours of one service's logs of 3 December. Calls afterHour with the number of hours done after
     * each one, and checks stop before each hour: when it says true, stops and returns null.
     */
    public String export(String service, int hours, IntConsumer afterHour, BooleanSupplier stop) {
        int lines = 0;
        int masked = 0;
        for (int h = 24 - hours; h < 24; h++) {
            if (stop.getAsBoolean()) {
                return null;
            }
            try {
                Thread.sleep(500); // the archive is slow
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return null;
            }
            for (String line : logs.hour(service, h)) {
                lines++;
                if (!Redact.cards(line).equals(line)) {
                    masked++;
                }
            }
            afterHour.accept(h - (24 - hours) + 1);
        }
        return "Exported " + lines + " lines of " + service + " logs (the last " + hours + " hours of 3 December); "
                + masked + " card numbers masked.";
    }
}
