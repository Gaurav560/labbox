import java.util.ArrayList;
import java.util.List;

/** Chapter 14: passing and sortByLength in Streams.java. */
public class CheckStreams {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("passing", CheckStreams::passing),
                L.task("sort_by_length", CheckStreams::sortByLength));
    }

    static void passing() throws Exception {
        L.Fn passing = L.code("Streams.java").method("passing", "public static List<Integer> passing(List<Integer> marks)");
        List<List<Integer>> in = List.of(List.of(72, 30, 90, 40, 39), List.of(), List.of(100, 0, 41, 55), List.of(40, 95, 40, 12, 61, 78));
        List<List<Integer>> want = List.of(List.of(72, 90, 40), List.of(), List.of(100, 41, 55), List.of(40, 95, 40, 61, 78));
        for (int i = 0; i < in.size(); i++) {
            List<Integer> marks = in.get(i);
            List<Integer> right = want.get(i);
            List<Integer> given = new ArrayList<>(marks);
            String call = passing.text(marks);
            Object got = passing.call(given);
            if (!given.equals(marks)) throw L.no(call + " changed the list it was given: it is now " + given + ". filter builds a new list and leaves the old one alone.", marks, given);
            if (L.same(got, right)) continue;
            String more = L.same(got, marks) ? " Those are all the marks you were given. A stream never changes the list it came from: give back what toList() makes."
                    : L.same(got, List.of(72, 90)) ? " 40 itself passes: the task says 40 or more."
                    : L.same(got, List.of(30, 39)) || L.same(got, List.of(30, 40, 39)) ? " Those are the others: filter keeps the items for which the lambda says true."
                    : L.same(got, right.stream().sorted().toList()) ? " The right marks, but keep them in their original order."
                    : L.same(got, right.stream().distinct().toList()) ? " The 40 is in the list twice, and both of them passed."
                    : got instanceof List<?> l && l.size() == marks.size() ? " As many as before, and some of them changed: map turns every item into something else. filter keeps an item or drops it."
                    : Slips.has(L.body(L.source("Streams.java"), "passing"), "takeWhile") ? " takeWhile stops at the first mark that did not pass. filter looks at every one of them."
                    : got instanceof List<?> l && l.isEmpty() ? " Nothing came back. The list that toList() makes at the end is the answer: return it."
                    : got instanceof List<?> l && l.size() < right.size() ? " Some that passed are missing: 40 and everything above it has to come through." : "";
            throw L.no(call + " gave " + L.show(got) + ", but it should be " + right + "." + more, right, got);
        }
        // The task asks for a stream. Anything with a loop, removeIf or add and no stream at all is the old way.
        String body = L.body(L.source("Streams.java"), "passing");
        if (!body.toLowerCase().contains("stream") && body.matches("(?s).*(\\b(for|while)\\s*\\(|\\bremoveIf\\b|\\bforEach\\b).*")) {
            throw L.no("the marks are right. But this task asks for a stream, and you did it without one. Start with marks.stream(), let filter keep the marks, and end with toList().");
        }
    }

    static boolean longestFirst(Object got, List<String> words) {
        if (!(got instanceof List<?> l) || l.size() != words.size() || !l.containsAll(words)) return false;
        for (int i = 1; i < l.size(); i++) if (String.valueOf(l.get(i)).length() > String.valueOf(l.get(i - 1)).length()) return false;
        return true;
    }

    static void sortByLength() throws Exception {
        L.Fn sortByLength = L.code("Streams.java").method("sortByLength", "public static List<String> sortByLength(List<String> words)");
        List<List<String>> in = List.of(List.of("banana", "fig", "apple", "kiwi", "date"), List.of("plum", "pear", "pea"), List.of(), List.of("kiwi", "fig", "kiwi"));
        List<List<String>> want = List.of(List.of("fig", "date", "kiwi", "apple", "banana"), List.of("pea", "pear", "plum"), List.of(), List.of("fig", "kiwi", "kiwi"));
        for (int i = 0; i < in.size(); i++) {
            List<String> words = in.get(i);
            List<String> right = want.get(i);
            List<String> given = new ArrayList<>(words);
            String call = sortByLength.text(words);
            Object got = sortByLength.call(given);
            if (!given.equals(words)) throw L.no(call + " changed the list it was given: it is now " + given + ". Sort a stream, or a copy.", words, given);
            if (L.same(got, right)) continue;
            String more = L.same(got, words) ? Slips.has(L.body(L.source("Streams.java"), "sortByLength"), "\\.sort\\(") ? " That is the old order: the sorted one is the copy, so give that one back." : " That is the old order."
                    : L.same(got, List.of("fig", "kiwi")) ? " The word kiwi is in the list twice, and both of them stay."
                    : L.same(got, List.of("pea", "plum", "pear")) ? " The lengths are right. plum and pear begin with the same letter, so the whole words have to be compared: A to Z."
                    : L.same(got, words.stream().sorted().toList()) ? " That is A to Z. The length is the first rule; the alphabet only decides between words of the same length."
                    : L.same(got, words.stream().sorted((a, b) -> a.length() - b.length()).toList()) ? " The lengths are right. date and kiwi are equally long, so they need a second rule: A to Z."
                    : longestFirst(got, words) ? " That is the longest first: turn the length rule round." : "";
            throw L.no(call + " gave " + L.show(got) + ", but it should be " + right + "." + more, right, got);
        }
    }
}
