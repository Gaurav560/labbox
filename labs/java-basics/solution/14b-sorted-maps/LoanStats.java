import java.util.List;
import java.util.Map;
import java.util.TreeMap;

// Chapter 15: one week of loans at Shelf, one title per loan.
public class LoanStats {
    static final List<String> LOANS = List.of(
            "Dune", "Matilda", "Dune", "Ulysses", "It", "Matilda", "Dune", "Emma", "It");

    public static Map<String, Integer> loansPerTitle(List<String> loans) {
        Map<String, Integer> counts = new TreeMap<>();
        for (String title : loans) {
            counts.merge(title, 1, Integer::sum);
        }
        return counts;
    }

    public static List<String> mostBorrowed(List<String> loans, int n) {
        return loansPerTitle(loans).entrySet().stream()
                .sorted(Map.Entry.<String, Integer>comparingByValue().reversed()
                        .thenComparing(Map.Entry.comparingByKey()))
                .limit(n)
                .map(Map.Entry::getKey)
                .toList();
    }

    public static void main(String[] args) {
        System.out.println(loansPerTitle(LOANS));
        System.out.println(mostBorrowed(LOANS, 3));
    }
}
