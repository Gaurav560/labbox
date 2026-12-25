import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;

/** Chapter 17: builds a copy of the learner's Maven project offline, the way the lesson does, and starts the jar. */
public class CheckMaven {
    static final String WANT = "Shelf 1.0: 2 books";
    static Path work;       // the copy
    static L.Ran built;     // one build serves both tasks

    public static void main(String[] args) throws Exception {
        L.run(args,
                L.slowTask("package_catalog", 130, CheckMaven::packageCatalog),
                L.slowTask("runnable_jar", 160, CheckMaven::runnableJar));
    }

    static void packageCatalog() throws Exception {
        moved();
        L.Ran r = build();
        if (r.code() != 0) throw L.no("Catalog is in its package, but the project does not build yet. " + mavenSays(r.out() + r.err()) + " Run mvn -o -q package to see the whole message.");
        if (Files.isRegularFile(L.folder.resolve("src/main/java/Catalog.java"))) {
            L.note = "One tip: the old Catalog.java still lies in src/main/java/. Delete it, so that there is only one Catalog.";
        }
    }

    static void runnableJar() throws Exception {
        if (!Files.isRegularFile(L.folder.resolve("pom.xml"))) throw L.no("pom.xml is missing from " + L.dir + "/. Maven needs it to build the project.");
        L.Ran r = build();
        if (r.code() != 0) {
            throw L.no("the project does not build yet, so there is no jar to start. " + (inPlace() ? mavenSays(r.out() + r.err())
                    : "Finish the first task of this chapter, and then come back to this one."));
        }
        if (!Files.isRegularFile(work.resolve("target/shelf.jar"))) {
            throw L.no("the project builds, but there is no target/shelf.jar. Keep the line <finalName>shelf</finalName> in pom.xml.");
        }
        L.Ran run = L.start(work, 20, List.of(L.javaBin("java"), "-XX:TieredStopAtLevel=1", "-XX:+UseSerialGC", "-jar", "target/shelf.jar"));
        L.OUT.println("$ java -jar target/shelf.jar");
        L.echo(run.out());
        L.echo(run.err());
        String err = run.err();
        if (run.late()) throw L.no("java -jar target/shelf.jar did not stop: after 20 seconds it was still running.");
        if (err.contains("no main manifest attribute")) {
            throw L.no("java -jar says \"no main manifest attribute\": the jar does not know which class has the main method. Fill in <mainClass> in pom.xml.");
        }
        Matcher lost = Pattern.compile("Could not find or load main class (\\S+)").matcher(err);
        if (lost.find()) {
            String name = lost.group(1);
            String why = name.endsWith(".java") || name.endsWith(".class") ? " Name the class, not its file: leave out what comes after its name."
                    : name.startsWith("Main-Class") ? " Maven writes the word Main-Class by itself. Between the two tags stands only the full name of the class."
                    : name.startsWith("\"") ? " Between the two tags stands only the name, without quotes."
                    : name.endsWith(".main") ? " Name only the class: Java looks for main in it by itself."
                    : name.equalsIgnoreCase("shelf.App") ? " Java cares about every capital letter: compare it with the package line and the class line of App.java."
                    : !name.contains(".") ? " That is only the short name. A class in a package has a longer full name: its package comes first."
                    : " No class in the jar has that full name. Look at the package line of the file with main.";
            throw L.no("<mainClass> says " + name + ", and java -jar cannot find a class with that name." + why);
        }
        if (err.contains("Main method not found")) throw L.no("<mainClass> names a class of the jar, but that class has no main method. Which file of the project has one?");
        // The task is about the jar. Who added a book of their own to App gets another number, and that is fine.
        if (!run.out().strip().startsWith("Shelf 1.0:")) {
            throw L.no("the jar starts, but it should print \"" + WANT + "\".", new L.Text(WANT), new L.Text((run.out() + err).strip()));
        }
        if (Pattern.compile("<mainClass>\\s*\\w+/").matcher(Files.readString(L.folder.resolve("pom.xml"))).find()) {
            L.note = "One tip: the full name of a class is written with a dot, shelf.App. java -jar forgives the slash, but other tools do not.";
        }
    }

