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
                if (g.replace("\"", "").equals(want)) return " The quotes in the lesson only show that it is a text: they do not belong in the answer.";
                if (g.contains("\n") && g.strip().equals(want)) return " There is a new line in it: take the \\n out.";
                if (g.contains("name") && !name.contains("name")) return " The word name is inside the quotes, so Java shows the word itself. Close the quotes in front of it, and join it with +.";
                if (g.replaceAll("[^A-Za-z]", "").equals(want.replaceAll("[^A-Za-z]", ""))) return " The words are right: look at the comma, the space and the exclamation mark.";
                if (g.matches("Hello, \\w+!")) return " That greets somebody else. The name that comes in is in the parameter, name.";
                return " First comes Hello, then a comma, a space, the name and the exclamation mark.";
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
            int right = want[i];
            longestWord.gives(right, got -> {
                int n = got instanceof Number x ? x.intValue() : -1;
                if (title.isEmpty()) return " A title without words has no longest word, so the answer is 0. (With which number does your best start?)";
                if (n == title.length()) return " That is the length of the whole title: measure each word, w.length().";
                if (words.length > 1 && n == title.replace(" ", "").length()) return " Those are all the lengths added up: keep only the biggest one.";
                if (title.startsWith("quick") && n == 3) return " That is the shortest word: turn the comparison round.";
                if (title.startsWith("quick") && n == 1) return " Those pieces are single letters: split the title at its spaces, with split(\" \").";
                if (n == words[0].length()) {  // the first word, or the number of words, or a loop that stops too early
                    Object two = longestWord.ask("a bbb cc dd");
                    if (L.same(two, 4)) return " That is the number of words. Measure each of them, w.length(), and keep the biggest.";
                    if (L.same(two, 1)) return " That is the first word: is there a return inside the loop?";
                    return " The loop does not get as far as the longest word. Does it go on to the last one?";
                }
                if (L.same(got, words[words.length - 1].length())) return " That is the last word: keep a length only when it is longer than the best so far.";
                if (L.same(got, Integer.MAX_VALUE)) return " Start the best length at 0: every word is longer than that.";
                if (n == 0 && words.length == 1) return " The only word is the last one too, and the loop never looks at it: positions go from 0 to the length minus 1.";
                if (n == 0) return " The best length never grew: keep the length of each word that is longer than the best so far.";
                if (n > right) return " No word here is that long. With which number does your best start? Every word has to be able to beat it: 0.";
                return " Look at every word, and keep the biggest length.";
            }, title);
        }
    }
}
