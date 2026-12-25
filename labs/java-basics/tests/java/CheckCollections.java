import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Chapter 11: topN in ListTools.java and count in WordCounter.java. */
public class CheckCollections {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("top_n", CheckCollections::topN),
                L.task("word_counts", CheckCollections::count));
    }

    static void topN() throws Exception {
        L.Fn topN = L.code("ListTools.java").method("topN", "public static List<Integer> topN(List<Integer> numbers, int n)");
        List<List<Integer>> in = List.of(List.of(72, 45, 90, 66), List.of(5, 1), List.of(1, 5, 3), List.of(3, 1), List.of(), List.of(5, 9, 9), List.of(9, 100, 25));
        int[] n = {2, 5, 7, 0, 2, 2, 2};
        List<List<Integer>> want = List.of(List.of(90, 72), List.of(5, 1), List.of(5, 3, 1), List.of(), List.of(), List.of(9, 9), List.of(100, 25));
        for (int i = 0; i < n.length; i++) {
            List<Integer> before = in.get(i);
            List<Integer> right = want.get(i);
            int most = n[i];
            List<Integer> given = new ArrayList<>(before);
            String call = topN.text(before, most);
            Object got;
            try {
                got = topN.call(given, most);
            } catch (L.Threw e) {
                boolean onPurpose = L.onPurpose(e.getCause()) && most > before.size();
                if (!onPurpose && (!(e.getCause() instanceof IndexOutOfBoundsException) || most <= before.size())) throw e;
                L.OUT.print(L.trace(e.getCause()));
                if (onPurpose) throw L.no(call + " stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ". There are only " + before.size() + " numbers, and asking for more is allowed: then all of them come back.");
                throw L.no(call + " stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ". There are only " + before.size()
                        + " numbers: take at most as many as the list has, with Math.min.");
            }
            if (!given.equals(before)) {
                throw L.no(call + " changed the list it was given: it is now " + given + ". Sort a copy: new ArrayList<>(numbers).", before, given);
            }
            if (L.same(got, right)) continue;
            List<Integer> small = before.stream().sorted().limit(most).toList();
            String more = L.same(got, small) && right.size() > 1 ? " Those are the smallest first: sort biggest first with Comparator.reverseOrder()."
                    : L.same(got, before.stream().limit(most).toList()) && !before.isEmpty() ? " Those are the first ones of the list, in their old order: sort the copy first."
                    : L.same(got, List.of(9, 5)) ? " The list holds 9 twice, and equal numbers count one by one. (A set keeps only one of each.)"
                    : L.same(got, right.reversed()) && right.size() > 1 ? " The right numbers, the wrong way round: biggest first."
                    : L.same(got, small.reversed()) && right.size() > 1 ? " Those are the smallest ones. Sort the biggest to the front, and then take the first n."
                    : L.same(got, List.of(9, 25)) ? " These were compared like words, letter by letter, and there 9 is more than 100. Compare the numbers themselves."
                    : got == null ? " A list without items is a list too, and null is not."
                    : got instanceof List<?> l && l.size() < right.size() ? " n is " + most + ", and there are " + before.size() + " numbers: " + (most > before.size() ? "then all of them come back." : right.size() + " have to come back.")
                    : got instanceof List<?> l && l.size() > right.size() ? " n is " + most + ": only that many come back." : "";
            throw L.no(call + " gave " + L.show(got) + ", but it should be " + right + "." + more, right, got);
        }
    }

    static void count() throws Exception {
        L.Fn count = L.code("WordCounter.java").method("count", "public static Map<String, Integer> count(List<String> words)");
        List<List<String>> in = List.of(List.of("jelly", "Cookie", "JELLY", "jelly"), List.of(), List.of("a", "B", "b"));
        List<Map<String, Integer>> want = List.of(new TreeMap<>(Map.of("jelly", 3, "cookie", 1)), new TreeMap<>(), new TreeMap<>(Map.of("a", 1, "b", 2)));
        for (int i = 0; i < in.size(); i++) {
            Map<String, Integer> right = want.get(i);
            count.gives(right, got -> {
                if (got == null) return " No words give an empty map, and null is no map at all.";
                if (!(got instanceof Map<?, ?> m) || m.isEmpty()) return "";
                if (right.size() > 1 && m.size() == 1 && m.values().stream().allMatch(v -> L.same(v, 1))) return " Only one word was counted. Is there a return inside the loop, or is the map made there, new for every word?";
                if (m.keySet().stream().anyMatch(k -> k instanceof String s && !s.equals(s.toLowerCase()))) return " Words with capitals are keys of their own: turn each word into small letters first, and use that as the key everywhere.";
                if (m.keySet().equals(right.keySet()) && m.values().stream().allMatch(v -> L.same(v, 1))) return " put replaces the old number: read it first, with getOrDefault(word, 0), and put back one more.";
                if (m.keySet().equals(right.keySet()) && right.entrySet().stream().allMatch(e -> L.same(m.get(e.getKey()), e.getValue() - 1))) return " Every number is one too small: the first time a word comes, its count is 1.";
                return " Every key is a word in small letters, and its value says how many times that word came.";
            }, in.get(i));
        }
    }
}
