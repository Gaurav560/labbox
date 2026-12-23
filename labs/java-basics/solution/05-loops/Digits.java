// Chapter 5: do...while looks at its condition after the lap, so the body runs at least once.
public class Digits {
    public static void main(String[] args) {
        int number = 2026;
        int digits = 0;

        do {
            number = number / 10;
            digits++;
        } while (number > 0);

        System.out.println("Digits: " + digits);
    }
}
