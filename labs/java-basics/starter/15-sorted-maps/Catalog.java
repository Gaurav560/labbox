// Chapter 15: a HashMap keeps no order; a TreeMap keeps its keys sorted. Run it: java Catalog.java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class Catalog {
    public static void main(String[] args) {
        List<String> titles = List.of("Ulysses", "Dune", "Matilda", "Emma", "It", "Beloved");

        Map<String, Integer> hashed = new HashMap<>();
        Map<String, Integer> sorted = new TreeMap<>();
        for (String t : titles) {
            hashed.put(t, t.length());
            sorted.put(t, t.length());
        }
        System.out.println(hashed);
        System.out.println(sorted);

        Set<String> authors = new TreeSet<>(List.of("Morrison", "Austen", "Joyce", "Austen", "Dahl"));
        System.out.println(authors);

        Map<String, Integer> counts = new TreeMap<>();
        for (String t : List.of("Dune", "Emma", "Dune")) {
            counts.merge(t, 1, Integer::sum);
        }
        System.out.println(counts);
    }
}
