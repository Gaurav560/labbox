package com.opsdesk;

import java.time.Duration;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.BooleanSupplier;
import java.util.function.IntConsumer;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * The log archive: logs older than a day are moved here, and reading them back is slow (half a second per hour of
 * logs), so a 24-hour export takes about 12 seconds.
 */
@Component
public class LogArchive {

    private final LogStore logs;
    /** One second for each hour of logs is twice the usual time. After three tries without an answer: a break of 30 seconds. */
    private final Patience patience = new Patience("the log archive", Duration.ofSeconds(1), Duration.ofSeconds(30));
    /** How the archive behaves in the lab: ok, or slow (every fourth hour hangs at the first try), or down (every try hangs). */
    private final String behaviour;
    private final Set<String> hung = ConcurrentHashMap.newKeySet();

    public LogArchive(LogStore logs) {
        this(logs, "ok");
    }

    @Autowired
    public LogArchive(LogStore logs, @Value("${opsdesk.archive:ok}") String behaviour) {
        this.logs = logs;
        this.behaviour = behaviour;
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
            int hour = h;
            List<String> found;
            try {
                found = patience.ask(() -> read(service, hour));
            } catch (CancellationException e) {
                return null; // somebody interrupted this thread
            }
            for (String line : found) {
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

    /** Reads one hour back. This is the slow part, and the part that can hang. */
    private List<String> read(String service, int hour) throws InterruptedException {
        boolean hangs = behaviour.equals("down") || behaviour.equals("slow") && hour % 4 == 0 && hung.add(service + hour);
        Thread.sleep(hangs ? 60_000 : 500);
        return logs.hour(service, hour);
    }
}
