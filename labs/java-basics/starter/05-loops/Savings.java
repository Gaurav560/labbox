// Chapter 5: the library saves 300 rupees a month. When is there enough for a shelf of 1000? Nobody knows the laps before.
public class Savings {
    public static void main(String[] args) {
        int saved = 0;
        int months = 0;

        while (saved < 1000) {
            saved = saved + 300;
            months++;
        }

        System.out.println("After " + months + " months: " + saved + " rupees.");
    }
}
