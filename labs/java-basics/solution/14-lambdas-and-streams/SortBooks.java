// Chapter 14: sorting your own objects, by any rule you like.
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class SortBooks {
    record Book(String author, String title, int pages) implements Comparable<Book> {
        @Override
        public int compareTo(Book other) {
            return title.compareTo(other.title());
        }
    }

    static List<String> titles(List<Book> books) {
        return books.stream().map(Book::title).toList();
    }

    public static void main(String[] args) {
        List<Book> shelf = new ArrayList<>(List.of(
                new Book("Austen", "Persuasion", 249),
                new Book("Herbert", "Dune", 612),
                new Book("Austen", "Emma", 474)));

        shelf.sort(Comparator.comparing(Book::pages));
        System.out.println(titles(shelf));

        shelf.sort(Comparator.comparing(Book::author)
                .thenComparing(Book::title));
        System.out.println(titles(shelf));

        shelf.sort(Comparator.naturalOrder());
        System.out.println(titles(shelf));
    }
}
