// Chapter 10: every object is an Object. What is in the lost-property box?
public class Anything {
    record Book(String title) { }

    public static void main(String[] args) {
        Object[] box = {"a blue scarf", new Book("Dune"), new Umbrella()};
        for (Object thing : box) {
            System.out.println(thing);
            if (thing instanceof Book b) {
                System.out.println("  a book: put " + b.title() + " back on its shelf");
            }
        }
    }
}

class Umbrella {
    String colour = "red";
}
