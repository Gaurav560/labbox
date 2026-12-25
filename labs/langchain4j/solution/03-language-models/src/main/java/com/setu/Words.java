package com.setu;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

/** Text to words: the first step of every language program, old and new. */
public final class Words {

    private Words() {
    }

    /** The words of a text, in lower case. Letters, the marks on them (as in Marathi) and digits stay together. */
    public static List<String> split(String text) {
        List<String> out = new ArrayList<>();
        for (String w : text.toLowerCase(Locale.ROOT).split("[^\\p{L}\\p{M}\\p{N}]+")) {
            if (!w.isEmpty()) {
                out.add(w);
            }
        }
        return out;
    }

    /** A "bag of words": every word of the text with how often it appears, A to Z. */
    public static Map<String, Integer> count(String text) {
        Map<String, Integer> counts = new TreeMap<>();
        for (String w : split(text)) {
            counts.merge(w, 1, Integer::sum);
        }
        return counts;
    }
}
