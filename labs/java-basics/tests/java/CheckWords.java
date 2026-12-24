/** Chapter 7: countWords and cleanName in Words.java. */
public class CheckWords {
    static final String RUNS = "split(\"\\\\s+\")";

    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("count_words", CheckWords::countWords),
                L.task("clean_name", CheckWords::cleanName));
    }

    static void countWords() throws Exception {
        L.Fn countWords = L.code("Words.java").method("countWords", "public static int countWords(String text)");
        String[] in = {"Java is fun", "  lots   of   spaces  ", "", "   ", "hello, world", "tab\tand\nnew line"};
        int[] want = {3, 3, 0, 0, 2, 4};
        for (int i = 0; i < in.length; i++) {
            String text = in[i];
            int right = want[i];
            countWords.gives(right, got -> {
                int n = got instanceof Number x ? x.intValue() : right;
                if (right == 0) return " A text without words splits into one empty piece, and that is not a word: look for an empty text first, after strip().";
                if (text.startsWith(" ") && n == right + 1) return " The spaces at the front leave an empty piece: strip() the text before you split it.";
                if (n > right) return " Several spaces in a row leave empty pieces: cut at whole runs of them with " + RUNS + ".";
                if (text.contains("\t") && n < right) return " Tabs and new lines separate words too: cut with " + RUNS + ".";
                return "";
            }, text);
        }
        L.note = sameObject("countWords");
    }

    /** strip() hands out Java's own shared empty text, so == happens to work here. The lesson warns against exactly that. */
    static String sameObject(String method) throws Exception {
        return L.body(L.source("Words.java"), method).matches("(?s).*([=!]=\\s*\"\"|\"\"\\s*[=!]=).*")
                ? "One tip: you compare a text with ==. Here it works by luck, because strip() gives back Java's own empty text. isEmpty() or equals(...) always works." : "";
    }

    static void cleanName() throws Exception {
        L.Fn cleanName = L.code("Words.java").method("cleanName", "public static String cleanName(String raw)");
        String[] in = {"  riya   SHARMA ", "ARJUN", "   ", "meera\tnair", "a b", "dev kumar  singh"};
        String[] want = {"Riya Sharma", "Arjun", "", "Meera Nair", "A B", "Dev Kumar Singh"};
        for (int i = 0; i < in.length; i++) {
            String raw = in[i];
            String right = want[i];
            cleanName.gives(right, got -> {
                if (!(got instanceof String s) || s.isEmpty()) return "";
                if (s.equals(right + " ")) return " One space is left at the end: String.join puts spaces only between the words.";
                if (s.equalsIgnoreCase(right)) return " The spaces are right. Look at the capital and small letters.";
                if (raw.contains("\t") && s.contains("\t")) return " A tab separates words too: cut with " + RUNS + ".";
                if (s.replaceAll("\\s+", "").equals(right.replace(" ", ""))) return " The letters are right. Look at the spaces: one between two words, none at the ends.";
                return "";
            }, raw);
        }
        L.note = sameObject("cleanName");
    }
}
