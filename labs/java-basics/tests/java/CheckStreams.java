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
        List<List<Integer>> in = List.of(List.of(72, 30, 90, 40, 39), List.of(), List.of(100, 0, 41, 55));
        List<List<Integer>> want = List.of(List.of(72, 90, 40), List.of(), List.of(100, 41, 55));
        for (int i = 0; i < in.size(); i++) {
            List<Integer> marks = in.get(i);
            List<Integer> right = want.get(i);
            List<Integer> given = new ArrayList<>(marks);
            String call = passing.text(marks);
            Object got = passing.call(given);
            if (!given.equals(marks)) throw L.no(call + " changed the list it was given: it is now " + given + ". filter builds a new list and leaves the old one alone.", marks, given);
            if (L.same(got, right)) continue;
            String more = L.same(got, List.of(72, 90)) ? " 40 itself passes: the task says 40 or more."
                    : L.same(got, List.of(30, 39)) || L.same(got, List.of(30, 40, 39)) ? " Those are the others: filter keeps the items for which the lambda says true."
                    : L.same(got, right.stream().sorted().toList()) ? " The right marks, but keep them in their original order." : "";
            throw L.no(call + " gave " + L.show(got) + ", but it should be " + right + "." + more, right, got);
        }
    }

    static void sortByLength() throws Exception {
        L.Fn sortByLength = L.code("Streams.java").method("sortByLength", "public static List<String> sortByLength(List<String> words)");
        List<List<String>> in = List.of(List.of("banana", "fig", "apple", "kiwi", "date"), List.of("plum", "pear", "pea"), List.of());
        List<List<String>> want = List.of(List.of("fig", "date", "kiwi", "apple", "banana"), List.of("pea", "pear", "plum"), List.of());
        for (int i = 0; i < in.size(); i++) {
            List<String> words = in.get(i);
            List<String> right = want.get(i);
            List<String> given = new ArrayList<>(words);
            String call = sortByLength.text(words);
            Object got = sortByLength.call(given);
            if (!given.equals(words)) throw L.no(call + " changed the list it was given: it is now " + given + ". Sort a stream, or a copy.", words, given);
            if (L.same(got, right)) continue;
            String more = L.same(got, words) ? " That is the old order."
                    : L.same(got, words.stream().sorted().toList()) ? " That is A to Z. The length is the first rule; the alphabet only decides between words of the same length."
                    : L.same(got, words.stream().sorted((a, b) -> a.length() - b.length()).toList()) ? " The lengths are right. date and kiwi are equally long, so they need a second rule: A to Z."
                    : L.same(got, right.reversed()) || L.same(got, words.stream().sorted((a, b) -> b.length() - a.length()).toList()) ? " That is the longest first." : "";
            throw L.no(call + " gave " + L.show(got) + ", but it should be " + right + "." + more, right, got);
        }
    }
}
