import java.util.Arrays;

/** Chapter 8: max and reversed in ArrayTools.java. */
public class CheckArrays {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("array_max", CheckArrays::max),
                L.task("reversed", CheckArrays::reversed));
    }

    static void max() throws Exception {
        L.Fn max = L.code("ArrayTools.java").method("max", "public static int max(int[] numbers)");
        int[][] in = {{3, 9, 2}, {-5, -2, -9}, {7}, {2, 5, 8}, {8, 5, 2}};
        int[] want = {9, -2, 7, 8, 8};
        for (int i = 0; i < in.length; i++) {
            int[] numbers = in[i];
            max.gives(want[i], got -> {
                if (numbers[0] < 0 && L.same(got, 0)) return " Starting the best value at 0 fails when every number is negative: start with the first number.";
                if (numbers[0] == 2 && L.same(got, 5)) return " The last number was never looked at: does the loop visit every position?";
                if (numbers[0] == 3 && L.same(got, 2)) return " That is the smallest number: look at the comparison.";
                return "";
            }, numbers);
        }
        max.refuses(null, "IllegalArgumentException", " Look for an empty array first, before you read numbers[0].", new int[0]);
    }

    static void reversed() throws Exception {
        L.Fn reversed = L.code("ArrayTools.java").method("reversed", "public static int[] reversed(int[] numbers)");
        int[][] in = {{1, 2, 3, 4}, {1, 2, 3}, {5}, {}};
        int[][] want = {{4, 3, 2, 1}, {3, 2, 1}, {5}, {}};
        for (int i = 0; i < in.length; i++) {
            int[] given = in[i].clone();
            Object got = reversed.call(given);
            String call = reversed.text(in[i]);
            if (!Arrays.equals(given, in[i])) {
                throw L.no(call + " changed the array it was given: it is now " + L.show(given) + ". Write the answer into a new array instead.", in[i], given);
            }
            if (got == given && given.length > 0) {
                throw L.no(call + " gave back the very same array. Make a new one with new int[numbers.length], and fill that.");
            }
            if (!L.same(got, want[i])) {
                String more = got instanceof int[] g && Arrays.equals(g, in[i]) && g.length > 1 ? " That is a copy in the old order: the last number belongs in position 0."
                        : got instanceof int[] g && g.length > 1 && Arrays.stream(g).allMatch(n -> n == 0) ? " The new array was never filled: put a number into every position." : "";
                throw L.no(call + " gave " + L.show(got) + ", but it should be " + L.show(want[i]) + "." + more, want[i], got);
            }
        }
    }
}
