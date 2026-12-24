package com.setu.check;

import org.junit.jupiter.api.Test;

import com.setu.Learn;
import com.setu.Rules;

class Ch01Check {

    @Test
    void ruleReply() {
        R.task("rule_reply", () -> {
            String refund = "Refunds: the full fare up to 24 hours before departure, half the fare after that.";
            String luggage = "Each passenger may carry 40 kg of luggage free of charge.";
            String pets = "Small pets travel in the guard's van, with a pet ticket of Rs 120.";
            String unknown = "Sorry, I don't know that yet. Please ask at the station office.";
            String[][] cases = {
                {"How do I get a refund?", refund}, {"REFUND please", refund},
                {"Can I bring two bags?", luggage}, {"Is my luggage free?", luggage},
                {"Can my dog come?", pets}, {"Are PETS allowed?", pets},
                {"What time is it?", unknown}};
            for (String[] c : cases) {
                String got = Rules.reply(c[0]);
                if (!c[1].equals(got)) {
                    String why = c[0].equals("REFUND please") || c[0].equals("Are PETS allowed?")
                            ? "Capitals must not matter: lower-case the question first (toLowerCase), then look for the keyword."
                            : "Check the keywords: refund; luggage or bag; pet or dog; anything else gets UNKNOWN.";
                    R.fail("rule_reply", "Rules.reply(\"" + c[0] + "\") gave the wrong answer. " + why, c[1], String.valueOf(got));
                    return;
                }
            }
            R.pass("rule_reply", "Your rules answer every question they were written for, in any capitals. Now ask them about a suitcase.");
        });
    }

    /** The check's own count, so a changed mistakes(...) in the learner's file cannot move the answer. */
    static int wrong(int threshold, int[] late, boolean[] complained) {
        int n = 0;
        for (int i = 0; i < late.length; i++) {
            if ((late[i] >= threshold) != complained[i]) n++;
        }
        return n;
    }

    static int reference(int[] late, boolean[] complained) {
        int best = Integer.MAX_VALUE, fewest = Integer.MAX_VALUE;
        for (int c : late) {
            int wrong = wrong(c, late, complained);
            if (wrong < fewest || (wrong == fewest && c < best)) {
                best = c;
                fewest = wrong;
            }
        }
        return best;
    }

    @Test
    void learnThreshold() {
        R.task("learn_threshold", () -> {
            int[][] lates = {
                {0, 2, 5, 8, 12, 15, 18, 25, 30, 45},
                {40, 3, 20, 7, 33, 1},
                {10, 20, 30, 40},
                {40, 10, 30, 20}};  // the same trains in a mixed order: the larger of the two tied delays comes first
            boolean[][] complaints = {
                {false, false, false, false, true, false, true, true, true, true},
                {true, false, true, false, true, false},
                {false, true, false, true},
                {true, false, false, true}};
            for (int i = 0; i < lates.length; i++) {
                int want = reference(lates[i], complaints[i]);
                int got = Learn.bestThreshold(lates[i], complaints[i]);
                if (got != want) {
                    int[] late = lates[i];
                    int gotWrong = wrong(got, late, complaints[i]), wantWrong = wrong(want, late, complaints[i]);
                    boolean candidate = java.util.Arrays.stream(late).anyMatch(m -> m == got);
                    String hint = !candidate
                            ? "You returned " + got + ", which is not one of the delays in the list. Try only the values in minutesLate."
                            : gotWrong == wantWrong
                                    ? "You returned " + got + ". " + want + " makes just as few mistakes (" + wantWrong + ") and is smaller, so keep " + want + "."
                                    : "You returned " + got + ", which gets " + gotWrong + " examples wrong; " + want + " gets only " + wantWrong
                                            + " wrong. Try each value of minutesLate as the threshold, count its mistakes with mistakes(...), keep the one with the fewest.";
                    R.fail("learn_threshold", "Learn.bestThreshold(" + java.util.Arrays.toString(late) + ", ...) is not the best threshold. " + hint,
                            String.valueOf(want), String.valueOf(got));
                    return;
                }
            }
            R.pass("learn_threshold", "You did not write the rule; the examples chose it. That is machine learning, at its smallest.");
        });
    }
}
