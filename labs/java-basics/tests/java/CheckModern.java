/** Chapter 12: the record Loan and the enum Genre. */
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
        refuses(code, "   ", 14, "A blank title is no title.");
        refuses(code, "", 14, "An empty title is no title.");
        for (int days : new int[] {0, -5}) refuses(code, "Dune", days, "The smallest number of days is 1.");
        for (int days : new int[] {61, 100}) refuses(code, "Dune", days, "The largest number of days is 60.");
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
    }

    static void refuses(L.Code code, String title, int days, String why) {
        String call = "new Loan(" + L.show(title) + ", " + days + ")";
        try {
            code.make("Loan", title, days);
        } catch (L.Threw e) {
            if (L.isA(e.getCause(), REFUSE)) return;
            L.OUT.print(L.trace(e.getCause()));
            throw L.no(call + " stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ", but it should throw an " + REFUSE + ". " + why);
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
                String more = said.contains("__") ? " Every single space became an underscore: split at runs of spaces first, then join the words with one."
                        : said.matches(".*[. ]_.*|.*_") ? " There is an underscore at an end: strip() the text first."
                        : said.matches(".*[a-z]+$") ? " valueOf needs the exact name, in capitals."
                        : said.endsWith(" ") || said.contains(". ") ? " There are still spaces around it."
                        : said.matches(".*\\.\\S+ \\S.*") ? " A name in an enum has no spaces: join the words with an underscore." : "";
                throw L.no("fromText(" + L.show(in[i]) + ") stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ", but it should be " + want[i] + "." + more, want[i], "IllegalArgumentException");
            }
            if (!(got instanceof Enum<?> g) || !g.name().equals(want[i])) {
                throw L.no("fromText(" + L.show(in[i]) + ") gave " + L.show(got) + ", but it should be " + want[i] + ".", want[i], got);
            }
        }
        for (String bad : new String[] {"Fantsy", "", "   "}) fromText.refuses(null, REFUSE, " That is not a genre.", bad);
    }
}
