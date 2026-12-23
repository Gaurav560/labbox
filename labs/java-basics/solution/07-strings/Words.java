// Chapter 7: strings.
public class Words {
    public static int countWords(String text) {
        String t = text.strip();
        if (t.isEmpty()) {
            return 0;
        }
        return t.split("\\s+").length;
    }

    public static String cleanName(String raw) {
        String t = raw.strip();
        if (t.isEmpty()) {
            return "";
        }
        String[] parts = t.split("\\s+");
        for (int i = 0; i < parts.length; i++) {
            parts[i] = parts[i].substring(0, 1).toUpperCase() + parts[i].substring(1).toLowerCase();
        }
        return String.join(" ", parts);
    }

    public static void main(String[] args) {
        System.out.println(countWords("Java is fun"));
        System.out.println(countWords("  lots   of   spaces  "));
        System.out.println("[" + cleanName("  riya   SHARMA ") + "]");
    }
}
