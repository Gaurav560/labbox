package com.setu.check;

import java.util.Arrays;
import java.util.Locale;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.setu.Learn;
import com.setu.Rules;

class Ch01Check {

    /** A question, the name and the text of its answer, and the keyword that decides (or none). */
    record Case(String question, String name, String text, String keyword) {}

    @Test
    void ruleReply() {
        R.task("rule_reply", () -> {
            String refund = "Refunds: the full fare up to 24 hours before departure, half the fare after that.";
            String luggage = "Each passenger may carry 40 kg of luggage free of charge.";
            String pets = "Small pets travel in the guard's van, with a pet ticket of Rs 120.";
            String unknown = "Sorry, I don't know that yet. Please ask at the station office.";
            Case[] cases = {
                new Case("How do I get a refund?", "REFUND", refund, "refund"), new Case("REFUND please", "REFUND", refund, "refund"),
                new Case("Can I bring two bags?", "LUGGAGE", luggage, "bag"), new Case("Is my luggage free?", "LUGGAGE", luggage, "luggage"),
                new Case("Can my dog come?", "PETS", pets, "dog"), new Case("Do pets need a ticket?", "PETS", pets, "pet"),
                new Case("Are PETS allowed?", "PETS", pets, "pet"), new Case("What time is it?", "UNKNOWN", unknown, null),
                // two keywords in one question: the first rule that matches wins
                new Case("Do I get a refund for my dog's ticket?", "REFUND", refund, "refund"),
                new Case("Can my dog travel in a bag?", "LUGGAGE", luggage, "bag")};
            for (Case c : cases) {
                String[] got = new String[1];
                String printed = R.printed(() -> got[0] = Rules.reply(c.question()));
                if (c.text().equals(got[0])) continue;
                String lower = c.question().toLowerCase(Locale.ROOT);
                boolean two = c.question().contains("dog") && !c.name().equals("PETS");
                String why;
                if (Set.of("REFUND", "LUGGAGE", "PETS", "UNKNOWN").contains(String.valueOf(got[0]).strip())) {
                    why = "You returned the word " + got[0] + ". Return the constant " + c.name() + ", without quotes: it holds the text for the passenger.";
                } else if (printed.contains(c.text())) {
                    why = "Your method prints the answer. Return it: Setu can only send the passenger what comes after return.";
                } else if (!c.question().equals(lower) && c.text().equals(Rules.reply(lower))) {
                    why = "Capitals must not matter: lower-case the question first (toLowerCase), then look for the keyword.";
                } else if (two) {
                    why = "Two rules match this question. They are tried in order (refund, then luggage or bag, then pet or dog), and the first one that matches gives the answer, alone.";
                } else if (c.keyword() == null) {
                    why = "None of the keywords is in this question, so the answer is UNKNOWN.";
                } else {
                    why = "The question has \"" + c.keyword() + "\" in it, so the answer is " + c.name() + ". Look for every keyword with contains(...)"
                            + (c.question().contains(c.keyword() + "s") ? ": it finds \"" + c.keyword() + "\" inside \"" + c.keyword() + "s\" too." : ".");
                }
                R.fail("rule_reply", "Rules.reply(\"" + c.question() + "\") gave the wrong answer. " + why, c.text(), String.valueOf(got[0]));
                return;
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
                {40, 10, 30, 20},    // the same trains in a mixed order: the larger of the two tied delays comes first
                {3, 10, 12, 20, 25}, // one impatient passenger after 3 minutes: the first complaint is not the best threshold
                {20, 5, 30, 10}};    // the best threshold is the first delay of the list
            boolean[][] complaints = {
                {false, false, false, false, true, false, true, true, true, true},
                {true, false, true, false, true, false},
                {false, true, false, true},
                {true, false, false, true},
                {true, false, false, true, true},
                {true, false, true, false}};
            for (int i = 0; i < lates.length; i++) {
                int[] late = lates[i], given = late.clone(), answer = new int[1];   // the learner's code may change the list that it gets
                boolean[] complained = complaints[i];
                String printed = R.printed(() -> answer[0] = Learn.bestThreshold(given, complained.clone()));
                int want = reference(late, complained), got = answer[0];
                if (got == want) continue;
                int gotWrong = wrong(got, late, complained), wantWrong = wrong(want, late, complained);
                boolean candidate = Arrays.stream(late).anyMatch(m -> m == got);
                String hint;
                if (!Arrays.equals(given, late)) {
                    hint = "Your code changed the list minutesLate itself: it is now " + Arrays.toString(given)
                            + ". Each delay belongs to the answer at the same place in complained, so now they no longer fit together. Sort a copy (minutesLate.clone()), or do not sort at all.";
                } else if (got == 0 && printed.strip().endsWith(String.valueOf(want))) {
                    hint = "Your method prints the right threshold, " + want + ". Return it too: Setu.java can only use what comes after return.";
                } else if (!candidate) {
                    hint = "You returned " + got + ", which is not one of the delays in the list. Try only the values in minutesLate.";
                } else if (gotWrong == wantWrong) {
                    hint = "You returned " + got + ". " + want + " makes just as few mistakes (" + wantWrong + ") and is smaller, so keep " + want + ".";
                } else {
                    hint = "You returned " + got + ", which gets " + gotWrong + (gotWrong == 1 ? " example" : " examples") + " wrong; " + want + " gets "
                            + (wantWrong == 0 ? "none" : "only " + wantWrong) + " wrong. Try each value of minutesLate as the threshold, count its mistakes with mistakes(...), keep the one with the fewest.";
                }
                R.fail("learn_threshold", "Learn.bestThreshold(" + Arrays.toString(late) + ", ...) is not the best threshold. " + hint,
                        String.valueOf(want), String.valueOf(got));
                return;
            }
            R.pass("learn_threshold", "You did not write the rule; the examples chose it. That is machine learning, at its smallest.");
        });
    }
}
