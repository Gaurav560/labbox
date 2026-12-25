import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;
import javax.tools.ToolProvider;

/**
 * Chapter 18. The learner's tests of lateFee must pass on the correct code and catch three planted bugs (tests/fines);
 * they run with JUnit's own console program from the offline repository. canRenew in Renewals.java must be repaired.
 */
public class CheckTesting {
    static final String JUNIT = "/opt/m2/org/junit/platform/junit-platform-console-standalone/6.1.3/junit-platform-console-standalone-6.1.3.jar";
    /** JUnit's own classes are marked with these notes. Without them on the class path javac itself crashes on assertThrows without a lambda. */
    static final String NOTES = "/opt/m2/org/jspecify/jspecify/1.0.0/jspecify-1.0.0.jar";
    static final Path FINES = Path.of("/check/tests/fines");

    /** The three broken copies of lateFee, and what to say when no test notices one. */
    static final String[][] BROKEN = {
        {"nocap", "it forgets the limit of 100 rupees, so a book that is a whole year late costs 1804. Test a book that is very late."},
        {"lateweek", "the higher rate starts one day too late, so 8 days late costs 16 instead of 19. Test the first day after the first week."},
        {"negative", "it quietly gives 0 for -1 days instead of refusing. Test with assertThrows that a negative number is refused."},
    };

    public static void main(String[] args) throws Exception {
        L.packages = true;
        L.run(args,
                L.slowTask("test_late_fee", 160, CheckTesting::testLateFee),
                L.task("fix_renewal", CheckTesting::fixRenewal));
    }

    static void testLateFee() throws Exception {
        Path folder = L.folder.resolve("src/test/java/shelf");
        if (!Files.isRegularFile(folder.resolve("FinesTest.java"))) throw L.no("src/test/java/shelf/FinesTest.java is missing. Your tests for lateFee go there.");
        Path good = compile(folder);
        L.Ran r = junit(good, 45);
        L.OUT.println("Your tests on the correct lateFee:");
        L.echo(tree(r.out()));
        if (r.late()) throw L.no("your tests did not finish within 45 seconds. Is there a loop in one of them that never ends?");
        String written = L.raw("src/test/java/shelf/FinesTest.java");
        if (r.code() == 2 && Slips.has(written, "@Test") && Slips.has(written, "\\b(private|static)\\s+void\\b")) throw L.no("JUnit found no test that it can run in FinesTest.java. A test is not private and not static: write void alone in front of its name.");
        if (r.code() == 2) throw L.no("JUnit found no test in FinesTest.java. A test is a method with @Test on the line above it.");
        if (r.code() != 0) {
            String why = failure(r.out() + r.err());
            throw L.no("one of your tests fails on the correct lateFee: " + why + ". So the test itself is wrong. " + (why.contains("java.lang.String@")
                    ? "The number you expect is in quotes, so it is a text: write it without them."
                    : why.contains("ParameterResolver") ? "JUnit calls a test by itself and gives it nothing: leave its round brackets empty."
                    : why.contains("Unexpected exception type") ? "The rules name the exception for a negative number: IllegalArgumentException."
                    : why.contains("days late cannot be negative") ? "For a negative number lateFee gives no number back, it throws. Ask for that with assertThrows."
                    : "Work out its number from the rules once more: 2 a day for 7 days, then 5 a day, at most 100, and no negative days."));
        }
        List<String> missed = new ArrayList<>();
        String asked = "";  // a number of days that a test asks for, although no test noticed the mistake that it shows
        for (int i = 0; i < BROKEN.length; i++) {
            Path broken = Files.createTempDirectory("broken");
            copy(good, broken);
            Path fines = FINES.resolve(BROKEN[i][0]).resolve("Fines.java");
            if (ToolProvider.getSystemJavaCompiler().run(null, null, null, "-d", broken.toString(), fines.toString()) != 0) throw new IllegalStateException("could not build " + fines);
            boolean caught = junit(broken, 30).code() != 0;  // a test that fails, or one that never ends
            L.OUT.println("Broken copy " + (i + 1) + " of " + BROKEN.length + ": " + (caught ? "caught" : "not noticed, all your tests pass"));
            if (!caught) missed.add(BROKEN[i][1]);
            if (!caught && missed.size() == 1) asked = asksFor(written, i);
        }
        if (missed.isEmpty()) return;
        int unmarked = withoutTest(Files.readString(folder.resolve("FinesTest.java")));
        throw L.no("your tests pass on the correct lateFee, and they caught " + (BROKEN.length - missed.size()) + " of the " + BROKEN.length + " broken copies. In one that slipped through, " + (asked.isEmpty() ? missed.get(0) : missed.get(0).replaceAll("[.] Test .*", "") + ". Your file does ask for " + asked
                + " days. But does a test compare? Only an assert can fail, like assertEquals with a number that you worked out yourself.")
                + (unmarked == 0 ? "" : " (JUnit runs only methods with @Test above them, and " + unmarked + (unmarked == 1 ? " method in your file has" : " methods in your file have") + " none.)"));
    }

    /** The number of days in the learner's file that would have shown this mistake, or an empty text. */
    static String asksFor(String code, int broken) {
        if (withoutTest(code) > 0) return "";
        Matcher days = Pattern.compile("lateFee\\(\\s*(-?\\d+)\\s*\\)").matcher(code.replaceAll("//.*", ""));
        while (days.find()) {
            int d = Integer.parseInt(days.group(1));
            if (broken == 0 ? d > 25 : broken == 1 ? d == 8 : d < 0) return days.group(1);
        }
        return "";
    }

