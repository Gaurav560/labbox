import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Chapter 16: readTotals in Expenses.java, and the command-line program in Summary.java. */
public class CheckFiles {
    static final String HEAD = "date,category,amount\n";

    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("read_totals", CheckFiles::readTotals),
                L.slowTask("summary_cli", 100, CheckFiles::summary));
    }

    // ---------- readTotals ----------

    static void readTotals() throws Exception {
        L.Fn readTotals = L.code("Expenses.java").method("readTotals", "public static Map<String, Double> readTotals(Path path) throws IOException").seenAs(CheckFiles::inOrder);
        Path dir = Files.createTempDirectory("month");
        // Each file adds one kind of mess, so the message can name it.
        file(readTotals, dir, "food.csv", "2026-03-02,food,120\n2026-03-02,travel,40.50\n2026-03-03,food,80\n", Map.of("food", 200.0, "travel", 40.5),
                "Its rows: food 120, travel 40.50, food 80.");
        file(readTotals, dir, "blank.csv", "2026-03-02,food,120\n\n2026-03-03,food,80\n", Map.of("food", 200.0), "That file has a blank line in the middle: skip it and go on.");
        file(readTotals, dir, "bad.csv", "2026-03-02,food,120\n2026-03-04,food,abc\n2026-03-05,fun,60\n", Map.of("food", 120.0, "fun", 60.0),
                "One amount in that file is abc: skip that row and go on.");
        file(readTotals, dir, "missing.csv", "2026-03-04,travel,\n2026-03-05,fun,60\n", Map.of("fun", 60.0),
                "The first row has no amount after its last comma: skip that row and go on.");
        file(readTotals, dir, "short.csv", "2026-03-04,travel\n2026-03-05,fun,60\n", Map.of("fun", 60.0), "The first row has only two pieces: skip it and go on.");
        file(readTotals, dir, "long.csv", "2026-03-04,travel,40,cash\n2026-03-05,fun,60\n", Map.of("fun", 60.0), "The first row has four pieces, and a good row has exactly three: skip it.");
        file(readTotals, dir, "nocategory.csv", "2026-03-15,,350\n2026-03-05,fun,60\n", Map.of("fun", 60.0), "The first row has no category: skip it.");
        file(readTotals, dir, "decimals.csv", "2026-03-04,fun,0.1\n2026-03-05,fun,0.2\n", Map.of("fun", 0.3),
                "0.1 + 0.2 has a long tail in Java. Round each total to two decimals after the last row is added.");
        file(readTotals, dir, "empty.csv", "", Map.of(), "That file has only the header.");
        readTotals.refuses(null, "NoSuchFileException", " Files.readAllLines(path) throws it by itself, as long as readTotals does not catch it. (A FileReader has an exception of its own.)", dir.resolve("no-such-file.csv"));
    }

    static void file(L.Fn readTotals, Path dir, String name, String rows, Map<String, Double> want, String about) throws IOException {
        Path file = Files.writeString(dir.resolve(name), HEAD + rows);
        try {
            readTotals.gives(inOrder(want), got -> " " + why(got, want, about), file);
        } catch (L.Threw e) {
            Throwable c = e.getCause();
            L.OUT.print(L.trace(c));
            String where = "readTotals stopped with " + L.name(c) + L.learnerLine(c.getStackTrace()) + " on a small test file. ";
            if (L.isA(c, "NoSuchFileException")) throw L.no(where + "Check gave it the file " + name + ". Read the file you are given, path, and no fixed name.");
            if (L.isA(c, "NumberFormatException") && String.valueOf(c.getMessage()).contains("\"amount\"")) throw L.no(where + "The first line is the header, not data: start at the second line.");
            String more = L.isA(c, "ArrayIndexOutOfBoundsException") ? " Look at how many pieces a row has before you read parts[2]."
                    : L.isA(c, "NullPointerException") && String.valueOf(c.getMessage()).contains("Map.get(") ? " get gives null for a category that is not in the map yet. getOrDefault(category, 0.0) gives 0.0 then." : "";
            throw L.no(where + about + more);
        }
    }

    /** Both maps in the messages are A to Z, so they are easy to compare. */
    static Object inOrder(Object map) {
        return map instanceof Map<?, ?> m && m.keySet().stream().allMatch(k -> k instanceof String) ? new TreeMap<>(m) : map;
    }

    static String why(Object got, Map<String, Double> want, String about) {
        if (got instanceof Map<?, ?> m) {
            if (m.containsKey("category")) return "The first line is the header, not data: start at the second line.";
            if (m.containsKey("rent") && !want.containsKey("rent")) return "Those are the totals of expenses.csv. Read the file you are given: path, not a fixed name.";
            if (m.isEmpty() && !want.isEmpty()) return "The map is empty. " + about;
            if (m.containsKey("") && !want.containsKey("")) return "The first row has no category: skip it.";
            if (m.keySet().stream().anyMatch(k -> String.valueOf(k).startsWith("2026-"))) return "The keys are dates. The category is the second piece of a row, parts[1].";
            if (want.equals(Map.of("food", 200.0, "travel", 40.5))) {  // the first file: every row in it is good
                Object food = m.get("food"), travel = m.get("travel");
                if (L.same(food, 2.0)) return "That is how many rows there are. Add up the amounts.";
                if (L.same(food, 80.0)) return about + " Only the last food row is in the total. put replaces what is there, and merge with Double::sum adds to it. (Or does the loop start one line too late?)";
                if (L.same(food, 120.0)) return about + " Only the first food row is in the total. Does the loop go on to the last line of the file?";
                if (travel == null) return about + " 40.50 is a good amount too: Double.parseDouble reads it, and Integer.parseInt does not.";
                if (L.same(travel, 40.0) || L.same(travel, 41.0)) return "The 50 paise are gone. Two decimals stay when you take the total times 100, then Math.round, and divide by 100.0 (not by 100).";
            }
            if (want.containsKey("fun") && !m.containsKey("fun")) return about + " The good row after it is missing in your map: the try belongs inside the loop, around one row, and after a bad row the loop goes on.";
        }
        if (got == null) return "null is no map at all: give the map back with return, at the end.";
        return about;
    }

    // ---------- Summary ----------

    static final String MONTH = HEAD + "2026-03-01,rent,18000\n2026-03-02,food,120\n2026-03-03,shopping,799\n2026-03-03,food,abc\n2026-03-04,travel,60\n2026-03-05,food,80.5\n2026-03-06,fun,350\n";

    static void summary() throws Exception {
        L.Code code = L.code("Summary.java");
        String main = L.mainClass(code);
        Path dir = Files.createTempDirectory("summary");
        Path classes = L.write(code, dir.resolve("out"));
        Files.writeString(dir.resolve("march.csv"), MONTH);
        boolean usesTotals = code.bytes.containsKey("Expenses");

        lines(run(classes, main, dir, "march.csv", "--top", "2"), "--top 2", List.of("rent: 18000.00", "shopping: 799.00"), usesTotals ? dir.resolve("march.csv") : null);
        lines(run(classes, main, dir, "march.csv"), "no --top (the default is 3)", List.of("rent: 18000.00", "shopping: 799.00", "fun: 350.00"), usesTotals ? dir.resolve("march.csv") : null);
        lines(run(classes, main, dir, "march.csv", "--top", "4"), "--top 4", List.of("rent: 18000.00", "shopping: 799.00", "fun: 350.00", "food: 200.50"), usesTotals ? dir.resolve("march.csv") : null);
        lines(run(classes, main, dir, "march.csv", "--top", "9"), "--top 9, which is more than the 5 categories there are",
                List.of("rent: 18000.00", "shopping: 799.00", "fun: 350.00", "food: 200.50", "travel: 60.00"), usesTotals ? dir.resolve("march.csv") : null);

        L.Ran r = run(classes, main, dir, "nowhere.csv");
        String want = "File not found: nowhere.csv";
        if (has(r.err(), want) && has(r.err(), "\tat ")) {
            throw L.no("for a file that is not there, Summary prints the right sentence, and a stack trace after it. The person who made a typo wants only the sentence: take printStackTrace() out.", new L.Text(want), new L.Text(first(r.err())));
        }
        if (has(r.err(), "\tat ") || has(r.err(), "Exception in thread")) {
            throw L.no("for a file that is not there, Summary ends with a stack trace. Catch the NoSuchFileException, and print one sentence to System.err instead.", new L.Text(want), new L.Text(first(r.err())));
        }
        if (!has(r.err(), want)) {
            if (has(r.out(), want)) throw L.no("the sentence \"" + want + "\" went to System.out. Problems go to System.err, so that they stay on the screen when the output is saved to a file.");
            throw L.no("for a file that is not there, System.err should say \"" + want + "\".", new L.Text(want), new L.Text(r.err().strip().isEmpty() ? r.out().strip() : r.err().strip()));
        }
        if (!r.out().isBlank()) throw L.no("for a file that is not there, Summary also printed to System.out. It should say only the one sentence, to System.err.", new L.Text(""), new L.Text(r.out().strip()));
        if (r.code() != 1) {
            throw L.no("the sentence for a missing file is right, but the exit code is " + r.code() + ". It should be 1: System.exit(1), after the println.", 1, r.code());
        }
    }

    static L.Ran run(Path classes, String main, Path dir, String... args) throws Exception {
        List<String> command = new ArrayList<>(List.of(L.javaBin("java"), "-XX:TieredStopAtLevel=1", "-XX:+UseSerialGC", "-cp", classes.toString(), main));
        command.addAll(List.of(args));
        L.Ran r = L.start(dir, 15, command);
        L.OUT.println("$ java -cp out " + main + " " + String.join(" ", args));
        L.echo(r.out());
        L.echo(r.err());
        if (r.late()) throw L.no("java -cp out " + main + " " + String.join(" ", args) + " did not stop: after 15 seconds it was still running. Is there a loop whose condition never becomes false?");
        return r;
    }

    static final List<String> ALL = List.of("rent: 18000.00", "shopping: 799.00", "fun: 350.00", "food: 200.50", "travel: 60.00");

    /** false when --top is compared with ==, which asks whether two texts are the same object. */
    static boolean comparesWithEquals() {
        try {
            return !Files.readString(L.folder.resolve("Summary.java")).matches("(?s).*([=!]=\\s*\"--top\"|\"--top\"\\s*[=!]=).*");
        } catch (IOException e) {
            return true;
        }
    }

    /** totals: the file whose readTotals Summary uses, or null when it adds up by itself. */
    static void lines(L.Ran r, String how, List<String> want, Path totals) {
        List<String> got = r.out().strip().isEmpty() ? List.of() : r.out().strip().lines().map(String::stripTrailing).toList();
        L.Text right = new L.Text(String.join("\n", want)), was = new L.Text(String.join("\n", got));
        if (r.err().contains("Exception in thread")) {
            String e = r.err().lines().filter(l -> l.startsWith("Exception in thread")).findFirst().orElse("").replace("Exception in thread \"main\" ", "").replaceFirst("^([a-z]+\\.)+", "");
            String line = r.err().lines().map(String::strip).filter(l -> l.startsWith("at Summary") || l.startsWith("at Expenses")).findFirst().map(l -> " " + l.replaceAll("^.*(\\(.*\\))$", "$1")).orElse("");
            String more = how.startsWith("no --top") && e.contains("IndexOutOfBounds") ? " Look at args.length before you read args[1] and args[2]."
                    : how.startsWith("--top 9") && e.contains("IndexOutOfBounds") ? " When there are fewer categories than N, print them all."
                    : e.contains("NumberFormatException") && e.contains("\"--top\"") ? " args[1] is the word --top. The number stands behind it, in args[2]." : "";
            throw L.no("with " + how + ", Summary stopped with " + e + line + "." + more, right, was);
        }
        if (got.equals(want)) {
            if (r.code() == 0) return;
            throw L.no("with " + how + ", the lines are right, but the program ends with exit code " + r.code() + ". 0 means that all went well, and anything else means failure: System.exit(1) belongs only to the file that is not there.", 0, r.code());
        }
        String why = got.isEmpty() && r.err().contains("File not found") ? "It says that a file is not there, but march.csv is. Does it read the file that was typed, args[0], and not a fixed name?"
                : got.isEmpty() ? "Summary printed nothing." + (r.err().isBlank() ? "" : " (Something went to System.err: see Output.)")
                : got.size() == 1 && got.get(0).startsWith("{") ? "That is the whole map, the way Java prints it. Sort its names by their totals, and print one line for each."
                : got.size() == 1 && want.stream().allMatch(got.get(0)::contains) ? "Everything stands on one line. println ends a line, and so does %n in a pattern."
                : how.startsWith("--top 2") && got.size() == 3 && got.subList(0, 2).equals(want) ? "It printed three, the default: the number behind --top is not used." + (comparesWithEquals() ? "" : " == asks whether two texts are one and the same object. To compare what they say, write equals.")
                : how.startsWith("no --top") && got.size() > 3 && got.subList(0, 3).equals(want) ? "It printed " + got.size() + " lines, and without --top there should be 3."
                : got.size() == want.size() && ALL.containsAll(got) && !sorted(got).equals(sorted(want)) ? "Each line is written right, but these are not the biggest totals. Sort by the total, with the biggest first."
                : got.size() == want.size() && java.util.stream.IntStream.range(0, want.size()).allMatch(i -> got.get(i).endsWith(want.get(i))) ? "There is something in front of each category. Print the category, a colon, a space and the amount, and nothing else."
                : got.size() == want.size() && sorted(got).equals(sorted(want)) ? "The lines are right, but not their order: the biggest total comes first."
                : got.get(0).startsWith("travel") ? "It begins with the smallest total. The biggest one comes first."
                : got.size() > want.size() && got.subList(0, want.size()).equals(want) ? "It printed more lines than it should."
                : got.containsAll(want) ? "Print only the categories, one per line, and nothing else. (A println that is still in readTotals shows up here too.)"
                : got.stream().map(CheckFiles::bare).toList().equals(want.stream().map(CheckFiles::bare).toList()) ? "The numbers are right. Compare how each line is written: category, colon, one space, and two decimals (%.2f)."
                : "Compare the lines.";
        if (totals != null && !totalsRight(totals)) why += " (Its totals come from readTotals, and those are not right yet: finish the first task first.)";
        throw L.no("with " + how + ", Summary should print the " + want.size() + " biggest categories. " + why, right, was);
    }

    /** A line without spaces, signs and trailing zeros: "rent = 18000.0" and "rent: 18000.00" say the same. */
    static String bare(String line) {
        String s = line.toLowerCase().replaceAll("[^a-z0-9.]", "");
        return s.contains(".") ? s.replaceAll("0+$", "").replaceAll("\\.$", "") : s;
    }

    static List<String> sorted(List<String> l) {
        return l.stream().sorted().toList();
    }

    static boolean totalsRight(Path march) {
        try {
            Object got = L.code("Expenses.java").method("readTotals", "").call(march);
            return L.same(got, Map.of("rent", 18000.0, "shopping", 799.0, "fun", 350.0, "food", 200.5, "travel", 60.0));
        } catch (Exception e) {
            return false;
        }
    }

    static boolean has(String text, String part) {
        return text.contains(part);
    }

    static String first(String text) {
        return text.strip().lines().limit(3).reduce((a, b) -> a + "\n" + b).orElse("");
    }
}
