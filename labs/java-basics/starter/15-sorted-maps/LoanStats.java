import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

// Chapter 15: one week of loans at Shelf, one title per loan.
public class LoanStats {
    static final List<String> LOANS = List.of(
            "Dune", "Matilda", "Dune", "Ulysses", "It", "Matilda", "Dune", "Emma", "It");

    // TODO (task loans_per_title): {title: how many loans}, with the titles in alphabetical order.
    public static Map<String, Integer> loansPerTitle(List<String> loans) {
        return new TreeMap<>();
    }

    // TODO (task most_borrowed): the n most borrowed titles, most loans first; the same number of loans A to Z.
    public static List<String> mostBorrowed(List<String> loans, int n) {
        return new ArrayList<>();
    }

    public static void main(String[] args) {
        System.out.println(loansPerTitle(LOANS));
        System.out.println(mostBorrowed(LOANS, 3));
    }
}
