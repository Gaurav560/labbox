// Chapter 11: one object that holds other objects. The library owns its list of books.
import java.util.ArrayList;
import java.util.List;

public class Library {
    private final List<Book> books = new ArrayList<>();

    public void add(Book book) {
        books.add(book);
    }

    public Book find(String title) {
        for (Book book : books) {
            if (book.title().equals(title)) {
                return book;
            }
        }
        return null;
    }

    public int totalPages() {
        int total = 0;
        for (Book book : books) {
            total += book.pages();
        }
        return total;
    }

    public static void main(String[] args) {
        Library library = new Library();
        library.add(new Book("Dune", 612));
        library.add(new Book("Emma", 474));

        System.out.println(library.totalPages() + " pages");
        System.out.println(library.find("Emma"));
        System.out.println(library.find("It"));
    }
}

record Book(String title, int pages) { }