    /** Is the first task done? Then a build that fails has another reason. */
    static boolean inPlace() {
        try {
            moved();
            return true;
        } catch (Throwable notYet) {
            return false;
        }
    }

    /** Is Catalog.java in the folder of its package, with the package line? */
    static void moved() throws IOException {
        Path src = L.folder.resolve("src/main/java");
        if (!Files.isRegularFile(L.folder.resolve("pom.xml"))) throw L.no("pom.xml is missing from " + L.dir + "/. Maven needs it to build the project.");
        Path right = src.resolve("shelf/catalog/Catalog.java");
        if (!Files.isRegularFile(right)) {
            Path at = find(src);
            if (at == null) at = find(L.folder);
            if (at == null) throw L.no("could not find Catalog.java in src/main/java/shelf/catalog/, or anywhere else in the project.");
            if (!at.startsWith(src)) {
                throw L.no("Catalog.java is in " + L.folder.relativize(at).getParent() + "/. Maven takes your code only from src/main/java/, so the whole way to it is src/main/java/shelf/catalog/.");
            }
            if (!at.endsWith("Catalog.java")) throw L.no("the file is called " + at.getFileName() + ". A public class lives in a file with exactly its own name, capital letters included: Catalog.java.");
            String folder = src.relativize(at).getParent() == null ? "" : src.relativize(at).getParent() + "/";
            String why = folder.isEmpty() ? (packageLine(at) == null ? "" : " Its package line is there. Now the file has to follow: ") + (packageLine(at) == null ? " It belongs in " : "move it to ") + "src/main/java/shelf/catalog/."
                    : folder.equalsIgnoreCase("shelf/catalog/") ? " Capital letters matter: the folders are shelf/catalog/."
                    : folder.equals("shelf.catalog/") ? " One folder per dot: a folder catalog inside the folder shelf, so shelf/catalog/."
                    : " It belongs in src/main/java/shelf/catalog/, one folder per dot of the package.";
            throw L.no("Catalog.java is in src/main/java/" + folder + "." + why);
        }
        String line = packageLine(right);
        String text = Files.readString(right), code = noComments(right);
        if (Pattern.compile("^\\s*package\\s+[\\w.]+\\s*/").matcher(code).find()) {
            throw L.no("the package line in Catalog.java has a slash in it. The folders are written with slashes, and the package with dots: shelf.catalog.");
        }
        if (line == null && Pattern.compile("(?m)^\\s*package\\s+\\w").matcher(code).find()) {
            throw L.no("Catalog.java has a package line, but it does not stand at the top. It has to be the first line of code, above the imports.");
        }
        if (line == null && Pattern.compile("import\\s+shelf\\.catalog\\s*;").matcher(code).find()) {
            throw L.no("Catalog.java is in the right folder. But import brings something in from another place. The line that says where this class lives begins with the word package.");
        }
        if (line == null && Pattern.compile("//\\s*package\\s+[\\w.]+\\s*;").matcher(text).find()) {
            throw L.no("the package line in Catalog.java stands behind //, so it is only a note for people. Take the // away.");
        }
        if (line == null) throw L.no("Catalog.java is in the right folder. It still needs its package line, above the imports: the package has the same name as the folders, with a dot between them.");
        if (!line.equals("shelf.catalog")) throw L.no("Catalog.java is in the right folder, but its package line says " + line + ". The folders say shelf.catalog.", "shelf.catalog", line);
        Matcher end = PACKAGE.matcher(noComments(right));
        if (end.find() && end.group(2).isEmpty()) throw L.no("the package line in Catalog.java has no semicolon at its end.");
    }

    /** The name in the package line, or null. Comments are skipped, and spaces do not matter. */
    static String packageLine(Path file) throws IOException {
        Matcher m = PACKAGE.matcher(noComments(file));
        return m.find() ? m.group(1).replaceAll("\\s", "") : null;
    }

    static final Pattern PACKAGE = Pattern.compile("^\\s*package\\s+(\\w+(?:\\s*\\.\\s*\\w+)*)\\s*(;?)");

    static String noComments(Path file) throws IOException {
        return Files.readString(file).replaceAll("(?s)/\\*.*?\\*/", " ").replaceAll("//.*", " ");
    }

