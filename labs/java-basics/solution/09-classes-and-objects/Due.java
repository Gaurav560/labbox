import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Random;

// Chapter 9: two kinds of objects that come with Java. When is a book due, and which book is the book of the day?
public class Due {
    public static void main(String[] args) {
        LocalDate borrowed = LocalDate.of(2026, 3, 2);
        LocalDate due = borrowed.plusDays(21);
        LocalDate returned = LocalDate.of(2026, 3, 30);

        System.out.println("Borrowed " + borrowed + ", due " + due);
        System.out.println("Days late: " + ChronoUnit.DAYS.between(due, returned));

        String[] titles = {"Dune", "Emma", "It", "Matilda"};
        Random random = new Random();
        int position = random.nextInt(titles.length);
        System.out.println("Book of the day: " + titles[position]);
    }
}
