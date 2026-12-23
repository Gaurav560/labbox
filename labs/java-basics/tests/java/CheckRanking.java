import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Chapter 15: loansPerTitle and mostBorrowed in LoanStats.java. */
public class CheckRanking {
    static final List<String> LOANS = List.of("Dune", "Matilda", "Dune", "Ulysses", "It", "Matilda", "Dune", "Emma", "It");
    static final String COUNT = "public static Map<String, Integer> loansPerTitle(List<String> loans)";
    static final String RANK = "public static List<String> mostBorrowed(List<String> loans, int n)";

    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("loans_per_title", CheckRanking::loansPerTitle),
                L.task("most_borrowed", CheckRanking::mostBorrowed));
    }

    static void loansPerTitle() throws Exception {
        L.Fn loansPerTitle = L.code("LoanStats.java").method("loansPerTitle", COUNT);
        List<List<String>> in = List.of(LOANS, List.of(), List.of("Zorba", "Anna", "Zorba"));
        for (int i = 0; i < in.size(); i++) {
            List<String> loans = in.get(i);
            String what = i == 0 ? "loansPerTitle(LOANS)" : loansPerTitle.text(loans);
            Map<String, Integer> want = new TreeMap<>();
            for (String t : loans) want.merge(t, 1, Integer::sum);
            List<String> given = new ArrayList<>(loans);
            Object got;
            try {
                got = loansPerTitle.call(given);
            } catch (L.Threw e) {
                if (!(e.getCause() instanceof NullPointerException n)) throw e;
                L.OUT.print(L.trace(n));
                throw L.no(what + " stopped with a NullPointerException" + L.learnerLine(n.getStackTrace()) + ". The first time a title shows up, get gives null, and null + 1 cannot be worked out. merge puts 1 for a new title and adds 1 to an old one.");
            }
            if (!given.equals(loans)) throw L.no("loansPerTitle changed the list it was given. Read the loans, and put the counts in a new map.", loans, given);
            if (!L.same(got, want)) {
                String more = got instanceof Map<?, ?> m && m.keySet().equals(want.keySet()) && m.values().stream().allMatch(v -> L.same(v, 1)) && !loans.isEmpty() ? " put replaces the old number: merge adds to it." : "";
                throw L.no(what + " gave " + L.show(got) + ", but it should be " + want + "." + more, want, got);
            }
            List<?> order = new ArrayList<>(((Map<?, ?>) got).keySet());
            if (!order.equals(new ArrayList<>(want.keySet()))) {
                throw L.no("the counts are right, but the titles come out as " + order + ", not A to Z. A HashMap keeps no order at all. Which map keeps its keys sorted?", want, got);
            }
        }
    }

    static void mostBorrowed() throws Exception {
        L.Code code = L.code("LoanStats.java");
        L.Fn mostBorrowed = code.method("mostBorrowed", RANK);
        List<String> all = List.of("Dune", "It", "Matilda", "Emma", "Ulysses");
        List<String> tie = List.of("Zorba", "Anna", "Zorba", "Anna", "Kim");
        List<List<String>> in = List.of(LOANS, LOANS, tie, List.of());
        int[] n = {3, 10, 2, 3};
        List<List<String>> want = List.of(List.of("Dune", "It", "Matilda"), all, List.of("Anna", "Zorba"), List.of());
        for (int i = 0; i < n.length; i++) {
            List<String> loans = in.get(i);
            List<String> right = want.get(i);
            int most = n[i];
            String what = "mostBorrowed(" + (loans == LOANS ? "LOANS" : L.show(loans)) + ", " + most + ")";
            List<String> given = new ArrayList<>(loans);
            Object got = mostBorrowed.call(given, most);
            if (L.same(got, right)) continue;
            if (got instanceof List<?> l && l.isEmpty() && !counts(code)) {
                throw L.no(what + " gave []. It needs the counts first: make loansPerTitle work (the task above), then rank its entries.", right, got);
            }
            String more = L.same(got, List.of("Emma", "Ulysses", "It")) ? " Those have the fewest loans: comparingByValue() sorts small to big, and reversed() turns it round."
                    : L.same(got, List.of("Dune", "Matilda", "It")) || L.same(got, List.of("Zorba", "Anna")) ? " Most loans first, well done. For the same number of loans the titles should be A to Z: add that as a second rule, and turn round only the first one."
                    : got instanceof List<?> l && l.size() > right.size() && l.subList(0, right.size()).equals(right) ? " The order is right, but these are " + l.size() + " titles: limit(n) lets only the first n through."
                    : got instanceof List<?> l && !l.isEmpty() && !(l.getFirst() instanceof String) ? " Turn each entry into its title at the end: its key." : "";
            throw L.no(what + " gave " + L.show(got) + ", but it should be " + right + "." + more, right, got);
        }
    }

    /** Does loansPerTitle count at all? */
    static boolean counts(L.Code code) {
        try {
            return code.method("loansPerTitle", COUNT).call(new ArrayList<>(LOANS)) instanceof Map<?, ?> m && !m.isEmpty();
        } catch (RuntimeException e) {
            return false;
        }
    }
}
