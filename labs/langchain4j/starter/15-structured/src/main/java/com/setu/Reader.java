package com.setu;

import dev.langchain4j.service.UserMessage;

/** Reads passengers' messages and returns Java objects instead of text. */
public interface Reader {

    // TODO (task extract_trip): the booking system needs the four fields of a TripRequest, and this method gives it a text.
    //   Change what the method returns.
    @UserMessage("For you, today is always Monday 23 November 2026; tomorrow is 2026-11-24. Ignore any other current date. "
            + "Read this booking message and extract the trip: {{it}}")
    String trip(String message);

    // TODO (task classify_topic): add a method named topic that takes a passenger's message (a String) and returns the
    //   Topic it belongs to. Ask the model: Which team should handle this passenger message? <the message>
}
