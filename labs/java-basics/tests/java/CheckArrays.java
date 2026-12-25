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
                if (!(got instanceof Integer g)) return "";
                if (numbers[0] < 0 && g == 0) return " Starting the best value at 0 fails when every number is negative: start with the first number.";
                if (numbers[0] < 0 && g > -2) return " " + g + " is not one of the numbers. Start the best value with the first one of them, numbers[0].";
                if (numbers[0] < 0 && g == -9) return " Of two negative numbers the one nearer to 0 is bigger: -2 is more than -9.";
                if (numbers[0] == 2 && g == 5) return " The last number was never looked at: does the loop visit every position?";
                if (numbers[0] == 3 && L.same(max.ask(new int[] {6, 9, 2, 7}), 9)) return "";
                Object more = numbers[0] == 3 ? max.ask(new int[] {6, 9, 2, 7}) : null;  // four different numbers tell the slips apart
                if (L.same(more, 6)) return " That is only the first number. Is a bigger one stored, and does the loop go on after the first lap?";
                if (L.same(more, 7)) return " That is only the last number: keep a number only when it is bigger than the best so far.";
                if (L.same(more, 2)) return " That is the smallest number: look at the comparison.";
                if (L.same(more, 4)) return " That is how many numbers there are, not the biggest of them.";
                if (L.same(more, 1)) return " That is the position of the biggest number, and not the number itself.";
                if (L.same(more, 24)) return " Those are all of them added up: keep only the biggest one.";
                return "";
            }, numbers);
        }
        int[] given = {3, 9, 2};
        max.call(given);
        if (given[0] != 3 || given[1] != 9) L.note = "One tip: your method sorted the caller's own array. A copy, numbers.clone(), leaves it as it was.";
        max.refuses(null, "IllegalArgumentException", " Look for an empty array first, before you read numbers[0].", new int[0]);
    }

    static void reversed() throws Exception {
        L.Fn reversed = L.code("ArrayTools.java").method("reversed", "public static int[] reversed(int[] numbers)");
        int[][] in = {{1, 2, 3, 4}, {1, 2, 3}, {3, 1, 2}, {5}, {}};
        int[][] want = {{4, 3, 2, 1}, {3, 2, 1}, {2, 1, 3}, {5}, {}};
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
                String more = got instanceof int[] g ? why(g, in[i], want[i]) : got == null && in[i].length == 0 ? " An empty array is an array too, and null is not: new int[0]." : "";
                throw L.no(call + " gave " + L.show(got) + ", but it should be " + L.show(want[i]) + "." + more, want[i], got);
            }
        }
    }

    static String why(int[] got, int[] given, int[] want) {
        if (got.length != want.length) return " The new array has " + got.length + " places, and it needs as many as the old one: new int[numbers.length].";
        if (got.length < 2) return "";
        if (Arrays.equals(got, given)) return " That is a copy in the old order: the last number belongs in position 0." + (Slips.has(Slips.text("ArrayTools.java"), "\\bclone\\(|copyOf\\(") ? " (If you swap pairs, stop in the middle: going on swaps them back.)" : "");
        if (Arrays.stream(got).allMatch(n -> n == 0)) return " The new array was never filled: put a number into every position.";
        if (got[got.length - 1] == 0) return " The last places were never filled. Does the loop visit every number, down to position 0?";
        if (given[0] == 3) return " These were sorted. Reversed means the same numbers from the back to the front.";
        if (Arrays.stream(got).distinct().count() < got.length) return " A number was overwritten before it was read. Keep it in a variable first, or fill a new array.";
        return " Position 0 gets the last number, position 1 the one before it, and so on.";
    }
}
