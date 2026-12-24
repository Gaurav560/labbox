package com.setu;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import dev.langchain4j.data.message.SystemMessage;
import dev.langchain4j.data.message.UserMessage;
import dev.langchain4j.model.chat.ChatModel;

/** A model that makes up an answer is worse than no answer. Two defences: permission to say "I don't know", and facts. */
public final class Honest {

    static final String SYSTEM = "You are Setu, the help desk assistant of Sahyadri Rail, a small hill railway between Pune, Lonavala, Karjat and Ratnagiri. Answer passengers in at most three short sentences.";

    private Honest() {
    }

    // TODO (task honest_prompt): SYSTEM never tells the model what to do when it does not know. Add that to it:
    //   what to say (with the words "I don't know"), where the passenger can ask instead (the station office),
    //   and what the model must never invent.
    public static String honestSystem() {
        return SYSTEM;
    }

    /** The railway's real timetable and fares, from timetable.txt. */
    public static String facts() throws IOException {
        return Files.readString(Path.of("timetable.txt"));
    }

    // TODO (task grounded_answer): the model gets the old instructions and has never seen the timetable. Give it your
    //   honest instructions and, below them under the heading "Facts:", everything facts() returns.
    public static String ask(ChatModel model, String question) throws IOException {
        return model.chat(SystemMessage.from(SYSTEM), UserMessage.from(question)).aiMessage().text();
    }
}
