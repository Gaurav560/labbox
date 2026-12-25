import java.lang.reflect.Method;
import java.lang.reflect.TypeVariable;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.List;

/** Chapter 12: the record Loan with the generic method lastOr in Pair.java, and the enum Genre. */
public class CheckModern {
    static final String REFUSE = "IllegalArgumentException";

    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("loan_record", CheckModern::loan),
                L.task("genre_enum", CheckModern::genre));
    }

    static void loan() throws Exception {
        L.Code code = L.code("Loan.java");
        Object title = code.method("title", "public record Loan(String title, int days)").on(code.make("Loan", "  Dune ", 14));
        if (!"Dune".equals(title)) {
            throw L.no("new Loan(\"  Dune \", 14).title() gave " + L.show(title) + ", but it should be \"Dune\". strip() builds a new string: store it, in the compact constructor, with title = ...", "Dune", title);
        }
        Object two = code.method("title", "public record Loan(String title, int days)").on(code.make("Loan", " The Hobbit ", 14));
        if (!"The Hobbit".equals(two)) {
            throw L.no("new Loan(\" The Hobbit \", 14).title() gave " + L.show(two) + ", but it should be \"The Hobbit\". Only the spaces at the two ends have to go, and strip() does just that. The one between the words stays.", "The Hobbit", two);
        }
        refuses(code, "   ", 14, "A blank title is no title.");
        refuses(code, "", 14, "An empty title is no title.");
        for (int days : new int[] {0, -5}) refuses(code, "Dune", days, "The smallest number of days is 1.");
        for (int days : new int[] {61, 100}) refuses(code, "Dune", days, "The largest number of days is 60.");
        if (L.source("Loan.java").matches("(?s).*([=!]=\\s*\"\"|\"\"\\s*[=!]=).*")) {
            L.note = "One tip: you compare a text with ==. Here it works by luck, because strip() gives back Java's own empty text. isEmpty() or equals(...) always works.";
        }
        for (int days : new int[] {1, 60}) {
            Object loan;
            try {
                loan = code.make("Loan", "Emma", days);
            } catch (L.Threw e) {
                if (!L.isA(e.getCause(), REFUSE)) throw e;
                throw L.no("new Loan(\"Emma\", " + days + ") was refused, but it is allowed: from 1 to 60 days, both ends included. Look at the comparison.");
            }
            Object got = code.method("days", "public record Loan(String title, int days)").on(loan);
            if (!L.same(got, days)) throw L.no("new Loan(\"Emma\", " + days + ").days() gave " + L.show(got) + ", but it should be " + days + ".", days, got);
        }
        lastOr();
    }

    /** The second half of the task: a method for a list of anything. It belongs in Pair.java, and it is found in Loan.java too. */
    static void lastOr() throws Exception {
        String done = "Loan refuses nonsense now. Next, the second half: ";
        L.Code code = null;
        Method method = null;
        for (String file : new String[] {"Pair.java", "Loan.java"}) {
            if (file.equals("Pair.java") && !Files.isRegularFile(L.folder.resolve(file))) continue;
            code = L.code(file);
            method = code.classes().stream().flatMap(c -> Arrays.stream(c.getDeclaredMethods())).filter(m -> m.getName().equals("lastOr")).findFirst().orElse(null);
            if (method != null) break;
        }
        if (method == null) {
            String almost = L.code("Pair.java").classes().stream().flatMap(c -> Arrays.stream(c.getDeclaredMethods())).map(Method::getName).filter(n -> n.equalsIgnoreCase("lastOr")).findFirst()
                    .map(n -> " (There is one called " + n + ", but Java cares about every capital letter.)").orElse("");
            throw L.no(done + "Pair.java has no method called lastOr yet. Write it below firstOr, which is a good model." + almost);
        }
        if (method.getReturnType() == void.class) {
            throw L.no(done + "lastOr gives nothing back: its first line says void. The item it finds has the type T, so T stands there, and return hands the item back.");
        }
        if (!(method.getGenericReturnType() instanceof TypeVariable<?>)) {
            String back = method.getReturnType().getSimpleName();
            throw L.no(done + "lastOr gives back " + L.article(back) + ", so it does not fit a list of anything. Announce a type T in front of what comes back, as firstOr does.");
        }
        L.Fn lastOr = code.method("lastOr", "static <T> T lastOr(List<T> items, T fallback)");
        lastOr.gives("Riya", got -> "Asha".equals(got) ? " That is the first item, not the last." : "nobody".equals(got) ? " The fallback is only for an empty list." : "", List.of("Asha", "Riya"), "nobody");
        lastOr.gives(7, got -> "", List.of(14, 21, 7), 0);
        lastOr.gives("Emma", got -> " One item is the last one too: only an empty list gets the fallback.", List.of("Emma"), "nobody");
        lastOr.gives("nobody", got -> " An empty list has no last item, so the fallback comes back.", List.of(), "nobody");
    }

    static void refuses(L.Code code, String title, int days, String why) {
        String call = "new Loan(" + L.show(title) + ", " + days + ")";
        try {
            code.make("Loan", title, days);
        } catch (L.Threw e) {
            if (L.isA(e.getCause(), REFUSE)) return;
            L.OUT.print(L.trace(e.getCause()));
            throw L.no(call + " stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ", but it should throw an " + REFUSE + ". "
                    + (L.onPurpose(e.getCause()) ? "You refuse it already, only with another kind of exception." : why));
        }
        throw L.no(call + " was accepted, but it should throw an " + REFUSE + ". " + why);
    }

    static void genre() throws Exception {
        L.Fn fromText = L.code("Genre.java").method("fromText", "public static Genre fromText(String text)");
        String[] in = {"Fantasy", "science fiction", "  science   fiction ", "HISTORY", "children"};
        String[] want = {"FANTASY", "SCIENCE_FICTION", "SCIENCE_FICTION", "HISTORY", "CHILDREN"};
        for (int i = 0; i < in.length; i++) {
            Object got;
            try {
                got = fromText.call(in[i]);
            } catch (L.Threw e) {
                String said = String.valueOf(e.getCause().getMessage());
                if (!L.isA(e.getCause(), REFUSE)) throw e;
                L.OUT.print(L.trace(e.getCause()));
                String more = !said.startsWith("No enum constant") ? ownRefusal()
                        : said.endsWith("." + want[i]) ? " There is no " + want[i] + " in the enum itself: its names stand there in capitals, with an underscore between two words."
                        : said.endsWith(".SCIENCEFICTION") ? " The two words are glued together there: join them with an underscore between them."
                        : said.contains("__") ? " Every single space became an underscore: split at runs of spaces first, then join the words with one."
                        : said.matches(".*[. ]_.*|.*_") ? " There is an underscore at an end: strip() the text first."
                        : said.matches(".*[a-z]+$") ? " valueOf needs the exact name, in capitals."
                        : said.endsWith(" ") || said.contains(". ") ? " There are still spaces around it."
                        : said.matches(".*\\.\\S+ \\S.*") ? " A name in an enum has no spaces: join the words with an underscore." : "";
                throw L.no("fromText(" + L.show(in[i]) + ") stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ", but it should be " + want[i] + "." + more, want[i], "IllegalArgumentException");
            }
            if (!(got instanceof Enum<?> g) || !g.name().equals(want[i])) {
                String more = L.printed(want[i]) ? " Your code printed the right answer, but it did not give it back: whoever calls a method gets only what stands after return."
                        : got instanceof String ? " That is a text. What should come back is one of the values of the enum, a Genre."
                        : Slips.legal(L.body(L.source("Genre.java"), "fromText"));
                throw L.no("fromText(" + L.show(in[i]) + ") gave " + L.show(got) + ", but it should be " + want[i] + "." + more, want[i], got);
            }
        }
        for (String bad : new String[] {"Fantsy", "", "   "}) fromText.refuses(null, REFUSE, " That is not a genre.", bad);
        for (String bad : new String[] {"science", "fantasy books"}) fromText.refuses(null, REFUSE, " There is a genre in it, or a part of one, but the whole text is not the name of a genre.", bad);
    }

    /** The learner's own throw refused a good text. Texts that are compared with == are the usual reason. */
    static String ownRefusal() throws Exception {
        return L.body(L.source("Genre.java"), "fromText").matches("(?s).*[=!]=\\s*\"\".*") ? " == asks whether two texts are one and the same object. To compare what they say, write equals."
                : " A line of your own refuses this text. Is every genre looked at, and is the text tidy before that?";
    }
}
