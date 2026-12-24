// Chapter 12: one record that can hold any two types, and a method for a list of anything.
import java.util.List;

public class Pair {
    record Two<A, B>(A first, B second) { }

    static <T> T firstOr(List<T> items, T fallback) {
        return items.isEmpty() ? fallback : items.get(0);
    }

    // TODO (task loan_record): write the generic method lastOr(items, fallback): the last item of a list of any type, or the fallback when the list is empty.

    public static void main(String[] args) {
        Two<String, Integer> shelf = new Two<>("Dune", 4);
        Two<String, Boolean> late = new Two<>("Emma", true);
        System.out.println(shelf + " " + late);
        int number = shelf.second();
        System.out.println(number + 1);
        System.out.println(firstOr(List.of("Asha", "Riya"), "nobody") + " " + firstOr(List.of(), "nobody"));
    }
}
