import java.util.Map;

/** Shared by every chapter's check: one @@RESULT line per task, in the LabBox voice (Content standard). */
public class T {
    static final Map<String, String> PASS = Map.ofEntries(
        Map.entry("hello_shelf", "Shelf said its first words: two lines, one after the other. That is your first working Java program."),
        Map.entry("fix_first_errors", "Two compile errors read and fixed. Java checks the whole file before it runs a single line, and its messages name the line and show the spot where it got stuck."),
        Map.entry("greet", "Your first Java method works: typed input, typed output, and a String built from pieces."),
        Map.entry("longest_word", "Nice: split into words, then keep the longest length you have seen. A pattern you will use again and again."),
        Map.entry("percent", "Right, including 0 out of 0. Making the number a double before dividing avoids Java's integer division trap."),
        Map.entry("format_rupees", "Spot on: the paise always have two digits, so 5 paise shows as 0.05. (Two short ways: %d.%02d with whole numbers, or %.2f with paise / 100.0, a double that is only used for showing.)"),
        Map.entry("grade", "All the edges are right: 80, 79, 40, 39 and the invalid marks."),
        Map.entry("leap_year", "Correct for 1900 and 2000 too: three rules, and every year gets the right answer."),
        Map.entry("sum_to", "Correct, and 0 for 0 and for negative numbers too: the total starts at 0, and a loop that never runs leaves it there."),
        Map.entry("count_vowels", "Nice: one character at a time, and upper and lower case treated the same."),
        Map.entry("fix_total_fines", "Found it: the loop started at position 1 and skipped the first fine. Off-by-one bugs are everywhere, and now you can catch one."),
        Map.entry("fix_can_borrow", "Fixed: at the limit there is no room left. Boundaries (> or >=) are where bugs love to hide; printing the values made it visible."),
        Map.entry("count_words", "Correct even with tabs, new lines and an empty text."),
        Map.entry("clean_name", "Tidy: no spaces around it, single spaces inside, and every word capitalised."),
        Map.entry("array_max", "Right, and an empty array gets a clear exception instead of a wrong answer."),
        Map.entry("reversed", "A new array, and the caller's array left exactly as it was. Good habit."),
        Map.entry("bank_account", "Your account protects itself: bad amounts are refused and the balance can only change through its methods. That is encapsulation."),
        Map.entry("point_distance", "Correct: a record keeps x and y, and your method uses them."),
        Map.entry("areas", "One promise, and two classes that keep it: each shape answers area() in its own way."),
        Map.entry("total_area", "One method for every Shape, including shapes nobody has written yet. That is the power of an interface."),
        Map.entry("top_n", "Biggest first, and the caller's list left exactly as it was."),
        Map.entry("word_counts", "Correct counts, whatever the capitals. Counting with a map is a pattern you will meet everywhere."),
        Map.entry("visitors", "A class of your own that knows the whole day: who is inside, in the order in which they came, and everybody who was here, once each. You decided what it remembers, and in what."),
        Map.entry("loan_record", "Your Loan refuses nonsense the moment it is made, for its whole life. And lastOr is one method for a list of anything, with every use checked by Java."),
        Map.entry("genre_enum", "Typed text becomes a real Genre, or a loud refusal. A typo can no longer hide in Shelf's data."),
        Map.entry("parse_age", "Clear, checked exceptions with the original cause kept inside. Callers know exactly what went wrong."),
        Map.entry("safe_sum", "Robust: good values added, bad ones reported, nothing crashes."),
        Map.entry("passing", "Only the passing marks, in their old order: the stream reads almost like the sentence it implements."),
        Map.entry("sort_by_length", "Shortest first and ties alphabetical: two rules, one after the other."),
        Map.entry("loans_per_title", "Counted into a sorted map: one entry per title, and the titles come out A to Z for free."),
        Map.entry("most_borrowed", "Ranked: most loans first, ties A to Z, and only the top n. That is how every chart and leaderboard is made."),
        Map.entry("read_totals", "You read a messy real file without crashing, and a missing file comes back as a proper exception."),
        Map.entry("summary_cli", "A real command-line program: clean output, a friendly message and exit code 1 when the file is missing."),
        Map.entry("package_catalog", "Catalog has a proper address now: package shelf.catalog in shelf/catalog/, and Maven builds the project."),
        Map.entry("runnable_jar", "java -jar target/shelf.jar starts Shelf by itself: the manifest knows the main class."),
        Map.entry("test_late_fee", "Your tests pass on the real lateFee and caught all three planted bugs. That is what good tests do."),
        Map.entry("fix_renewal", "Red to green: the test told you exactly what was wrong, and now it guards that rule for good."),
        Map.entry("fix_book", "Fixed one of Java's most famous bugs: equal objects now have equal hash codes, so HashSet and HashMap work."),
        Map.entry("monthly_report", "A complete report from messy data, with the right line numbers. That was the last task of Java from zero: well done.")
    );

    static void pass(String task, String note) {
        emit(task, true, PASS.getOrDefault(task, "ok") + (note.isEmpty() ? "" : " " + note), null, null);
    }

    static void fail(String task, String message) {
        emit(task, false, "Not yet: " + message, null, null);
    }

    static void fail(String task, String message, Object expected, Object actual) {
        emit(task, false, "Not yet: " + message, L.show(expected), L.show(actual));
    }

    static void emit(String task, boolean passed, String message, String expected, String actual) {
        String extra = expected == null ? "" : ", \"expected\": \"" + esc(expected) + "\", \"actual\": \"" + esc(actual) + "\"";
        L.OUT.println("@@RESULT {\"task\": \"" + esc(task) + "\", \"passed\": " + passed + ", \"message\": \"" + esc(message) + "\"" + extra + "}");
        L.OUT.flush();
    }

    static String esc(String s) {
        StringBuilder b = new StringBuilder();
        for (char c : String.valueOf(s).toCharArray()) {
            switch (c) {
                case '"' -> b.append("\\\"");
                case '\\' -> b.append("\\\\");
                case '\n' -> b.append("\\n");
                case '\r' -> b.append("\\r");
                case '\t' -> b.append("\\t");
                default -> {
                    if (c < 0x20) b.append(String.format("\\u%04x", (int) c));
                    else b.append(c);
                }
            }
        }
        return b.toString();
    }
}
