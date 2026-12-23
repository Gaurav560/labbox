/** Chapter 5: sumTo and countVowels in Loops.java. */
public class CheckLoops {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("sum_to", CheckLoops::sumTo),
                L.task("count_vowels", CheckLoops::countVowels));
    }

    static void sumTo() throws Exception {
        L.Fn sumTo = L.code("Loops.java").method("sumTo", "public static int sumTo(int n)");
        int[][] cases = {{5, 15}, {1, 1}, {0, 0}, {-3, 0}, {100, 5050}};
        for (int[] c : cases) {
            sumTo.gives(c[1], got -> {
                if (L.same(got, c[1] - c[0]) && c[0] > 1) return " The last number, " + c[0] + ", is missing from the sum: look at the condition of the loop.";
                if (L.same(got, c[0]) && c[0] > 1) return " Only the last number is left: add each number to the total instead of replacing it.";
                if (L.same(got, 1) && c[0] > 1) return " The loop stopped after its first lap: is there a return inside it?";
                return "";
            }, c[0]);
        }
    }

    static void countVowels() throws Exception {
        L.Fn countVowels = L.code("Loops.java").method("countVowels", "public static int countVowels(String text)");
        String[] in = {"Hello World", "AEIOU", "rhythm", "", "Java is fun"};
        int[] want = {3, 5, 0, 0, 4};
        for (int i = 0; i < in.length; i++) {
            String text = in[i];
            countVowels.gives(want[i], got -> text.equals("AEIOU") && L.same(got, 0) ? " Capital vowels count too: turn each character into a small letter first." : "", text);
        }
    }
}
