package com.setu;

import java.util.List;
import java.util.Locale;

/** A golden set: real questions with a word the right answer must contain. */
public final class Eval {

    public record Golden(String question, String mustContain) {
    }

    public static final List<Golden> GOLDEN = List.of(
            new Golden("When does the Ghat Express leave Pune?", "07:15"),
            new Golden("How much is a ticket from Pune to Ratnagiri?", "420"),
            new Golden("On which day does the Konkan Breeze not run?", "Tuesday"),
            new Golden("When does the Monsoon Mail reach Karjat?", "18:40"),
            new Golden("Does a child of 10 pay the full fare?", "station office"),
            new Golden("Is there wifi on the Ghat Express?", "station office"));

    private Eval() {
    }

    // TODO (task golden_eval): ask every question of the golden set, and return the share of right answers, from 0.0 to 1.0.
    //   An answer is right when it contains the text mustContain, in capitals or not. For every wrong answer, print a
    //   line that starts with MISSED and shows the question and the answer.
    public static double passRate(Assistant assistant, List<Golden> golden) {
        return 0;
    }
}