    static Path find(Path src) throws IOException {
        if (!Files.isDirectory(src)) return null;
        try (Stream<Path> all = Files.walk(src)) {
            return all.filter(p -> p.getFileName().toString().equalsIgnoreCase("Catalog.java") && !p.toString().contains("/target/")).findFirst().orElse(null);
        }
    }

    static L.Ran build() throws Exception {
        if (built != null) return built;
        work = Files.createTempDirectory("shelf");
        copy(L.folder, work);
        L.Ran r = L.start(work, 110, List.of("mvn", "-o", "-q", "-B", "package"));
        L.OUT.println("$ mvn -o -q package");
        L.echo(useful(r.out() + r.err()));
        if (r.late()) throw L.no("mvn -o -q package did not finish within 110 seconds. Press Check again; if it stays, try the command in the terminal.");
        built = r;
        return r;
    }

    static void copy(Path from, Path to) throws IOException {
        try (Stream<Path> all = Files.walk(from)) {
            for (Path p : all.toList()) {
                Path rel = from.relativize(p);
                if (rel.startsWith("target")) continue;
                Path dest = to.resolve(rel.toString());
                if (Files.isDirectory(p)) Files.createDirectories(dest);
                else Files.copy(p, dest);
            }
        }
    }

    /** Maven's own words, without the second copy of every error and its closing advice, and with the project's own paths. */
    static String useful(String said) {
        int end = said.indexOf("[ERROR] Failed to execute goal");
        String s = end > 0 ? said.substring(0, end) : said;
        return s.replace(work + "/", "");
    }

    /** The first thing Maven complains about, in one sentence. */
    static String mavenSays(String said) {
        String s = useful(said);
        Matcher m = Pattern.compile("(?m)^\\[ERROR\\] (\\S+\\.java):\\[(\\d+),\\d+\\] (.*)$").matcher(s);
        if (m.find()) {
            Matcher sym = Pattern.compile("(?m)^\\s+symbol: +(.*)$").matcher(s);
            String what = m.group(3).equals("cannot find symbol") && sym.find(m.end()) ? "cannot find symbol (" + sym.group(1) + ")" : m.group(3);
            String more = what.endsWith("(class Catalog)") ? " App lives in another package, so its import line has to name Catalog in full: import shelf.catalog.Catalog;"
                    : what.contains("is not public in") ? " What another package uses has to be public: public class Catalog." : L.compileHint(what);
            return m.group(1).replaceAll("^.*/", "") + ", line " + m.group(2) + ": " + what + "." + more;
        }
        Matcher tag = Pattern.compile("Unrecognised tag: '([\\w.-]+)'.*?line (\\d+)").matcher(said);
        if (tag.find()) {
            String name = tag.group(1);
            return "pom.xml, line " + tag.group(2) + ": Maven does not expect <" + name + "> in this place."
                    + (name.equals("dependency") ? " Every <dependency> belongs inside <dependencies> and </dependencies>."
                    : name.equals("dependencies") ? " It belongs between </properties> and <build>."
                    : " Look at the lines above it: is a closing tag missing there, such as </dependencies>?");
        }
        Matcher lib = Pattern.compile("the artifact ([\\w.-]+):([\\w.-]+):jar:([\\w.-]+) has not been downloaded").matcher(said);
        if (lib.find()) {
            return "Maven cannot find the library " + lib.group(2) + " " + lib.group(3) + " of " + lib.group(1) + ". This machine has no internet, only the libraries of this course. Compare the three lines with the lesson: groupId, artifactId, version.";
        }
        Matcher pom = Pattern.compile("(?m)^\\[(?:ERROR|FATAL)\\] (?:Malformed POM|Non-parseable POM|'?[\\w.]+'?).*$").matcher(said);
        if (said.contains("Non-parseable POM") || said.contains("Malformed POM")) return "pom.xml is not whole: every <tag> needs its </tag>.";
        return pom.find() ? "Maven says: " + pom.group().replace("[ERROR] ", "").replace("[FATAL] ", "").strip() : "Maven's words are in Output.";
    }
}
