import java.nio.file.Files;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Chapter 1. Each program runs exactly as in the lesson, java Hello.java in the chapter's folder, and each on its own:
 * FixMe.java starts broken on purpose, and that must never stop Hello.java's task from passing.
 */
public class CheckFirst {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.slowTask("hello_shelf", 60, CheckFirst::hello),
                L.slowTask("fix_first_errors", 60, CheckFirst::fixMe));
    }

    static void hello() throws Exception {
        List<String> want = List.of("Hello! I am Shelf.", "I will look after your books.");
        List<String> got = lines(java("Hello.java"));
        if (got.isEmpty()) {
            throw L.no("Hello.java ran, but it printed nothing. Lines that start with // are notes for people, and Java skips them. Write your System.out.println(...) lines inside main.", text(want), text(got));
        }
        if (got.size() == 1 && got.get(0).replace(" ", "").equalsIgnoreCase(String.join("", want).replace(" ", ""))) {
            throw L.no("both sentences came out on one line. Each sentence needs its own println: it starts a new line after the text.", text(want), text(got));
        }
        if (got.size() == 1 && got.get(0).equals(want.get(0))) {
            throw L.no("the first sentence is right. The second one is still missing: it needs its own println, below the first.", text(want), text(got));
        }
        compare("Hello.java", want, got);
        className("Hello");
    }

    static void fixMe() throws Exception {
        List<String> want = List.of("Shelf is starting...", "Ready to look after your books.", "Books on the shelf: 12");
        List<String> got = lines(java("FixMe.java"));
        if (got.size() < want.size()) {
            throw L.no("FixMe.java runs now, but it prints " + got.size() + (got.size() == 1 ? " line" : " lines") + " instead of 3. Fix only the two mistakes, and keep all three println lines.", text(want), text(got));
        }
        compare("FixMe.java", want, got);
    }

    /** Runs one program and returns what it printed; anything that stopped it becomes a message with Java's own words. */
    static String java(String file) throws Exception {
        if (!Files.isRegularFile(L.folder.resolve(file))) throw L.no("could not find " + L.dir + "/" + file + " in your workspace.");
        L.Ran r = L.start(L.folder, 20, List.of(L.javaBin("java"), "-XX:TieredStopAtLevel=1", "-XX:+UseSerialGC", file));
        L.OUT.println("$ java " + file);
        L.echo(r.out());
        L.echo(r.err());
        String err = r.err();
        if (r.late()) throw L.no(file + " did not stop: after 20 seconds it was still running. A loop without an end does that.");
        if (err.contains("error: compilation failed")) {
            throw L.no(L.compileMessage(file, err) + " Run java " + file + " in the terminal: the ^ shows the spot." + L.theLine(err));
        }
        if (err.contains("can't find main") || err.contains("can't find class")) {
            throw L.no("Java found no main method to start in " + file + ". Its first line must be exactly: public static void main(String[] args), with a small m and with the square brackets.");
        }
        if (err.contains("does not match its package name")) throw L.no(file + " has a package line at the top. Delete that line: this chapter's programs are in no package.");
        if (err.contains("no class declared")) throw L.no(file + " is empty. Copy the frame from First.java: the class line, the main line, and a closing } for each.");
        if (r.code() != 0) {
            String first = err.lines().filter(l -> l.contains("Exception") || l.contains("Error")).findFirst().orElse("exit code " + r.code());
            throw L.no(file + " stopped while it was running: " + first.replace("Exception in thread \"main\" ", "") + ".");
        }
        if (r.out().isBlank() && !err.isBlank() && Files.readString(L.folder.resolve(file)).contains("System.err")) {
            throw L.no(file + " prints with System.err. That way is for messages about errors. Write System.out.");
        }
        return r.out();
    }

    static void compare(String file, List<String> want, List<String> got) {
        for (int i = 0; i < want.size(); i++) {
            String w = want.get(i), g = i < got.size() ? got.get(i) : "";
            if (w.equals(g)) continue;
            String why = g.equalsIgnoreCase(w) ? " Only capital letters differ: Java prints exactly what is between the quotes."
                    : g.replaceAll("[^A-Za-z0-9]", "").equals(w.replaceAll("[^A-Za-z0-9]", "")) ? " The words are right: compare the spaces, the dots and the other signs."
                    : g.isEmpty() ? " There is an empty line in its place." : "";
            throw L.no("line " + (i + 1) + " that " + file + " prints is " + L.show(g) + ", but it should be " + L.show(w) + "." + why, text(want), text(got));
        }
        if (got.size() > want.size()) {
            throw L.no("the first " + want.size() + " lines are right, but " + file + " prints more after them: " + L.show(got.get(want.size())) + ". Print only the lines of the task.", text(want), text(got));
        }
    }

    /** java Hello.java runs a class of any name; the learner should still know the custom. */
    static void className(String name) throws Exception {
        String code = Files.readString(L.folder.resolve(name + ".java")).replaceAll("//.*", "");
        Matcher m = Pattern.compile("\\bclass\\s+(\\w+)").matcher(code);
        if (m.find() && !Pattern.compile("\\bclass\\s+" + name + "\\b").matcher(code).find()) {
            L.note = "One tip: your class is called " + m.group(1) + ". java " + name + ".java does not mind, but give a class the name of its file, " + name + ": the compiler javac asks for it.";
        }
    }

    /** The lines as they stand on the screen. What nobody can see there, spaces at the end of a line and empty lines at the end, does not count. */
    static List<String> lines(String s) {
        return s.isBlank() ? List.of() : s.stripTrailing().lines().map(String::stripTrailing).toList();
    }

    static L.Text text(List<String> lines) {
        return new L.Text(String.join("\n", lines));
    }
}
