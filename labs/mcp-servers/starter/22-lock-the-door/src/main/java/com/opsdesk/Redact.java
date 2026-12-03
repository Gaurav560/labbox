package com.opsdesk;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Hides card numbers in text: 13 to 19 digits, with or without spaces or dashes, become their last four digits. */
final class Redact {

    private static final Pattern CARD = Pattern.compile("\\b(?:\\d[ -]?){12,18}\\d\\b");

    private Redact() {
    }

    /** The text with every card number replaced, like "card **** 4444". */
    static String cards(String text) {
        return CARD.matcher(text).replaceAll(m -> {
            String digits = m.group().replaceAll("\\D", "");
            return Matcher.quoteReplacement("**** " + digits.substring(digits.length() - 4));
        });
    }
}
