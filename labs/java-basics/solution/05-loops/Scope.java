// Chapter 5: a variable lives inside the braces it was made in. This file does not compile, on purpose.
public class Scope {
    public static void main(String[] args) {
        int[] returned = {12, 9, 15};

        for (int count : returned) {
            int total = 0;
            total = total + count;
        }

        System.out.println(total);
    }
}