    /** Compiles the tests of lateFee together with the correct Fines, and returns the folder with the classes. */
    static Path compile(Path tests) throws Exception {
        Path out = Files.createTempDirectory("tests");
        List<String> command = new ArrayList<>(List.of(L.javaBin("javac"), "-J-XX:TieredStopAtLevel=1", "-J-XX:+UseSerialGC", "-Xdiags:verbose", "-cp", JUNIT + ":" + NOTES, "-sourcepath",
                L.folder.resolve("src/test/java") + ":" + L.folder.resolve("src/main/java"), "-d", out.toString(), FINES.resolve("good/Fines.java").toString()));
        try (Stream<Path> all = Files.list(tests)) {
            for (Path p : all.sorted().toList()) {
                String name = p.getFileName().toString();
                if (name.equals("FinesTest.java") || name.endsWith("Test.java") && Files.readString(p).contains("lateFee")) command.add(p.toString());
            }
        }
        String mine = Files.readString(tests.resolve("FinesTest.java"));
        boolean atHome = Slips.has(mine, "(?m)^\\s*package\\s+shelf\\s*;");
        L.Ran r = L.start(tests, 45, command);
        if (r.code() != 0) {
            String said = (r.out() + r.err()).replace(L.folder + "/", "");
            L.echo(said);
            if (!atHome && !Slips.has(mine, "\\bshelf\\.(Fines\\b|\\*)")) throw L.no("FinesTest.java has to begin with the line package shelf; as Fines.java does. Then the test knows Fines without an import.");
            throw L.no(L.compileMessage("FinesTest.java", said) + " The whole message is in Output." + L.theLine(said));
        }
        if (!atHome) L.note = "One tip: a test usually lives in the package of the class that it tests. With package shelf; as its first line, FinesTest.java knows Fines without an import.";
        return out;
    }

    static L.Ran junit(Path classes, int seconds) throws Exception {
        return L.start(classes, seconds, List.of(L.javaBin("java"), "-XX:TieredStopAtLevel=1", "-XX:+UseSerialGC", "-jar", JUNIT, "execute", "--disable-banner", "--disable-ansi-colors",
                "--details=tree", "--fail-if-no-tests", "--class-path", classes.toString(), "--scan-class-path"));
    }

    /** The part of JUnit's report that a learner needs: the tests, and why one failed. */
    static String tree(String out) {
        int end = out.indexOf("Test run finished");
        return (end > 0 ? out.substring(0, end) : out).lines().filter(l -> !l.isBlank() && !l.contains("JUnit Platform Suite") && !l.contains("JUnit Vintage") && !l.contains("MethodSource"))
                .reduce("", (a, b) -> a + b + "\n");
    }

    /** "fiveADay (FinesTest.java line 23) says expected: <24> but was: <19>" */
    static String failure(String out) {
        Matcher test = Pattern.compile("(?m)^\\s+JUnit Jupiter:.*?(\\w+)\\([^)]*\\).*$").matcher(out);
        Matcher why = Pattern.compile("(?m)^\\s+=> (?:[\\w.]+\\.)?(\\w+): ?(.*)$").matcher(out);
        Matcher line = Pattern.compile("\\((\\w+Test\\.java):(\\d+)\\)").matcher(out);
        String s = test.find() ? test.group(1) : "one of them";
        if (line.find()) s += " (" + line.group(1) + " line " + line.group(2) + ")";
        if (why.find()) s += " says " + (why.group(1).equals("AssertionFailedError") ? "" : why.group(1) + ": ") + why.group(2);
        return s;
    }

    /** How many void methods have no annotation above them at all. */
    static int withoutTest(String code) {
        String c = code.replaceAll("(?s)/\\*.*?\\*/", " ").replaceAll("//.*", " ");
        Matcher m = Pattern.compile("(?:^|[;{}])([^;{}]*?)\\bvoid\\s+\\w+\\s*\\(").matcher(c);
        int n = 0;
        while (m.find()) if (!m.group(1).contains("@")) n++;
        return n;
    }

    static void copy(Path from, Path to) throws IOException {
        try (Stream<Path> all = Files.walk(from)) {
            for (Path p : all.toList()) {
                Path dest = to.resolve(from.relativize(p).toString());
                if (Files.isDirectory(p)) Files.createDirectories(dest);
                else Files.copy(p, dest, StandardCopyOption.REPLACE_EXISTING);
            }
        }
    }

    static void fixRenewal() throws Exception {
        L.Fn canRenew = L.code(L.folder.resolve("src/main/java"), "shelf/Renewals.java").method("canRenew", "public static boolean canRenew(int renewalsSoFar, boolean reserved)");
        for (int so = 0; so <= 3; so++) {
            boolean allowed = so < 2;
            canRenew.gives(allowed, got -> allowed ? " At most twice: with fewer than two renewals so far, one more is allowed." : " A loan may be renewed at most twice. That is what the red test says.", so, false);
        }
        for (int so = 0; so <= 2; so++) canRenew.gives(false, got -> " A book that another member has reserved may never be renewed.", so, true);
    }
}
