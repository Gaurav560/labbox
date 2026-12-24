package com.setu;

import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

import dev.langchain4j.agent.tool.P;
import dev.langchain4j.agent.tool.Tool;

/** One tool that only reads, and one that changes something. The second waits until a person has said yes. */
public class BookingTools {

    private final Map<String, String> bookings = new TreeMap<>(Map.of(
            "SR-1042", "Meera, 2 seats to Ratnagiri",
            "SR-1043", "Ravi, 1 seat to Karjat"));

    @Tool("The passenger, the seats and the destination of a booking")
    public String booking(@P("the booking number, for example SR-1042") String number) {
        return bookings.getOrDefault(number.trim().toUpperCase(Locale.ROOT), "There is no booking " + number);
    }

    @Tool(description = "Cancels a booking. This cannot be undone.", requiresApproval = true)
    public String cancel(@P("the booking number, for example SR-1042") String number) {
        String gone = bookings.remove(number.trim().toUpperCase(Locale.ROOT));
        return gone == null ? "There is no booking " + number : "Cancelled: " + gone;
    }

    public Map<String, String> all() {
        return bookings;
    }
}
