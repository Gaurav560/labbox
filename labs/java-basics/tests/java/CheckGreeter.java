/** Chapter 2: greet and longestWord in Greeter.java. */
public class CheckGreeter {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("greet", CheckGreeter::greet),
                L.task("longest_word", CheckGreeter::longestWord));
    }

    static void greet() throws Exception {
        L.Fn greet = L.code("Greeter.java").method("greet", "static String greet(String name)");
        for (String name : new String[] {"Asha", "Kabir", "World", ""}) {
            String want = "Hello, " + name + "!";
            greet.gives(want, got -> {
                if (got == null) return " It still returns null: return the greeting instead.";
                String g = String.valueOf(got);
                if (g.equalsIgnoreCase(want)) return " Only capital letters differ.";
                if (g.contains("name") && !name.contains("name")) return " The word name stands inside the quotes, so Java shows the word itself. Close the quotes in front of it, and join it with +.";
                if (g.replaceAll("[^A-Za-z]", "").equals(want.replaceAll("[^A-Za-z]", ""))) return " The words are right: look at the comma, the space and the exclamation mark.";
                return "";
            }, name);
        }
    }

    static void longestWord() throws Exception {
        L.Fn longestWord = L.code("Greeter.java").method("longestWord", "static int longestWord(String sentence)");
        String[] in = {"quick red elephants run home", "the quick brown fox", "hello", "The Hobbit returns", "a bb ccc dd", "Java is fun", ""};
        int[] want = {9, 5, 5, 7, 3, 4, 0};
        for (int i = 0; i < in.length; i++) {
            String title = in[i];
            String[] words = title.split(" ");
            longestWord.gives(want[i], got -> {
                if (L.same(got, title.length())) return " That is the length of the whole title: measure each word, w.length().";
                if (title.startsWith("quick") && L.same(got, 3)) return " That is the shortest word: turn the comparison round.";
                if (L.same(got, words[0].length())) return " That is the first word: is there a return inside the loop?";
                if (L.same(got, words[words.length - 1].length())) return " That is the last word: keep a length only when it is longer than the best so far.";
                if (L.same(got, Integer.MAX_VALUE)) return " Start the best length at 0: every word is longer than that.";
                if (L.same(got, 0)) return " The best length never grew: keep the length of each word that is longer than the best so far.";
                return "";
            }, title);
        }
    }
}
