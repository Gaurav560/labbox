package com.setu;

import java.util.List;
import java.util.Map;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.input.PromptTemplate;

/** One request, told and shown: run with  mvn -q compile exec:java -Dexec.mainClass=com.setu.ShortForm */
public class ShortForm {

    /** Says what is wanted. */
    static final PromptTemplate TOLD = PromptTemplate.from("""
            Write this lost-property report in the short form of our station book. Answer with the short form only.
            Report: {{report}}
            Short form:""");

    /** Shows it too, with two finished examples. */
    static final PromptTemplate SHOWN = PromptTemplate.from("""
            Write this lost-property report in the short form of our station book. Answer with the short form only.
            Report: A blue umbrella was found on the Monsoon Mail, in coach 3.
            Short form: MM/3 UMBRELLA blue
            Report: Someone left a school bag with a red strap on the Ghat Express, coach 7.
            Short form: GE/7 BAG school, red strap
            Report: {{report}}
            Short form:""");

    public static void main(String[] args) {
        ChatModel model = Models.chatModel(System.getenv("OPENAI_BASE_URL"), System.getenv("OPENAI_API_KEY"));
        for (String report : List.of(
                "On the Konkan Breeze, coach 2, a passenger found a black phone with a broken screen.",
                "A child's green shoe was left on the Ghat Express in coach 5.")) {
            System.out.println("> " + report);
            System.out.println("  told:  " + model.chat(TOLD.apply(Map.of("report", report)).text()));
            System.out.println("  shown: " + model.chat(SHOWN.apply(Map.of("report", report)).text()));
        }
    }
}
