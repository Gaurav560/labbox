import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Supplier;

/** Chapter 19: the inherited Book, and the monthly report. */
public class CheckCapstone {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("fix_book", CheckCapstone::fixBook),
                L.task("monthly_report", CheckCapstone::monthlyReport));
    }

    // ---------- Book ----------

    static final String ISBN = "978-0134685991";

    static void fixBook() throws Exception {
        L.Code code = L.code("Book.java");
        Object a = code.make("Book", ISBN, "Effective Java"), b = code.make("Book", ISBN, "Effective Java");
        Object newer = code.make("Book", ISBN, "Effective Java, third edition"), other = code.make("Book", "978-0261102217", "Effective Java");
        if (!equal(a, b) || !equal(a, newer)) {
            throw L.no("two books with the same ISBN are no longer equal. equals was right as it was: it compares the ISBNs and nothing else. Put it back, and add only what is missing.", true, false);
        }
        if (equal(a, other)) throw L.no("two books with different ISBNs are equal now. equals was right as it was: it compares the ISBNs. Put it back, and add only what is missing.", false, true);
        String almost = Arrays.stream(a.getClass().getDeclaredMethods()).map(m -> m.getName()).filter(n -> n.equalsIgnoreCase("hashCode") && !n.equals("hashCode")).findFirst()
                .map(n -> " Your method is called " + n + ", and nobody calls that. The name is hashCode, with a capital C.").orElse(
                        Arrays.stream(a.getClass().getDeclaredMethods()).filter(m -> m.getName().equals("hashCode")).findFirst()
                                .map(m -> m.getParameterCount() > 0 ? " Your hashCode wants something in its brackets, so it is another method, and nobody calls it. hashCode() takes nothing."
                                        : " Your hashCode gives two equal books two different numbers. Build it from the ISBN alone, the field that equals compares.").orElse(""));
        int size = guarded("shelf.add(book)", () -> inSet(a, b));
        if (size != 1) {
            throw L.no("two equal books in a HashSet gave a set of " + size + ". A HashSet asks each book for its hashCode first: equal books need the same number." + almost, 1, size);
        }
        size = guarded("shelf.add(book)", () -> inSet(a, newer));
        if (size != 1) {
            throw L.no("two books with one ISBN but slightly different titles are equal, and a HashSet still keeps both. The hash code may use only the field that equals compares: the ISBN, not the title.", 1, size);
        }
        String who = guarded("loans.get(book)", () -> {
            Map<Object, String> loans = new HashMap<>();
            loans.put(a, "Riya");
            return loans.get(b);
        });
        if (!"Riya".equals(who)) throw L.no("a HashMap could not find a book by an equal one. hashCode must give the same number every time, built from the ISBN alone.", "Riya", who);
        Set<Integer> codes = new HashSet<>();
        for (int i = 0; i < 20; i++) {
            Object book = code.make("Book", "978-" + (i * 7919 + 1000), "Book " + i);
            codes.add(guarded("book.hashCode()", book::hashCode));
        }
        if (codes.size() == 1) L.note = "One tip: your hash code is the same for every book. That is allowed, but it sends every book to one bay, and a big set gets slow. Build it from the ISBN.";
    }

    static int inSet(Object... books) {
        return new HashSet<>(Arrays.asList(books)).size();
    }

    static boolean equal(Object a, Object b) {
        return guarded("book.equals(other)", () -> a.equals(b));
    }

    /** Runs code that calls the learner's equals or hashCode; what they throw is reported as theirs. */
    static <T> T guarded(String call, Supplier<T> what) {
        L.now = call;
        try {
            return what.get();
        } catch (RuntimeException | StackOverflowError e) {
            throw new L.Threw(call, e);
        }
    }

    // ---------- the monthly report ----------

    /** What a report says, one field on a line. */
    record Said(Object total, Object count, Object average, Object perCategory, Object badLines) {
        @Override
        public String toString() {
            return "total " + total + "\ncount " + count + "\naverage " + average + "\nperCategory " + perCategory + "\nbadLines " + badLines;
        }
    }

    static void monthlyReport() throws Exception {
        L.Fn monthly = L.code("Report.java").method("monthly", "public static MonthlyReport monthly(Path path) throws IOException");
        Path dir = Files.createTempDirectory("report");
        report(monthly, dir, "guess.csv", "for the five lines in \"Guess first\"", "2026-03-02,food,120\n2026-03-03,,45\n2026-03-03,travel,abc\n2026-03-04,rent,18000\n",
                new Said(18120.0, 2, 9060.0, Map.of("food", 120.0, "rent", 18000.0), List.of(3, 4)));
        report(monthly, dir, "blank.csv", "for a file whose line 3 is blank and whose line 4 has the amount x", "2026-03-01,food,10\n\n2026-03-02,food,x\n2026-03-03,fun,20.5\n",
                new Said(30.5, 2, 15.25, Map.of("food", 10.0, "fun", 20.5), List.of(4)));
        report(monthly, dir, "missing.csv", "for a file whose line 2 has no amount after its last comma", "2026-03-01,food,\n2026-03-03,fun,20.5\n",
                new Said(20.5, 1, 20.5, Map.of("fun", 20.5), List.of(2)));
        report(monthly, dir, "decimals.csv", "for the amounts 10.1, 20.2 and 7.3", "2026-03-01,fun,10.1\n2026-03-02,fun,20.2\n2026-03-03,food,7.3\n",
                new Said(37.6, 3, 12.53, Map.of("fun", 30.3, "food", 7.3), List.of()));
        report(monthly, dir, "empty.csv", "for a file with only the header", "", new Said(0.0, 0, 0.0, Map.of(), List.of()));
        report(monthly, dir, "all-bad.csv", "for a file without a single good row", "2026-03-01,,5\n", new Said(0.0, 0, 0.0, Map.of(), List.of(2)));
        report(monthly, dir, "both.csv", "for a file whose line 2 has neither a category nor a number", "2026-03-01,,x\n2026-03-02,fun,5\n", new Said(5.0, 1, 5.0, Map.of("fun", 5.0), List.of(2)));
    }

    static void report(L.Fn monthly, Path dir, String name, String about, String rows, Said want) throws Exception {
        Path file = Files.writeString(dir.resolve(name), "date,category,amount\n" + rows);
        Object r;
        try {
            r = monthly.call(file);
        } catch (L.Threw e) {
            L.OUT.print(L.trace(e.getCause()));
            String more = L.isA(e.getCause(), "NoSuchFileException") ? " Check gave it the file " + name + ". Read the file you are given, path, and no fixed name."
                    : name.equals("missing.csv") && L.isA(e.getCause(), "ArrayIndexOutOfBoundsException") ? " split(\",\") drops an empty piece at the end, so this row has only two. split(\",\", -1) keeps it."
                    : L.isA(e.getCause(), "NumberFormatException") ? " That row is a bad line: catch the exception, and note the number of the line." : L.hint(e.getCause());
            throw L.no(about + ", monthly stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + "." + more);
        }
        if (r == null) throw L.no("monthly gave null. It should give back a new MonthlyReport(...) with its five values.");
        Said got = new Said(part(monthly, r, "total"), part(monthly, r, "count"), part(monthly, r, "average"), inOrder(part(monthly, r, "perCategory")), part(monthly, r, "badLines"));
        Said right = new Said(want.total(), want.count(), want.average(), inOrder(want.perCategory()), want.badLines());
        if (!L.same(got.badLines(), right.badLines()) || !L.same(got.perCategory(), right.perCategory())) {
            Object again = monthly.call(file);  // the same file once more: a list or a map outside of the method grows with every call
            Object lines = part(monthly, again, "badLines"), sums = inOrder(part(monthly, again, "perCategory"));
            if (!L.same(lines, got.badLines()) || !L.same(sums, got.perCategory())) {
                throw L.no(about + ", the report is not right, and the same file read once more gives another report. Something outside of monthly still holds what the call before left in it: make the list and the map inside the method.", new L.Text(right.toString()), new L.Text(got.toString()));
            }
        }
        compare(about, "badLines", got.badLines(), right.badLines(), right, got);
        compare(about, "count", got.count(), right.count(), right, got);
        compare(about, "total", got.total(), right.total(), right, got);
        compare(about, "average", got.average(), right.average(), right, got);
        compare(about, "perCategory", got.perCategory(), right.perCategory(), right, got);
    }

    static Object part(L.Fn monthly, Object report, String field) {
        return monthly.code.method(field, "public record MonthlyReport(double total, int count, double average, Map<String, Double> perCategory, List<Integer> badLines)").on(report);
    }

    static Object inOrder(Object map) {
        return map instanceof Map<?, ?> m && m.keySet().stream().allMatch(k -> k instanceof String) ? new TreeMap<>(m) : map;
    }

    static void compare(String about, String field, Object got, Object want, Said right, Said all) {
        if (L.same(got, want)) return;
        throw L.no(about + ", " + field + " is " + got + ", but it should be " + want + "." + why(field, got, want), new L.Text(right.toString()), new L.Text(all.toString()));
    }

    static String why(String field, Object got, Object want) {
        if (field.equals("badLines") && got instanceof List<?> g && want instanceof List<?> w) {
            if (w.equals(List.of(4)) && g.equals(List.of(4, 5))) return " Line 5 is a good row: 20.5 is an amount. Double.parseDouble reads it, and Integer.parseInt does not.";
            if (w.equals(List.of(4))) {
                return g.contains(3) && g.contains(4) ? " Line 3 is blank. A blank line is skipped, not reported."
                        : " A blank line is skipped, not reported, but it still counts as a line: the bad row stands on line 4 of the file.";
            }
            if (w.equals(List.of(2)) && g.equals(List.of(2, 2))) return " Two things are wrong in line 2, but it is one line: note its number once, and go on with the next line.";
            if (g.contains(1)) return " The header is line 1, and it is not data: it is never a bad line.";
            if (!w.isEmpty() && g.equals(w.stream().map(n -> (Integer) n - 1).toList())) return " People count lines from 1, and the header is line 1.";
            if (g.isEmpty()) return " Remember the line number of every row that you skip because its category is empty or its amount is not a number.";
            if (w.equals(List.of(3, 4)) && g.equals(List.of(4))) return " Line 3 has no category: that row is bad too.";
            if (w.equals(List.of(3, 4)) && g.equals(List.of(3))) return " On line 4 the amount is abc: that row is bad too.";
        }
        if (field.equals("average") && got instanceof Double d && d.isNaN()) return " NaN is what 0.0 / 0 gives. When there are no good rows, the average is 0.";
        if (got instanceof Number g && want instanceof Number w && Math.abs(g.doubleValue() - w.doubleValue()) < 0.01) return " Round it to two decimals.";
        if (field.equals("perCategory") && got instanceof Map<?, ?> g && want instanceof Map<?, ?> w) {
            if (g.containsKey("category") || g.containsKey("")) return " Only the good rows count: not the header, and no row without a category.";
            if (g.values().stream().allMatch(n -> L.same(n, 1.0)) && !g.isEmpty()) return " Those are the numbers of rows. Add up the amounts.";
            if (g.keySet().equals(w.keySet()) && g.toString().length() > w.toString().length()) return " Round the total of each category to two decimals too.";
        }
        if (field.equals("count")) return " Only the good rows count.";
        if (field.equals("average") && got instanceof Number g && want instanceof Number w && g.doubleValue() == Math.floor(w.doubleValue())) return " The decimals are gone. Is there an int where a double should be?";
        if (field.equals("average")) return " The average is the total divided by the number of good rows.";
        return "";
    }
}
