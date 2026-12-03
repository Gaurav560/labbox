import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class CheckRanking {
    static final List<String> LOANS = List.of(
            "Dune", "Matilda", "Dune", "Ulysses", "It", "Matilda", "Dune", "Emma", "It");

    public static void main(String[] a) {
        boolean countsOk = false;
        try {
            Map<String, Integer> want = new LinkedHashMap<>();
            want.put("Dune", 3); want.put("Emma", 1); want.put("It", 2); want.put("Matilda", 2); want.put("Ulysses", 1);
            List<String> given = new ArrayList<>(LOANS);
            Map<String, Integer> got = LoanStats.loansPerTitle(given);
            if (!given.equals(LOANS)) {
                T.fail("loans_per_title", "loansPerTitle changed the list it was given. Read the loans; put the counts in a new map.");
            } else if (got == null) {
                T.fail("loans_per_title", "loansPerTitle gave back null. Return the map you filled.");
            } else if (!want.equals(got)) {
                T.fail("loans_per_title", "loansPerTitle(LOANS) gave " + got + ", but it should be " + want + ".", want, got);
            } else if (!new ArrayList<>(got.keySet()).equals(new ArrayList<>(want.keySet()))) {
                T.fail("loans_per_title", "the counts are right, but the titles come out as " + got.keySet()
                        + ", not A to Z. A HashMap keeps no order at all: a TreeMap keeps its keys sorted.", want, got);
            } else if (!LoanStats.loansPerTitle(new ArrayList<>()).isEmpty()) {
                T.fail("loans_per_title", "loansPerTitle of an empty list should give back an empty map.");
            } else {
                countsOk = true;
                T.pass("loans_per_title");
            }
        } catch (NullPointerException e) {
            e.printStackTrace();
            T.fail("loans_per_title", "your code threw a NullPointerException. The first time a title shows up, counts.get(title) "
                    + "gives null, and null + 1 cannot be worked out. merge(title, 1, Integer::sum) puts 1 for a new title and adds 1 to an old one.");
        } catch (Throwable e) { T.crashed("loans_per_title", e); }

        try {
            List<String> got = LoanStats.mostBorrowed(new ArrayList<>(LOANS), 3);
            List<String> want = List.of("Dune", "It", "Matilda");
            List<String> all = List.of("Dune", "It", "Matilda", "Emma", "Ulysses");
            if (!countsOk && (got == null || got.isEmpty())) {
                T.fail("most_borrowed", "mostBorrowed needs the counts first: make loansPerTitle work (the task above), then rank its entries.");
            } else if (got == null) {
                T.fail("most_borrowed", "mostBorrowed gave back null. Return the list of titles.");
            } else if (got.equals(List.of("Emma", "Ulysses", "It"))) {
                T.fail("most_borrowed", "mostBorrowed(LOANS, 3) gave " + got + ": the fewest loans first. comparingByValue() sorts small to "
                        + "big; reversed() on it puts the biggest first.", want, got);
            } else if (got.size() == 3 && got.get(0).equals("Dune") && !got.equals(want)) {
                T.fail("most_borrowed", "mostBorrowed(LOANS, 3) gave " + got + ". Most loans first, well done, but It and Matilda both have 2 "
                        + "loans, so they should come A to Z: It, then Matilda. Put the tie rule in the comparator with "
                        + "thenComparing(Map.Entry.comparingByKey()), and call reversed() on comparingByValue() alone: reversed() at the "
                        + "end flips the titles too.", want, got);
            } else if (!got.equals(want)) {
                String why = got.size() != 3 ? " It gave " + got.size() + " titles: limit(n) keeps only the first n." : "";
                T.fail("most_borrowed", "mostBorrowed(LOANS, 3) gave " + got + ", but it should be " + want + "." + why, want, got);
            } else if (!all.equals(LoanStats.mostBorrowed(new ArrayList<>(LOANS), 10))) {
                T.fail("most_borrowed", "mostBorrowed(LOANS, 10) gave " + LoanStats.mostBorrowed(new ArrayList<>(LOANS), 10)
                        + ", but it should be all five: " + all + ". Asking for more titles than there are gives them all.", all, null);
            } else if (!List.of("Anna", "Zorba").equals(LoanStats.mostBorrowed(new ArrayList<>(List.of("Zorba", "Anna", "Zorba", "Anna", "Kim")), 2))) {
                T.fail("most_borrowed", "with loans Zorba, Anna, Zorba, Anna, Kim and n = 2, mostBorrowed gave "
                        + LoanStats.mostBorrowed(new ArrayList<>(List.of("Zorba", "Anna", "Zorba", "Anna", "Kim")), 2)
                        + ", but it should be [Anna, Zorba]: both have 2 loans, so A to Z.");
            } else if (!LoanStats.mostBorrowed(new ArrayList<>(), 3).isEmpty()) {
                T.fail("most_borrowed", "mostBorrowed of an empty list should give back an empty list.");
            } else {
                T.pass("most_borrowed");
            }
        } catch (Throwable e) { T.crashed("most_borrowed", e); }
    }
}
