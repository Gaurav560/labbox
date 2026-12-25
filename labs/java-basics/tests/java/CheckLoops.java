/** Chapter 5: sumTo and countVowels in Loops.java. */
public class CheckLoops {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("sum_to", CheckLoops::sumTo),
                L.task("count_vowels", CheckLoops::countVowels));
    }

    static void sumTo() throws Exception {
        L.Fn sumTo = L.code("Loops.java").method("sumTo", "public static int sumTo(int n)");
        int[][] cases = {{5, 15}, {4, 10}, {1, 1}, {0, 0}, {-3, 0}, {100, 5050}};
        for (int[] c : cases) {
            int n = c[0], want = c[1];
            sumTo.gives(want, got -> {
                if (!(got instanceof Number x)) return "";
                long g = x.longValue();
                if (n <= 0) return " For 0 and for a negative number there is nothing to add: the answer is 0.";
                if (n == 1) return "";
                if (g == want - n) return " The last number, " + n + ", is missing from the sum: look at the condition of the loop.";
                if (g == n) return " That is only the last number, or the number of laps. On every lap, i has to be added to what total already holds.";
                if (g == 1) return " The loop stopped after its first lap: is there a return inside it?";
                if (g == (long) n * n) return " On every lap n was added. Add i, the number of the lap.";
                if (g == n + 1) return " Is there a semicolon right behind the brackets of the for? Then the lines in the braces run only once, after the loop.";
                if (g == want + 1) return " That is one too many: with which number does the total start?";
                if (n == 5 && g == 120) return " The numbers were multiplied. A sum needs a +.";
                if (g < 0) return " A negative number out of positive ones: the loop counted down until the int was full. Does i go up after every lap?";
                return "";
            }, n);
        }
    }

    static void countVowels() throws Exception {
        L.Fn countVowels = L.code("Loops.java").method("countVowels", "public static int countVowels(String text)");
        String[] in = {"Hello World", "AEIOU", "rhythm", "", "Java is fun"};
        int[] want = {3, 5, 0, 0, 4};
        for (int i = 0; i < in.length; i++) {
            String text = in[i];
            int right = want[i];
            countVowels.gives(right, got -> got instanceof Number g ? why(countVowels, text, right, g.intValue()) : "", text);
        }
    }

    /** What went wrong with this text, as far as the number says it. */
    static String why(L.Fn countVowels, String text, int right, int got) {
        if (got < 0) return " A count is never negative. indexOf gives a position, or -1 when the character is not there: ask whether it is 0 or more, and then add 1.";
        if (text.equals("AEIOU") && got == 0) return " Capital vowels count too: turn each character into a small letter first, and keep what toLowerCase gives back.";
        if (text.equals("rhythm")) return " The vowels are a, e, i, o and u. The y is none of them.";
        if (text.equals("Hello World")) {
            if (got == text.length()) return " That is the number of all characters. Add 1 only when the character is a vowel.";
            if (got == text.length() - right && L.same(countVowels.call("xyz"), 3)) return " Those are all the characters that are no vowels: the question is the wrong way round.";
            if (got == 1) return " Only the first vowel was counted. Does something end the loop there, a return or a break?";
            if (got == 2) return " Every vowel counts each time it comes: there are two of the letter o.";
            if (got == right + 1) return " That is one too many: with which number does the count start?";
            if (got == 0 && L.same(countVowels.call("ax"), 1) && L.same(countVowels.call("xa"), 0)) return " Only the beginning of the text is looked at. Is there a return inside the loop?";
            if (got == 0 && uses("&&")) return " No character is an a and an e at the same time. Join the questions with ||, that means or.";
            if (got == 0 && uses("(List|Set)\\.of\\(\\s*\"|asList\\(\\s*\"")) return " The list holds texts, in double quotes, and a char is never equal to a text. Put chars into it, in single quotes.";
            if (got == 0) return "";
        }
        String lost = "";
        for (char vowel : "aeiou".toCharArray()) {
            if (L.same(countVowels.call("x" + vowel + "x"), 0)) lost += (lost.isEmpty() ? "" : ", ") + vowel;
        }
        if (lost.equals("a")) return " The a is not counted. Its position in \"aeiou\" is 0, and 0 is a position too: only -1 means that a character is not there.";
        if (!lost.isEmpty() && lost.length() < 13) return " Not counted: " + lost + ".";
        return lost.isEmpty() && got < right ? " The first or the last character is never looked at. Positions go from 0 to the length minus 1." : "";
    }

    static boolean uses(String pattern) {
        try {
            return Slips.has(L.body(L.source("Loops.java"), "countVowels"), pattern);
        } catch (java.io.IOException e) {
            return false;
        }
    }
}
