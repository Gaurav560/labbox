package com.setu;

import dev.langchain4j.service.SystemMessage;

/** A station desk: the same question means different things at different stations. */
public interface StationDesk {

    // TODO (task template_service): the model must read: A passenger at <station> station asks: <question>
    //   Put that sentence, with named blanks, on this method, and say which parameter fills which blank.
    //   Both annotations are in dev.langchain4j.service.
    @SystemMessage(fromResource = "setu-system.txt")
    String ask(String station, String question);
}
