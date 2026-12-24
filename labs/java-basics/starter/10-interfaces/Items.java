// Chapter 10: an abstract class. Books and DVDs share finished code, and each fills in its own number of days.
public class Items {
    abstract static class Item {
        final String name;

        Item(String name) {
            this.name = name;
        }

        abstract int loanDays();

        String label() {
            return name + ": back within " + loanDays() + " days";
        }
    }

    static class Book extends Item {
        Book(String name) {
            super(name);
        }

        @Override
        int loanDays() {
            return 21;
        }
    }

    static class Dvd extends Item {
        Dvd(String name) {
            super(name);
        }

        @Override
        int loanDays() {
            return 7;
        }
    }

    public static void main(String[] args) {
        Item[] desk = {new Book("Dune"), new Dvd("Planet Earth")};
        for (Item item : desk) {
            System.out.println(item.label());
        }
    }
}
