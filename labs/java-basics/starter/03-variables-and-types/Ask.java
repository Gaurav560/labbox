// Chapter 3: Shelf asks the person at the desk two questions.
public class Ask {
    public static void main(String[] args) {
        String name = IO.readln("Who brings a book back? ");
        String answer = IO.readln("How many days late? ");

        int daysLate = Integer.parseInt(answer);
        System.out.println(name + " pays " + daysLate * 2 + " rupees.");
    }
}
