import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.PrintStream;
import java.io.StringWriter;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Constructor;
import java.lang.reflect.Executable;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.tools.FileObject;
import javax.tools.ForwardingJavaFileManager;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileManager;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

/**
 * The learner's side of every check.
 *
 * It compiles one file the way the lesson runs it (java File.java: the class may have any name, with or without the
 * word public, in the long or the short form of Java 25), finds a method in it by name and calls it. Every task has
 * its own file, its own thread and its own time limit, so a mistake in one task never takes another one down, and a
 * loop that never ends is named with its line.
 */
public class L {
    /** The chapter's folder in the copied workspace, and its name in messages. */
    static Path folder;
    static String dir;

    /** The call that is running now, for the messages about code that never ends. */
    static volatile String now = "";

    /** A friendly remark a check may add to a pass. */
    static volatile String note = "";

    // ---------- answers ----------

    /** A wrong answer: the message a learner reads. */
    static class NotYet extends RuntimeException {
        final Object expected;
        final Object actual;
        final boolean compared;

        NotYet(String message, Object expected, Object actual, boolean compared) {
            super(message, null, false, false);
            this.expected = expected;
            this.actual = actual;
            this.compared = compared;
        }
    }

    /** The learner's code threw something the check did not ask for. */
    static class Threw extends RuntimeException {
        final String call;
        /** What the call should have given, as text, when the check knows it. */
        String want;

        Threw(String call, Throwable cause) {
            super(cause);
            this.call = call;
        }
    }

    static NotYet no(String message) {
        return new NotYet(message, null, null, false);
    }

    static NotYet no(String message, Object expected, Object actual) {
        return new NotYet(message, expected, actual, true);
    }

    // ---------- running the tasks ----------

    interface Check {
        void run() throws Throwable;
    }

    /** cpu: how many seconds of work the learner's own code may take (0: no such limit); wall: seconds on the clock. */
    record Task(String id, int cpu, int wall, Check check) {}

    static final PrintStream OUT = new PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), true, StandardCharsets.UTF_8);
    static final Set<Thread> GIVEN_UP = ConcurrentHashMap.newKeySet();
    static volatile Task running;
    static volatile Thread worker;
    static volatile boolean finished;

    static Task task(String id, Check check) {
        return new Task(id, 3, 30, check);
    }

    /** For a task that starts other programs (java, mvn): these have their own time limits. */
    static Task slowTask(String id, int seconds, Check check) {
        return new Task(id, 0, seconds, check);
    }

    /** args: the chapter's folder, then the tasks to check (none: all of them). */
    static void run(String[] args, Task... tasks) throws Exception {
        folder = Path.of(args[0]).toAbsolutePath();
        dir = folder.getFileName().toString();
        List<String> wanted = List.of(args).subList(1, args.length);
        PrintStream learnerOut = new PrintStream(new Capped(), true, StandardCharsets.UTF_8);
        System.setOut(learnerOut);
        System.setErr(learnerOut);
        Runtime.getRuntime().addShutdownHook(new Thread(L::endedEarly));
        for (Task t : tasks) {
            if (wanted.isEmpty() || wanted.contains(t.id())) {
                runOne(t);
            }
        }
        finished = true;
        OUT.flush();
        Runtime.getRuntime().halt(0);  // a loop that never ends must not keep the check alive
    }

    static void runOne(Task t) throws InterruptedException {
        Throwable[] problem = new Throwable[1];
        Thread thread = new Thread(() -> {
            try {
                t.check().run();
            } catch (Throwable e) {
                problem[0] = e;
            }
        });
        thread.setDaemon(true);
        now = "";
        note = "";
        running = t;
        worker = thread;
        Capped.left = Capped.MOST;
        thread.start();
        var times = ManagementFactory.getThreadMXBean();
        long start = System.nanoTime();
        while (thread.isAlive()) {
            thread.join(50);
            long cpu = times.getThreadCpuTime(thread.threadId());
            boolean busy = t.cpu() > 0 && cpu > t.cpu() * 1_000_000_000L;
            if (thread.isAlive() && (busy || System.nanoTime() - start > t.wall() * 1_000_000_000L)) {
                String where = learnerLine(thread.getStackTrace()), slip = slipWhere(thread.getStackTrace());
                GIVEN_UP.add(thread);
                freshLine();
                T.fail(t.id(), (now.isEmpty() ? "your code" : now) + " never came back: after a few seconds it was still running" + where + "."
                        + (slip.isEmpty() ? " Does something change on every lap of the loop, so that its condition becomes false in the end?" : slip));
                return;
            }
        }
        freshLine();
        Throwable e = problem[0];
        if (e == null) {
            T.pass(t.id(), note);
        } else if (e instanceof NotYet n) {
            if (n.compared) T.fail(t.id(), n.getMessage(), n.expected, n.actual);
            else T.fail(t.id(), n.getMessage());
        } else if (e instanceof Threw w) {
            Throwable c = w.getCause();
            OUT.print(trace(c));
            String slip = slipWhere(c.getStackTrace());
            T.fail(t.id(), w.call + " stopped with " + name(c) + learnerLine(c.getStackTrace()) + (w.want == null ? "." : ", but it should give " + w.want + ".") + (!slip.isEmpty() ? slip : !hint(c).isEmpty() ? hint(c)
                    : w.want != null && onPurpose(c) ? " A line of your own throws that. Here an answer has to come back, with return." : ""));
        } else {
            e.printStackTrace(OUT);
            T.fail(t.id(), "the check itself could not finish (that is not your mistake): " + name(e) + ". Press Check again; if it stays, the message is in Output.");
        }
    }

    /** What Slips finds in the learner's method, or constructor, that stopped or never came back. */
    static String slipWhere(StackTraceElement[] trace) {
        for (StackTraceElement s : trace) {
            if (!isLearners(s) || s.getFileName() == null) continue;
            String source = Slips.text(s.getFileName()), type = s.getClassName().replaceAll(".*[.$]", "");
            if (!s.getMethodName().equals("<init>")) return Slips.legal(body(source, s.getMethodName()));
            String made = body(source, type);
            return Slips.legal(made.isEmpty() ? source : made);  // the short constructor of a record has no brackets to find it by
        }
        return "";
    }

    /** System.exit in the learner's code ends the check too: say so, instead of nothing at all. */
    static void endedEarly() {
        Task t = running;
        if (finished || t == null || worker == null) return;
        for (StackTraceElement s : worker.getStackTrace()) {
            if (s.getMethodName().equals("exit") && s.getClassName().equals("java.lang.System")) {
                freshLine();
                T.fail(t.id(), (now.isEmpty() ? "your code" : now) + " ended the whole program with System.exit"
                        + learnerLine(worker.getStackTrace()) + ". A method gives its answer back with return.");
                OUT.flush();
                return;
            }
        }
    }

    /** What the learner's code prints goes to Output, but never more than a few screens of it. */
    static class Capped extends OutputStream {
        static final int MOST = 3000;
        static volatile int left = MOST;
        static volatile int last = '\n';
        /** What was printed since the last call began, for the message about an answer that was printed and not given back. */
        static final ByteArrayOutputStream SAID = new ByteArrayOutputStream();

        @Override
        public void write(int b) {
            write(new byte[] {(byte) b}, 0, 1);
        }

        @Override
        public void write(byte[] b, int from, int length) {
            if (GIVEN_UP.contains(Thread.currentThread())) throw new IllegalStateException("stopped by the check");
            if (SAID.size() < 20_000) SAID.write(b, from, length);
            if (left <= 0 || length == 0) return;
            int n = Math.min(left, length);
            OUT.write(b, from, n);
            last = b[from + n - 1];
            left -= n;
            if (left <= 0) {
                OUT.println("\n... (your code printed more; the rest is left out)");
                last = '\n';
            }
        }
    }

    /** Did the call that just ran print this value as its last word? Then the learner has the right answer, and only return is missing. */
    static boolean printed(Object want) {
        String text = want == null ? "" : String.valueOf(want).strip();
        String last = Capped.SAID.toString(StandardCharsets.UTF_8).strip().lines().map(String::strip).reduce("", (a, b) -> b);
        if (text.isEmpty()) return false;
        if (last.equals(text) || last.endsWith(" " + text) || last.endsWith("=" + text) || last.endsWith(":" + text)) return true;
        try {
            return want instanceof Double w && w != 0 && Math.abs(Double.parseDouble(last.replaceAll("^.*[ =:]", "")) - w) < 1e-9;
        } catch (NumberFormatException e) {
            return false;
        }
    }

    /** A result line only counts at the start of a line: end what the learner's code left open. */
    static void freshLine() {
        System.out.flush();
        if (Capped.last != '\n') {
            OUT.println();
            Capped.last = '\n';
        }
    }

    /** Shows a program's own words in Output, always ending with a new line. */
    static void echo(String text) {
        if (text.isEmpty()) return;
        OUT.print(text.length() > Capped.MOST ? text.substring(0, Capped.MOST) + "\n... (it printed more; the rest is left out)" : text);
        if (text.length() > Capped.MOST || !text.endsWith("\n")) OUT.println();
    }

    /** Text for the Expected and Got boxes that keeps its lines, without quotes around it. */
    record Text(String text) {
        @Override
        public String toString() {
            return text.isEmpty() ? "(nothing)" : text;
        }
    }

    // ---------- compiling the learner's file ----------

    /** One source file. Its class may have any name, as when it is started with java File.java. */
    static class Source extends SimpleJavaFileObject {
        final Path path;
        final String text;

        Source(Path path) throws IOException {
            super(path.toUri(), Kind.SOURCE);
            this.path = path;
            this.text = Files.readString(path);
        }

        @Override
        public String getName() {
            return path.getFileName().toString();
        }

        @Override
        public CharSequence getCharContent(boolean ignore) {
            return text;
        }

        @Override
        public boolean isNameCompatible(String simpleName, Kind kind) {
            return true;
        }
    }

    /** Keeps the compiled classes in memory, and remembers which came from the file itself. */
    static class Memory extends ForwardingJavaFileManager<StandardJavaFileManager> {
        final Source source;
        final Map<String, ByteArrayOutputStream> classes = new LinkedHashMap<>();
        final List<String> own = new ArrayList<>();

        Memory(StandardJavaFileManager files, Source source) {
            super(files);
            this.source = source;
        }

        @Override
        public JavaFileObject getJavaFileForOutput(JavaFileManager.Location where, String name, JavaFileObject.Kind kind, FileObject from) {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            classes.put(name, bytes);
            if (from == source) own.add(name);
            return new SimpleJavaFileObject(URI.create("mem:///" + name.replace('.', '/') + ".class"), kind) {
                @Override
                public OutputStream openOutputStream() {
                    return bytes;
                }
            };
        }
    }

    static class Loader extends ClassLoader {
        final Map<String, ByteArrayOutputStream> classes;

        Loader(Map<String, ByteArrayOutputStream> classes) {
            super(ClassLoader.getPlatformClassLoader());
            this.classes = classes;
        }

        @Override
        protected Class<?> findClass(String name) throws ClassNotFoundException {
            ByteArrayOutputStream b = classes.get(name);
            if (b == null) throw new ClassNotFoundException(name);
            return defineClass(name, b.toByteArray(), 0, b.size());
        }
    }

    /** The compiled classes of one of the learner's files. */
    static class Code {
        final String file;
        final Map<String, ByteArrayOutputStream> bytes;
        final List<String> own;
        final Loader loader;

        Code(String file, Map<String, ByteArrayOutputStream> bytes, List<String> own) {
            this.file = file;
            this.bytes = bytes;
            this.own = own;
            this.loader = new Loader(bytes);
        }

        /** The same code, loaded again: every static field has its first value. */
        Code fresh() {
            return new Code(file, bytes, own);
        }

        /** The classes written in this file, the one named like the file first. */
        List<Class<?>> classes() {
            String main = file.replaceAll("^.*/|\\.java$", "");
            List<Class<?>> found = new ArrayList<>();
            try {
                for (String n : own) {
                    Class<?> c = Class.forName(n, false, loader);
                    if (c.getSimpleName().equals(main)) found.add(0, c);
                    else found.add(c);
                }
            } catch (ClassNotFoundException e) {
                throw new IllegalStateException(e);
            }
            return found;
        }

        /** A class by its name, from this file or from one it uses. */
        Class<?> type(String name) {
            try {
                return Class.forName(name, false, loader);
            } catch (ClassNotFoundException e) {
                List<String> have = classes().stream().map(Class::getSimpleName).toList();
                String almost = have.stream().filter(n -> n.equalsIgnoreCase(name)).findFirst().orElse(null);
                throw no(almost != null ? "the class in " + file + " is called " + almost + ", but it should be " + name + ": Java cares about every capital letter."
                        : "could not find the class " + name + " in " + file + ". The classes in that file: " + (have.isEmpty() ? "none" : String.join(", ", have)) + ".");
            }
        }

        /** A method by its name. shape is its first line in the starter file, for the message when it is missing. */
        Fn method(String name, String shape) {
            return new Fn(this, name, shape);
        }

        /** Makes an object: make("Point", 3, 4) is new Point(3, 4). */
        Object make(String type, Object... args) {
            Class<?> c = type(type);
            String call = "new " + type + "(" + list(args) + ")";
            for (Constructor<?> k : c.getDeclaredConstructors()) {
                Object[] given = fit(k, args);
                if (given == null) continue;
                k.setAccessible(true);
                return invoke(call, () -> k.newInstance(given));
            }
            boolean method = Arrays.stream(c.getDeclaredMethods()).anyMatch(m -> m.getName().equals(type));
            String have = Arrays.stream(c.getDeclaredConstructors()).filter(k -> k.getParameterCount() > 0)
                    .map(k -> type + "(" + String.join(", ", Arrays.stream(k.getParameterTypes()).map(Class::getSimpleName).toList()) + ")").reduce((x, y) -> x + ", " + y).orElse("");
            throw no("could not make " + call + ": the class " + type + " has no constructor (or record header) that takes " + kinds(args) + "."
                    + (method ? " There is a method called " + type + ". A constructor has no type in front of its name, not even void: take that word out." : have.isEmpty() ? "" : " It has this one: " + have + "."));
        }
    }

    interface Invoke {
        Object now() throws ReflectiveOperationException;
    }

    static Object invoke(String call, Invoke what) {
        now = call;
        try {
            return what.now();
        } catch (InvocationTargetException e) {
            throw new Threw(call, e.getCause());
        } catch (ExceptionInInitializerError e) {
            throw new Threw(call, e.getCause() == null ? e : e.getCause());
        } catch (ReflectiveOperationException e) {
            throw no("could not call " + call + ": " + e + ".");
        }
    }

    /** One of the learner's methods, found by its name whatever class of the file it is in. */
    static class Fn {
        final Code code;
        final String name;
        final String shape;
        int calls;
        Class<?> answer = Object.class;
        Function<Object, Object> view = got -> got;

        Fn(Code code, String name, String shape) {
            this.code = code;
            this.name = name;
            this.shape = shape;
        }

        String text(Object... args) {
            return name + "(" + list(args) + ")";
        }

        /** What gives compares and shows instead of the answer itself, for example the values inside a record of the learner's. */
        Fn seenAs(Function<Object, Object> view) {
            this.view = view;
            return this;
        }

        private Object look(Object got) {
            return got == null ? null : view.apply(got);
        }

        Object call(Object... args) {
            return on(null, args);
        }

        Object on(Object target, Object... args) {
            Method match = null;
            Object[] given = null;
            boolean seen = false;
            String almost = null;
            for (Class<?> c : target == null ? code.classes() : List.<Class<?>>of(target.getClass())) {
                for (Method m : c.getDeclaredMethods()) {
                    if (m.isSynthetic()) continue;
                    if (m.getName().equalsIgnoreCase(name) && !m.getName().equals(name)) almost = m.getName();
                    if (!m.getName().equals(name)) continue;
                    seen = true;
                    Object[] g = fit(m, args);
                    if (g != null && match == null) {
                        match = m;
                        given = g;
                    }
                }
            }
            if (match == null) {
                throw no(seen ? "the method " + name + " in " + code.file + " cannot be called with " + kinds(args) + ". It should start with: " + shape
                        : almost != null ? "the method in " + code.file + " is called " + almost + ", but it should be " + name + ": Java cares about every capital letter."
                        : "could not find the method " + name + " in " + code.file + ". It should start with: " + shape);
            }
            calls++;
            Capped.SAID.reset();
            answer = match.getReturnType();
            Method m = match;
            Object[] g = given;
            m.setAccessible(true);
            Object self = target != null || Modifier.isStatic(m.getModifiers()) ? target : self(m.getDeclaringClass());
            return invoke(text(args), () -> m.invoke(self, g));
        }

        /** For a method without static, as in the short form of Java 25: Java makes the object by itself, and so does the check. */
        private Object self(Class<?> c) {
            try {
                Constructor<?> k = c.getDeclaredConstructor();
                k.setAccessible(true);
                return invoke("new " + c.getSimpleName() + "()", k::newInstance);
            } catch (NoSuchMethodException e) {
                throw no("the method " + name + " in " + code.file + " is missing the word static. It should start with: " + shape);
            }
        }

        /** Fails the task when the answer is not the wanted one; why adds a sentence for a known slip (or is null). */
        void gives(Object want, Function<Object, String> why, Object... args) {
            String text = text(args);
            Object[] again = copy(args);
            long before = System.nanoTime();
            Object got;
            try {
                got = look(call(args));
            } catch (Threw e) {
                e.want = show(want);
                throw e;
            }
            boolean slow = System.nanoTime() - before > 1_000_000_000L;
            boolean printed = printed(want);
            if (answer == void.class) throw no(name + " gives nothing back: its first line says void. It should start with: " + shape + ", and hand its answer back with return.");
            if (same(got, want)) return;
            if (calls > 1) {
                Fn first = code.fresh().method(name, shape).seenAs(view);
                boolean right;
                try {
                    right = same(first.look(first.call(again)), want);
                } catch (Threw e) {
                    right = false;
                }
                if (right) {
                    throw no(text + " gave " + show(got) + ", but it should be " + show(want) + ". It is right the first time the method runs and wrong after that: "
                            + "a variable outside the method still holds the value of the call before. Make that variable inside the method.", want, got);
                }
            }
            if (printed) {
                throw no(text + " gave " + show(got) + ", but it should be " + show(want) + ". Your code printed the right answer, but it did not give it back: "
                        + "whoever calls a method gets only what comes after return.", want, got);
            }
            if (got instanceof String && (want instanceof Number || want instanceof Boolean)) {
                throw no(text + " gave the text " + show(got) + ", but it should give " + show(want) + ", and that is not a text. The method should start with: " + shape + ".", want, got);
            }
            String more = slip();
            if (more.isEmpty() && why != null) more = why.apply(got);
            if (more.isEmpty() && Slips.has(inside(), "[=!]=\\s*\"\"|\"\"\\s*[=!]=")) more = " == asks whether two texts are one and the same object. To compare what they say, write equals.";
            if (slow && more.isEmpty()) more = " It also took very long: does the loop count in the right direction?";
            throw no(text + " gave " + show(got) + ", but it should be " + show(want) + "." + more, want, got);
        }

        /** One more question to the same method, to tell two slips apart. null when it does not answer. */
        Object ask(Object... args) {
            try {
                return code.fresh().method(name, shape).seenAs(view).call(args);
            } catch (RuntimeException e) {
                return null;
            }
        }

        /** The learner's lines in this method, or an empty text. */
        private String inside() {
            try {
                return body(source(code.file), name);
            } catch (IOException e) {
                return "";
            }
        }

        /** Something in the method that compiles and is not what it looks like, or an empty text. */
        private String slip() {
            return Slips.legal(inside());
        }

        /** Calls the method, which must refuse with this exception; returns what it threw. instead: a sentence for the message. */
        Throwable refuses(Object target, String exception, String instead, Object... args) {
            String text = text(args);
            Object got;
            try {
                got = on(target, args);
            } catch (Threw e) {
                Throwable c = e.getCause();
                if (isA(c, exception)) return c;
                OUT.print(trace(c));
                throw no(text + " stopped with " + name(c) + learnerLine(c.getStackTrace()) + ", but it should throw " + article(exception) + "."
                        + (onPurpose(c) ? " You refuse it already, only with another kind of exception." : instead));
            }
            throw no(text + (answer == void.class ? " was accepted" : " gave " + show(got)) + ", but it should throw " + article(exception) + "." + instead);
        }
    }

    static boolean isA(Throwable e, String type) {
        for (Class<?> c = e.getClass(); c != null; c = c.getSuperclass()) if (c.getSimpleName().equals(type)) return true;
        return false;
    }

    /** True when the learner's own line made this exception with throw: Java itself makes the ones about a wrong position, null, a division or a cast. */
    static boolean onPurpose(Throwable e) {
        StackTraceElement[] trace = e.getStackTrace();
        return trace.length > 0 && isLearners(trace[0]) && !(e instanceof Error) && !(e instanceof ArrayIndexOutOfBoundsException) && !(e instanceof NullPointerException)
                && !(e instanceof ArithmeticException) && !(e instanceof ClassCastException) && !(e instanceof NegativeArraySizeException);
    }

    /** The learner's file as text, without comments and without what stands in quotes. */
    static String source(String file) throws IOException {
        return Files.readString(folder.resolve(file)).replaceAll("(?s)/\\*.*?\\*/", " ").replaceAll("\"(\\\\.|[^\"\\\\\\n])*\"", "\"\"").replaceAll("//.*", " ");
    }

    /** The learner's file as it is, or an empty text. */
    static String raw(String file) {
        try {
            return Files.readString(folder.resolve(file));
        } catch (IOException e) {
            return "";
        }
    }

    /** The text between the braces of a method, or an empty text when it cannot be found. */
    static String body(String source, String method) {
        Matcher m = Pattern.compile("\\b" + method + "\\s*\\([^)]*\\)[^;{}]*\\{").matcher(source);
        if (!m.find()) return "";
        int open = 1;
        int i = m.end();
        while (i < source.length() && open > 0) {
            char c = source.charAt(i++);
            if (c == '{') open++;
            if (c == '}') open--;
        }
        return source.substring(m.end(), i);
    }

    static String article(String type) {
        return ("AEIOUaeiou".indexOf(type.charAt(0)) >= 0 ? "an " : "a ") + type;
    }

    /** Compiles one file of the chapter, and only that one (with the files it uses). */
    static Code code(String file) throws IOException {
        return code(folder, file);
    }

    static final Map<Path, Object> COMPILED = new ConcurrentHashMap<>();

    /** True for a Maven project: its files begin with a package line. */
    static boolean packages;

    /** A file is compiled once; a second task in it gets the same answer without a second copy of the errors in Output. */
    static Code code(Path root, String file) throws IOException {
        Object before = COMPILED.get(root.resolve(file));
        if (before instanceof NotYet n) throw n;
        if (before instanceof Code c) return c.fresh();
        try {
            Code c = compile(root, file);
            COMPILED.put(root.resolve(file), c);
            return c;
        } catch (NotYet n) {
            COMPILED.put(root.resolve(file), n);
            throw n;
        }
    }

    private static Code compile(Path root, String file) throws IOException {
        Path path = root.resolve(file);
        if (!Files.isRegularFile(path)) throw no("could not find " + dir + "/" + file + " in your workspace.");
        Source source = new Source(path);
        JavaCompiler javac = ToolProvider.getSystemJavaCompiler();
        Memory memory = new Memory(javac.getStandardFileManager(null, Locale.ENGLISH, StandardCharsets.UTF_8), source);
        StringWriter said = new StringWriter();
        boolean ok = javac.getTask(said, memory, null, List.of("-sourcepath", root.toString(), "-classpath", root + "/.none", "-proc:none", "-Xdiags:verbose",
                "-Xlint:-options"), null, List.of(source)).call();
        if (!ok) {
            String text = said.toString().replace(root + "/", "");
            echo(text);
            throw no(compileMessage(file, text) + (tryOut(path, text) ? " That line is in main, where you try things out: repair it or take it out." : "")
                    + " The whole message is in Output." + theLine(text));
        }
        Code code = new Code(file, memory.classes, memory.own);
        for (Class<?> c : code.classes()) {
            if (!packages && !c.getPackageName().isEmpty()) {
                throw no(file + " begins with a package line (package " + c.getPackageName() + ";). The files of this chapter are in no package, so Java refuses to run it like that. Delete that line.");
            }
        }
        return code;
    }

    static final Pattern ERROR = Pattern.compile("(?m)^(?:\\S*/)?([^/\\s]+\\.java):(\\d+): error: (.*)$");

    /** In these files main is the task itself. In all others it is the place where a learner tries things out. */
    static final Set<String> MAIN_IS_THE_TASK = Set.of("Hello.java", "FixMe.java", "Summary.java", "App.java");

    /** The source line javac shows under its first message, or an empty text. */
    static String shownLine(String text) {
        Matcher m = ERROR.matcher(text);
        if (!m.find() || m.group(3).contains("reached end of file")) return "";
        Matcher shown = Pattern.compile("\\R(.*)\\R\\s*\\^").matcher(text).region(m.end(), text.length());
        return shown.lookingAt() ? shown.group(1).strip() : "";
    }

    /** " The line is: int x = 3": that line, to end our own message with. */
    static String theLine(String text) {
        String line = shownLine(text);
        return line.length() < 4 ? "" : " The line is: " + (line.length() > 80 ? line.substring(0, 80) + "..." : line);
    }

    /** True when the first error of a file stands inside its main, and main is not the task. */
    static boolean tryOut(Path path, String text) throws IOException {
        Matcher m = ERROR.matcher(text);
        if (!m.find() || !m.group(1).equals(path.getFileName().toString()) || MAIN_IS_THE_TASK.contains(m.group(1)) || m.group(3).contains("reached end of file") || m.group(3).startsWith("'void' type")) return false;
        List<String> lines = Files.readString(path).lines().toList();
        boolean inside = false;
        int open = 0;
        for (int i = 0; i < Integer.parseInt(m.group(2)) - 1 && i < lines.size(); i++) {
            String line = lines.get(i).replaceAll("\"(\\\\.|[^\"\\\\])*\"|'(\\\\.|[^'\\\\])'|//.*", "");
            if (!inside && line.matches(".*\\bvoid\\s+main\\s*\\(.*")) {
                inside = true;
                open = 0;
            }
            if (!inside) continue;
            open += (int) (line.chars().filter(c -> c == '{').count() - line.chars().filter(c -> c == '}').count());
            if (open <= 0 && line.contains("}")) inside = false;
        }
        return inside;
    }

    /** The first error of a compile, in a few short sentences, from javac's own text. */
    static String compileMessage(String file, String text) {
        Matcher m = ERROR.matcher(text);
        if (!m.find()) return file + " does not compile yet.";
        String first = (m.group(3).length() > 150 ? m.group(3).substring(0, 150) + "..." : m.group(3)).replaceAll(";$", "");
        String hint = "";
        String line = shownLine(text);
        Matcher next = ERROR.matcher(text);
        String own = text.substring(m.end(), next.find(m.end()) ? next.start() : text.length());  // javac's lines about this first error
        Matcher sym = Pattern.compile("(?m)^\\s+symbol: +(.*)$").matcher(text);
        if (first.equals("cannot find symbol") && sym.find(m.end())) {
            first += " (" + sym.group(1) + ")";
            Matcher at = Pattern.compile("\\R\\s+location: +(?:variable (\\w+) of type|class|interface) (.*)").matcher(text).region(sym.end(), text.length());
            boolean placed = at.lookingAt();
            String it = placed && at.group(1) != null ? at.group(1) : "";
            hint = Slips.inLine(first, line, m.group(1));
            if (hint.isEmpty() && placed) hint = placeHint(sym.group(1), it, at.group(2));
            if (hint.isEmpty()) hint = newHint(file, sym.group(1), line);
            if (hint.isEmpty()) hint = ownerHint(file, sym.group(1), line);
            if (hint.isEmpty() && it.isEmpty()) hint = Slips.below(m.group(1), Integer.parseInt(m.group(2)), sym.group(1));
            if (hint.isEmpty() && it.isEmpty()) hint = bracesHint(file, sym.group(1));
            if (hint.isEmpty() && (placed || sym.group(1).startsWith("class "))) hint = Slips.name(m.group(1), Integer.parseInt(m.group(2)), sym.group(1), it, placed ? at.group(2) : "", line);
            if (hint.isEmpty() && sym.group(1).matches("variable [a-z]\\w*") && line.matches(sym.group(1).substring("variable ".length()) + "\\s*=[^=].*")) {
                hint = " The first time, a variable needs its type in front of its name, like int " + sym.group(1).substring("variable ".length()) + ".";
            }
        }
        if (hint.isEmpty()) hint = Slips.inLine(first, line, m.group(1));
        if (hint.isEmpty()) hint = slipHint(first, line, own, text);
        Matcher split = Pattern.compile("(?!return |throw |else |case |new )(?:final )?[\\w<>\\[\\]]+ ([a-z]\\w*) (\\w+)\\s*[=;].*").matcher(line);
        if (first.contains("';' expected") && split.matches()) {
            hint = " A name cannot have a space in it: " + split.group(1) + " " + split.group(2) + " has to be one word, for example " + split.group(1)
                    + split.group(2).substring(0, 1).toUpperCase() + split.group(2).substring(1) + ".";
        }
        return m.group(1) + " does not compile yet. Line " + m.group(2) + ": " + first + "." + (hint.isEmpty() ? compileHint(first) : hint);
    }

    /** What to write instead, when a list is treated like an array, an array like a String, and so on. type is javac's own word for what stands in front of the dot. */
    static String placeHint(String symbol, String name, String type) {
        String it = name.isEmpty() ? "That" : name;
        String dot = name.isEmpty() ? "" : name + ".";
        boolean length = symbol.equals("variable length") || symbol.equals("method length()");
        boolean size = symbol.equals("variable size") || symbol.equals("method size()");
        boolean get = symbol.startsWith("method get(");
        String what = symbol.replaceAll("^(method|variable|class) |[^\\w].*$", "");
        boolean call = symbol.startsWith("method ");
        if (call && type.matches("\\w*(List|Set|Collection)<.*") && STATIONS.contains(what)) {
            return " A list has no " + what + " of its own. First call stream() on it, then " + what + ".";
        }
        if (call && type.matches("\\w*Map<.*") && (STATIONS.contains(what) || what.equals("stream"))) {
            return " A map has no " + what + " of its own. Take its entries first: entrySet().stream().";
        }
        if (call && type.startsWith("Stream<") && (what.equals("thenComparing") || what.equals("reversed"))) {
            return " " + what + " belongs to the comparator, not to the stream: it goes inside the brackets of sorted( ).";
        }
        if (!call && type.equals("String") && Set.of("isEmpty", "isBlank", "strip", "trim", "toUpperCase", "toLowerCase").contains(what)) {
            return " " + what + "() is a method: write it with brackets.";
        }
        if (!call && type.matches("Integer|Double|Long") && what.equals("sum")) return " To hand over a method, write two colons: " + type + "::sum.";
        if (call && what.matches("get[A-Z]\\w*") && isRecord(type)) {
            String value = what.substring(3, 4).toLowerCase() + what.substring(4);
            return " " + type + " is a record: its getters have the plain names of its values, so " + value + "() and not " + what + "().";
        }
        if (!call && type.matches("[A-Z]\\w*") && hasMethod(type, what)) return " " + what + "() is a method: write it with brackets.";
        if (type.equals("Object") && !name.isEmpty()) {
            return " Java does not know what " + name + " is here. In front of thenComparing or reversed, write a method reference (String::length) instead of a lambda.";
        }
        if (type.matches("(Array|Linked)?List<.*") && length) {
            return " " + it + " is a list, not an array: " + dot + "size() says how many items it has, and " + dot + "get(i) gives the one at position i.";
        }
        if (type.matches("\\w*(List|Set|Map|Collection)<.*") && (length || size)) return " " + dot + "size(), with brackets, says how many items it has.";
        if (type.equals("String") && length) return " For a String, length() is a method: write it with brackets.";
        if (type.equals("String") && size) return " A String has no size: length(), with brackets, says how long it is.";
        if (type.equals("String") && get) return " A String has no get: charAt(i) gives the character at position i.";
        if (type.endsWith("[]") && length) return " An array has length without brackets. (A String has length() with them.)";
        if (type.endsWith("[]") && size) return " An array has no size: length, without brackets, says how many items it has.";
        if (type.endsWith("[]") && get) return " An array has no get: write the position in square brackets after its name, like " + (name.isEmpty() ? "numbers" : name) + "[i].";
        return "";
    }

    /** The methods of a stream that beginners look for on the list itself. */
    static final Set<String> STATIONS = Set.of("filter", "map", "mapToInt", "sorted", "limit", "collect", "toList", "findFirst", "count", "distinct", "reduce", "anyMatch", "allMatch");

    /** Does the file of this type have a method of that name? */
    static boolean hasMethod(String type, String name) {
        try {
            return folder != null && !name.isEmpty() && Files.isRegularFile(folder.resolve(type + ".java")) && Pattern.compile("\\w " + name + "\\s*\\(\\s*\\)").matcher(source(type + ".java")).find();
        } catch (IOException e) {
            return false;
        }
    }

    static boolean isRecord(String type) {
        Path file = folder == null ? null : folder.resolve(type.replaceAll("\\W.*", "") + ".java");
        try {
            return file != null && Files.isRegularFile(file) && Files.readString(file).contains("record " + type + "(");
        } catch (IOException e) {
            return false;
        }
    }

    /** throw IllegalArgumentException("...") without new: Java looks for a method of that name. */
    static String newHint(String file, String symbol, String line) {
        Matcher m = Pattern.compile("method ([A-Z]\\w*)\\(.*").matcher(symbol);
        if (!m.matches() || line.contains("." + m.group(1) + "(")) return "";
        String name = m.group(1);
        boolean known = name.endsWith("Exception") || IMPORTS.containsKey(name);
        try {
            Path own = folder.resolve(file);
            known = known || Files.isRegularFile(folder.resolve(name + ".java"))
                    || Files.isRegularFile(own) && Pattern.compile("\\b(class|record) " + name + "\\b").matcher(Files.readString(own)).find();
        } catch (IOException e) {
            // then we only know the names above
        }
        if (Slips.has(Slips.text(name + ".java"), "\\benum\\s+" + name + "\\b")) return " " + name + " is an enum, and its values are there already: " + name + ".valueOf( ) finds the one with that name.";
        return known ? " " + name + " is a class. To make an object of it, write new in front of it." : "";
    }

    /** readTotals(...) without the name of the class it belongs to. */
    static String ownerHint(String file, String symbol, String line) {
        Matcher m = Pattern.compile("method (\\w+)\\(.*").matcher(symbol);
        if (folder == null || !m.matches() || line.contains("." + m.group(1) + "(")) return "";
        try (var all = Files.list(folder)) {
            for (Path p : all.filter(f -> f.toString().endsWith(".java") && !f.endsWith(file)).sorted().toList()) {
                String type = p.getFileName().toString().replace(".java", "");
                if (Pattern.compile("\\bstatic [^;{}()=]*\\b" + m.group(1) + "\\s*\\(").matcher(source(p.getFileName().toString())).find()) {
                    return " " + m.group(1) + " belongs to the class " + type + ": write " + type + " and a dot in front of it.";
                }
            }
        } catch (IOException e) {
            return "";
        }
        return "";
    }

    /** A variable that is made inside other braces, for example those of a try or of another method. */
    static String bracesHint(String file, String symbol) {
        if (!symbol.matches("variable [a-z]\\w*")) return "";
        String name = symbol.substring("variable ".length());
        try {
            boolean made = Files.isRegularFile(folder.resolve(file)) && Pattern.compile("\\b(?!return\\b|throw\\b|else\\b)\\w[\\w<>\\[\\], ]* +" + name + "\\s*(=[^=]|;|:)").matcher(source(file)).find();
            return made ? " " + name + " is made inside other braces, and it lives only there. Make it before those braces begin. If they belong to another method, call that method." : "";
        } catch (IOException e) {
            return "";
        }
    }

    /** Slips that javac describes in words a beginner cannot read. line: the source line it shows; own: its lines about this error; all: its whole text. */
    static String slipHint(String first, String line, String own, String all) {
        if (line.matches("[^\"]*=<[^\"]*")) return " Smaller or equal is written <=, with the = last.";
        if (first.contains("cannot override")) {
            return own.contains("return type") ? " What replaces a method from above gives back the same type as that one: hashCode an int, toString a String, equals a boolean."
                    : own.contains("weaker access") ? " What replaces a method from above stays public: write public in front of it." : "";
        }
        if (first.startsWith("unexpected type")) {
            return own.contains("required: reference") ? " A class goes between angle brackets: Integer for int, Double for double."
                    : " One = stores a value, and what is on its left cannot hold one. To compare, write ==.";
        }
        Matcher op = Pattern.compile("bad operand types for binary operator '(.+)'").matcher(first);
        if (op.find()) {
            Matcher kinds = Pattern.compile("first type: +(.*)\\R\\s*second type: +(.*)").matcher(own);
            String a = kinds.find() ? kinds.group(1) : "";
            String b = a.isEmpty() ? "" : kinds.group(2);
            String sign = op.group(1);
            if (sign.matches("[<>]=?") && a.equals("boolean")) return " Java compares two values at a time. Ask two questions and join them with &&, like x >= 0 && x <= 100.";
            if (sign.equals("^")) return " ^ does not mean \"to the power of\" in Java: write d * d, or Math.pow(d, 2).";
            if (sign.matches("&&|\\|\\|")) return " " + sign + " joins two questions, and each of them is true or false.";
            if (sign.matches("[=!]=") && (a.equals("char") && b.equals("String") || a.equals("String") && b.equals("char"))) return " One character goes in single quotes, like 'a'.";
            if (sign.matches("[-+*/%]") && (a.equals("boolean") || b.equals("boolean"))) return " true and false are not numbers. Ask with an if, and do the sum inside it.";
            if (sign.matches("-|[<>]=?") && a.equals("String") && b.equals("String")) return " Two texts have no bigger, no smaller and no difference. Compare their lengths, or ask one of them with compareTo.";
            if ((a + " " + b).matches(".*\\bList<.*")) return " One side is a whole list. Take one item of it: in a loop, or in a lambda with a name and an arrow.";
            if (sign.matches("[-*/%]|[<>]=?") && (a.equals("String") || b.equals("String"))) return " A text is not a number, even when it is made of digits: Integer.parseInt turns it into one.";
            String object = a.matches("[A-Z]\\w*") && !a.matches("String|Integer|Double|Long|Object") ? a : b.matches("[A-Z]\\w*") && !b.matches("String|Integer|Double|Long|Object") ? b : "";
            if (sign.matches("[-+*/%]|[<>]=?") && !object.isEmpty()) return " " + article(object) + " is not a number. Ask the object for the number that you need, with one of its methods.";
            if (a.equals("Object") || b.equals("Object")) return " Java does not know what is in there: name the types in angle brackets, like Map<String, Integer>.";
        }
        if (first.startsWith("char cannot be dereferenced") && line.contains(".equals(")) return " A char has no methods. Compare it with ==, and write the other one in single quotes, like 'a'.";
        if (first.startsWith("char cannot be dereferenced") && line.contains(".toLowerCase(") && !Slips.has(line, "charAt\\([^()]*\\)\\.toUpperCase")) return " A char has no methods. Give it to Character.toLowerCase( ), and you get the small letter back.";
        if (first.startsWith("char cannot be dereferenced")) return " A char has no methods. Take the letter as a text, with substring(0, 1), or use Character.toUpperCase( ).";
        Matcher plain = Pattern.compile("(int|double|long|boolean) cannot be dereferenced").matcher(first);
        if (plain.find() && line.contains(".equals(")) return " A plain " + plain.group(1) + " has no methods. Compare it with ==.";
        if (plain.find(0) && line.contains(".toString(")) return " A plain " + plain.group(1) + " has no methods. String.valueOf( ) makes a text of it.";
        if (plain.find(0)) return " A plain " + plain.group(1) + " is not an object: it has no methods, so nothing can follow it with a dot.";
        if (first.startsWith("unclosed character literal")) return " A text goes in double quotes. Single quotes are for exactly one character.";
        if (first.startsWith("'(' expected")) {
            if (line.contains("catch")) return " catch wants to know what it should catch: catch (NumberFormatException e).";
            Matcher word = Pattern.compile("\\b(if|while|for|switch)\\b").matcher(line);
            if (word.find()) return " Round brackets belong around what follows " + word.group(1) + ".";
        }
        if (first.startsWith("not a statement")) {
            if (line.matches(".*\\belse\\s*\\(.*")) return " else has no question of its own. For one more question, write else if ( ).";
            if (line.contains("->") && line.contains("{")) return " In braces, the body of a lambda needs a return and a semicolon. Without the braces it is just one expression.";
            return " That line works something out and does nothing with the answer: store it, return it or print it.";
        }
        if (first.startsWith("illegal start of expression")) {
            if (line.startsWith("throws ")) return " Inside a method the word is throw. throws belongs only in its first line.";
            if (line.contains("=>")) return " Java has no =>. Larger or equal is written >=, and the arrow of a lambda is ->.";
            if (line.matches(".*[=!]=\\s*\\[\\s*\\].*")) return " Java has no [] for an empty array: ask whether its length is 0.";
            if (line.matches(".*[^=!<>]=\\s*\\[.*")) return " Java writes the values of a new array in braces: {1, 2, 3}.";
            if (line.matches("(public|private|static)\\b.*")) return " A method cannot go inside another one: is a closing } missing in the method above?";
        }
        if (first.startsWith("'void' type not allowed")) return " That method gives nothing back (its first line says void), so there is nothing to print. Let it return its answer.";
        if (first.startsWith("invalid compact constructor")) {
            return own.contains("return") ? " A compact constructor cannot end early with return. To refuse a value, throw an exception." : own.contains("throws") ? " A compact constructor has no throws in its first line." : "";
        }
        if (first.startsWith("unreported exception Exception") && line.contains("throw new Exception")) {
            return " Exception is the general kind, and Java wants every caller to deal with it. Throw the kind that the task names.";
        }
        if (first.startsWith("array dimension missing")) return " Say how many slots the new array has: new int[numbers.length].";
        if (first.startsWith("unreachable statement")) return " Java can never get to that line: the line above it always ends the method. (Is there a semicolon right after the brackets of an if?)";
        if (first.startsWith("'else' without 'if'")) return " Exactly one } comes before else, the one that closes the if. Is it missing there, or is there one too many? Or is there a semicolon right after the brackets of the if?";
        if (first.startsWith("'try' without")) return " After the closing } of try comes catch (NumberFormatException e) { }.";
        if (first.contains("is never thrown in body of corresponding try statement")) return " Nothing inside this try can throw that exception: the risky line belongs between its braces.";
        if (first.contains("local variables referenced from a lambda expression")) return " A lambda may read a variable of its method only if that variable never changes. To count or to add up, a stream has count() and sum().";
        if (first.startsWith("Out has private access in System")) return " Java cares about capital letters: it is System.out, with a small o.";
        if (first.contains("has private access in")) return " private: only code inside that class may touch it. From outside, ask with one of its methods.";
        if (first.startsWith("no suitable constructor found")) return " No constructor of that class takes these values: compare the brackets of the call with the brackets of the constructors.";
        if (first.startsWith("no suitable method found for assertThrows(")) return " JUnit has to make the call itself, so hand it over as a lambda: write () -> in front of it.";
        if (first.matches("no suitable method found for assertEquals\\([^,]*\\)")) return " assertEquals wants two values: first the one you expect, then the call.";
        if (first.startsWith("no suitable method found for comparing(")) return " comparing wants to know a method, not an answer: String::length, with two colons and without brackets.";
        if (first.startsWith("no suitable method found for add(")) return " The type in the angle brackets says what may go in, and this is something else.";
        if (first.startsWith("for-each not applicable to expression type")) {
            return own.contains("found:    String") ? " This loop walks through an array or a list, and a text is neither. text.toCharArray() makes an array of its characters."
                    : own.contains("found:    int") ? " This loop walks through an array or a list, and a number is neither. To count up to it, write for (int i = 0; i < n; i++)."
                    : own.matches("(?s).*found: +\\w*Map<.*") ? " This loop walks through an array or a list. A map has keySet() for its keys and entrySet() for its pairs." : "";
        }
        if (first.matches("no suitable method found for print(ln)?\\(.*,.*")) return " println takes one thing. Put two pieces together with a + between them.";
        if (first.startsWith("no suitable method found for round(")) return " Math.round takes one number and gives a whole one. To keep decimals, multiply before it, and divide after it.";
        String type = conversion(first, line, all);
        if (!type.isEmpty()) return type;
        if (first.contains("cannot be applied to given types")) {
            if (first.startsWith("method sort in interface List")) return " sort wants to know the order: Comparator.naturalOrder() or Comparator.reverseOrder().";
            if (own.contains("bad return type in lambda expression")) {
                return own.contains("boolean cannot be converted to int") ? " A comparator answers with a number (negative, 0 or positive), not with true or false."
                        : own.contains("cannot be converted to boolean") ? " This lambda has to answer with true or false." : "";
            }
            if (first.startsWith("method contains in class String") && own.matches("(?s).*found: +char\\b.*")) {
                return " contains wants a text, and this is one single character. indexOf takes a character: it gives its position, or -1 when it is not there.";
            }
            Matcher call = Pattern.compile("required: +([\\w<>, ]{1,40})\\R\\s*found: +([\\w<>, ]{1,40})\\R").matcher(own);
            if (call.find()) return " It wants " + call.group(1).replace(",", ", ") + ", and this call gives it " + call.group(2).replace(",", ", ") + ".";
        }
        Matcher object = Pattern.compile("non-static (method|variable|record component) (\\w+).*").matcher(first);
        if (object.matches()) {
            String name = object.group(2) + (object.group(1).equals("method") ? "()" : "");
            Matcher plan = Pattern.compile("\\b([A-Z]\\w*)\\." + object.group(2) + "\\b").matcher(line);
            if (plan.find()) return " " + name + " belongs to one object, not to the class " + plan.group(1) + ". For your own object write just " + name + ", for another one its name in front: other." + name + ".";
            if (!object.group(1).equals("method")) return " " + name + " belongs to one object, and a method with static in its first line has none of its own. Take the word static out there, or make an object with new and ask that one.";
            return " Is the word static missing in the first line of that method? Or does it belong to one object? Then call it on that object, with a dot.";
        }
        Matcher again = Pattern.compile("variable (\\w+) might not have been initialized").matcher(first);
        if (again.find() && line.matches("(final )?[\\w<>\\[\\]]+ " + again.group(1) + " = .*\\b" + again.group(1) + "\\b.*")) {
            return " The type in front makes a new variable. If you mean the " + again.group(1) + " that is there already, leave the type out.";
        }
        if (first.startsWith("')' or ',' expected")) {
            if (line.matches(".*;\\s*\\)+\\s*;?")) return " The semicolon comes last, after the closing bracket.";
            if (line.matches(".*\\bprint(ln)?\\([^\"]*")) return " A text goes in double quotes, and a + goes between two pieces.";
            if (plusMissing(line)) return " Is a + missing? Java puts the pieces of a text together with + between them.";
        }
        if (first.contains("';' expected")) {
            if (line.matches("for ?\\([^;]*,.*")) return " The three parts of a for loop are kept apart by semicolons, not by commas.";
            if (line.matches(".*;\"?\\)")) return " The semicolon comes last, after the closing bracket. Inside the quotes it is only text.";
            if (plusMissing(line)) return " Is a + missing? Java puts the pieces of a text together with + between them.";
            if (line.matches("return \\w+, *\\+.*")) return " A text goes in double quotes.";
            if (line.matches("return [\\w.()]+, *[\\w.()]+;?")) return " A method gives back one thing. For two, make one object that holds both.";
        }
        if (first.contains("<identifier> expected") && line.matches(".*\\w+ \\w+ ?\\(\\w+( *, *\\w+)*\\) *(throws \\w+ *)?\\{.*")) return " Every parameter needs its type in front of its name, like (String name).";
        if (first.contains("(class string)")) return " Java cares about capital letters: the type is called String.";
        if (first.contains("(class bool)")) return " In Java that type is called boolean.";
        if (first.contains("(class Int)")) return " The type of a whole number is int, in small letters.";
        if (first.contains("(variable True)") || first.contains("(variable False)")) return " Java writes true and false in small letters.";
        if (first.contains("(variable None)")) return " Java's word for nothing is null.";
        if (first.matches(".*\\(variable [A-Z]\\w*Exception\\)")) return " To hand over the class itself, write .class after its name.";
        return "";
    }

    /** A text in quotes with a name right beside it, as in "Hello, " name or name "!". */
    static boolean plusMissing(String line) {
        String bare = line.replaceAll("\"(\\\\.|[^\"\\\\])*\"", "\"\"").replaceAll("\\b(return|case|else|yield)\\b", "");
        return bare.matches(".*\"\"\\s*[\\w(].*") || bare.matches(".*[\\w)]\\s*\"\".*");
    }

    /** "incompatible types: A cannot be converted to B", for the pairs that beginners meet. */
    static String conversion(String first, String line, String all) {
        if (!first.startsWith("incompatible types: ")) return "";
        String t = first.substring("incompatible types: ".length());
        if (t.startsWith("unexpected return value")) return " The first line of that method says void: it gives nothing back, so no value can follow return.";
        if (t.startsWith("void cannot be converted")) return " That method gives nothing back (void), so there is nothing to store or to return. Call it on a line of its own.";
        if (t.matches("(Int)?Stream(<.*>)? cannot be converted to List<.*")) return " That is still a stream. End it with toList(), and you get a list.";
        if (t.matches("no instance.*Stream<\\w+> conforms to (double|int|long|Double|Integer|Long)")) return " That is still a stream, and one number belongs here. mapToDouble( ) makes a stream of numbers, and sum() adds them up.";
        if (t.startsWith("List<Boolean> cannot be converted to List<")) return " map turned every item into true or false. To keep some items and drop the others, use filter.";
        if (t.matches("List<(Map\\.)?Entry<.*")) return " These are still entries, a key and a value each: .map(Map.Entry::getKey) turns every entry into its key.";
        if (t.startsWith("char cannot be converted to String")) return " Single quotes make a char. A text goes in double quotes, also when it is one letter long.";
        if (t.matches("(int|long|double|char|String) cannot be converted to boolean")) {
            if (line.matches("(final )?boolean \\w+ ?=.*")) return " A boolean holds true or false, and nothing else.";
            if (!line.matches(".*[^=!<>]=[^=].*")) return " A condition is a question, and its answer is true or false.";
            return t.startsWith("String") ? " One = stores a value. To compare two texts, write one.equals(other)." : " One = stores a value. To compare, write ==.";
        }
        if (t.matches("(\\S+)\\[\\] cannot be converted to \\1")) return " That is a whole array, and one single value belongs here.";
        if (t.matches("String cannot be converted to (int|long|double)")) {
            return all.matches("(?s).*array required, but \\w*Map<.*") ? " Square brackets are for arrays. A map has get(key) and put(key, value)."
                    : " That is a text, and a number belongs here.";
        }
        if (t.matches("(int|long|double) cannot be converted to String")) return " That is a number, and a text belongs here.";
        return "";
    }

    static final Map<String, String> IMPORTS = imports();

    static Map<String, String> imports() {
        Map<String, String> all = new LinkedHashMap<>();
        for (String c : "List ArrayList LinkedList Map HashMap TreeMap LinkedHashMap Set HashSet TreeSet LinkedHashSet Collection Iterator Queue Deque ArrayDeque Comparator Collections Arrays Objects Scanner Optional Random".split(" ")) all.put(c, "java.util");
        for (String c : "Files Path Paths NoSuchFileException".split(" ")) all.put(c, "java.nio.file");
        for (String c : "Collectors Stream IntStream".split(" ")) all.put(c, "java.util.stream");
        for (String c : "Function Predicate Supplier".split(" ")) all.put(c, "java.util.function");
        for (String c : "LocalDate LocalTime LocalDateTime".split(" ")) all.put(c, "java.time");
        all.put("ChronoUnit", "java.time.temporal");
        all.put("IOException", "java.io");
        return all;
    }

    /** One plain sentence about the usual compile errors of a beginner. text is javac's own message. */
    static String compileHint(String text) {
        if (text.contains("';' expected")) return " An instruction ends with a semicolon.";
        if (text.contains("package system does not exist")) return " Java cares about capital letters: the name is System.";
        if (text.contains("(variable length)") || text.contains("(method length()")) return " A String has length() with brackets, an array has length without them, and a list has size().";
        if (text.contains("array required, but")) {
            return text.matches(".*but \\w*List<.*") ? " That is a list, not an array: where you have [i], write .get(i)."
                    : text.contains("but String found") ? " A String is not an array: charAt(i) gives the character at position i."
                    : text.matches(".*but \\w*Map<.*") ? " A map is not an array: get(key) gives the value that belongs to a key." : "";
        }
        if (text.contains("cannot access ")) return " The file with that name is there, but the class or the interface is not in it yet.";
        if (text.contains("is abstract; cannot be instantiated")) return " It is only a promise, so nothing can be made from it with new. Make an object of a class that keeps the promise.";
        if (text.contains("cannot have body")) return " A promise in an interface has no braces: after the brackets comes a semicolon.";
        if (text.contains("cannot assign a value to final variable")) return " A final variable keeps its first value. (In a record's compact constructor, leave out this. in front of the name: Java stores the values at the end.)";
        Matcher check = Pattern.compile("\\(method (assert\\w+)\\(").matcher(text);
        if (text.contains("cannot find symbol") && check.find()) return " Its import is missing at the top of the file: import static org.junit.jupiter.api.Assertions." + check.group(1) + ";";
        if (text.contains("cannot find symbol") && text.contains("(class Test)")) return " Its import is missing at the top of the file: import org.junit.jupiter.api.Test;";
        // A class is a "class" where a type stands, a "variable" in front of a dot (Objects.hash), and a "package" in Map.Entry.
        Matcher m = Pattern.compile("cannot find symbol \\((?:class|variable) (\\w+)\\)|package (\\w+) does not exist").matcher(text);
        if (m.find()) {
            String name = m.group(1) == null ? m.group(2) : m.group(1);
            if (IMPORTS.containsKey(name)) return " Its import is missing at the top of the file: import " + IMPORTS.get(name) + "." + name + ";";
        }
        if (text.contains("thenComparing(Comparator<Entry<")) return " Tell Java the types up front: Map.Entry.<String, Integer>comparingByValue().";
        if (text.contains("cannot implement")) return " Every method of an interface is public: write public in front of it.";
        if (text.matches(".*cannot find symbol \\(class [A-Z]\\).*")) return " That letter is a blank which the method has to announce: write it in angle brackets, like <T>, in front of what comes back.";
        if (text.contains("cannot find symbol")) return " Java does not know that name here: look at its spelling, its capital letters, and at the braces it was made in.";
        if (text.contains("missing return statement")) return " There is a way through the method that ends without a return.";
        if (text.contains("possible lossy conversion")) return " The value on the right does not fit into the type on the left.";
        if (text.contains("reached end of file while parsing")) return " A closing } is missing.";
        if (text.contains("might not have been initialized")) return " Give that variable a first value.";
        if (text.contains("already defined")) return " That name is taken. To use the same variable again, leave out its type.";
        if (text.contains("unreported exception")) return " Catch it, or write throws in the first line of the method.";
        if (text.contains("non-static")) return " The word static is missing in the method's first line.";
        if (text.contains("illegal character")) return " Quotes copied from a document are other characters: type them on your keyboard.";
        if (text.contains("unclosed string literal")) return " A text is missing its closing quote.";
        if (text.contains("method does not override or implement")) {
            return " @Override says that this method keeps a promise, or replaces a method from above, and Java finds none of that name there. Is its name misspelt, or a capital letter wrong? Or is implements missing after the name of the class?";
        }
        if (text.contains("no interface expected here")) return " A class extends another class, and it implements an interface: that is the word you want here.";
        if (text.contains("interface expected here")) return " Only an interface can come after implements.";
        if (text.contains("does not override abstract method")) return " The class must keep every promise of its interface: the same name, the same brackets, and the same type in front.";
        if (text.contains("<identifier> expected")) return " Java wanted a name there. Is that line outside every method? Instructions belong inside one, between its { and its }.";
        if (text.contains("class, interface") || text.contains("'module' or 'open' expected")) return " That line is outside every method. Is there one } too many above it? Instructions belong inside a method, between its { and its }.";
        return "";
    }

    // ---------- fitting values, comparing, showing ----------

    /** The arguments as the method wants them (an int also fits a long or a double), or null when they do not fit. */
    static Object[] fit(Executable m, Object[] args) {
        Class<?>[] types = m.getParameterTypes();
        if (types.length != args.length) return null;
        Object[] out = new Object[args.length];
        for (int i = 0; i < args.length; i++) {
            Object a = args[i];
            Class<?> t = types[i];
            if (a instanceof Number n && !(a instanceof Double && (t == int.class || t == long.class || t == Integer.class || t == Long.class))) {
                if (t == int.class || t == Integer.class) out[i] = n.intValue();
                else if (t == long.class || t == Long.class) out[i] = n.longValue();
                else if (t == double.class || t == Double.class) out[i] = n.doubleValue();
                else if (t == float.class || t == Float.class) out[i] = n.floatValue();
                else if (t.isInstance(a)) out[i] = a;
                else return null;
            } else if (a == null) {
                if (t.isPrimitive()) return null;
            } else if (t == boolean.class && a instanceof Boolean || t == char.class && a instanceof Character) {
                out[i] = a;
            } else if (t.isInstance(a)) {
                out[i] = a;
            } else {
                return null;
            }
        }
        return out;
    }

    static Object[] copy(Object[] args) {
        Object[] out = args.clone();
        for (int i = 0; i < out.length; i++) {
            if (out[i] instanceof int[] a) out[i] = a.clone();
            else if (out[i] instanceof ArrayList<?> l) out[i] = new ArrayList<>(l);
        }
        return out;
    }

    static boolean same(Object a, Object b) {
        if (a == b) return true;
        if (a == null || b == null) return false;
        if (a instanceof Number x && b instanceof Number y) {
            boolean whole = !(a instanceof Double || a instanceof Float || b instanceof Double || b instanceof Float);
            return whole ? x.longValue() == y.longValue() : x.doubleValue() == y.doubleValue();
        }
        if (a instanceof int[] x && b instanceof int[] y) return Arrays.equals(x, y);
        if (a instanceof List<?> x && b instanceof List<?> y) {
            if (x.size() != y.size()) return false;
            for (int i = 0; i < x.size(); i++) if (!same(x.get(i), y.get(i))) return false;
            return true;
        }
        if (a instanceof Map<?, ?> x && b instanceof Map<?, ?> y) {
            if (!x.keySet().equals(y.keySet())) return false;
            for (Object k : x.keySet()) if (!same(x.get(k), y.get(k))) return false;
            return true;
        }
        return a.equals(b);
    }

    static String show(Object o) {
        if (o == null) return "null";
        if (o instanceof String s) return "\"" + s.replace("\t", "\\t").replace("\n", "\\n") + "\"";
        if (o instanceof int[] a) return Arrays.toString(a);
        if (o instanceof Path p) return p.getFileName().toString();  // the check's own small files: their folder says nothing to a learner
        // An empty text or spaces at an end cannot be seen without quotes.
        if (o instanceof List<?> l && l.stream().anyMatch(x -> x instanceof String s && !s.equals(s.strip()) || "".equals(x))) return "[" + list(l.toArray()) + "]";
        return String.valueOf(o);
    }

    static String list(Object... args) {
        return String.join(", ", Arrays.stream(args).map(L::show).toList());
    }

    static String kinds(Object... args) {
        if (args.length == 0) return "nothing";
        return String.join(", ", Arrays.stream(args).map(a -> a instanceof Integer ? "a whole number" : a instanceof Double ? "a double" : a instanceof String ? "a String"
                : a instanceof int[] ? "an int[]" : a instanceof List ? "a List" : a instanceof Boolean ? "a boolean" : a instanceof Path ? "a Path" : "a " + a.getClass().getSimpleName()).toList());
    }

    // ---------- naming what went wrong ----------

    static String name(Throwable e) {
        String m = e.getMessage();
        if (e instanceof ClassCastException && m != null) m = m.replaceAll(" \\(.*", "").replaceAll("class \\S*\\$Proxy\\d+", "this object");  // the rest is about modules and loaders
        return e.getClass().getSimpleName() + (m == null ? "" : ": " + (m.length() > 200 ? m.substring(0, 200) + "..." : m));
    }

    /** " (Loops.java line 7)": the first line of the learner's own code in a stack trace. */
    static String learnerLine(StackTraceElement[] trace) {
        for (StackTraceElement s : trace) {
            if (s.getFileName() != null && s.getLineNumber() > 0 && isLearners(s)) return " (" + s.getFileName() + " line " + s.getLineNumber() + ")";
        }
        return "";
    }

    static boolean isLearners(StackTraceElement s) {
        return s.getClassLoaderName() == null && s.getModuleName() == null && !s.getClassName().startsWith("L$") && !s.getClassName().equals("L")
                && !s.getClassName().equals("T") && !s.getClassName().startsWith("Check") && !s.getMethodName().equals("valueOf");  // valueOf: Java writes it for an enum
    }

    /** The stack trace a learner would see in the terminal: without the check's own lines. */
    static String trace(Throwable e) {
        StringBuilder b = new StringBuilder("Exception in thread \"main\" " + e + "\n");
        int n = 0;
        for (StackTraceElement s : e.getStackTrace()) {
            if (s.getClassName().startsWith("jdk.internal.reflect.") || s.getClassName().equals("java.lang.reflect.Method") || ++n > 12) break;
            b.append("\tat ").append(s).append("\n");
        }
        if (e.getCause() != null && e.getCause() != e) b.append("Caused by: ").append(e.getCause()).append("\n");
        return b.toString();
    }

    static String hint(Throwable e) {
        return switch (e) {
            case StackOverflowError _ -> " The method calls itself again and again and never stops.";
            case OutOfMemoryError _ -> " The program filled all its memory: a loop that keeps adding and never ends does that.";
            case ArrayIndexOutOfBoundsException x when String.valueOf(x.getMessage()).endsWith("for length 0") -> " It is empty: it has no positions at all.";
            case ArrayIndexOutOfBoundsException _ -> " Positions start at 0, and the last one is the length minus 1.";
            case IndexOutOfBoundsException x when x.getStackTrace().length > 0 && Arrays.stream(x.getStackTrace()).limit(5).anyMatch(s -> s.getMethodName().equals("remove")) ->
                    " remove with a plain number means a position. To take out the value itself, write remove(Integer.valueOf(...)).";
            case IndexOutOfBoundsException x when String.valueOf(x.getMessage()).startsWith("toIndex") -> " The list is not that long. Stop at its end: Math.min(n, list.size()).";
            case java.util.ConcurrentModificationException _ -> " A loop walks through it, and the loop's body changes it at the same time. Write what is new into another one.";
            case IndexOutOfBoundsException x when !(x instanceof StringIndexOutOfBoundsException) -> " Positions in a list start at 0, and the last one is size() minus 1.";
            case NullPointerException x when String.valueOf(x.getMessage()).contains("Map.get(") -> " get gives null for a key that is not in the map: getOrDefault(key, 0) gives 0 instead.";
            case NullPointerException _ -> " Something is null there: no object at all.";
            case StringIndexOutOfBoundsException _ -> " That position is not in the text: is the text empty, or shorter than you think?";
            case NumberFormatException _ -> " That text is not written like a number of this kind.";
            case UnsupportedOperationException _ -> " That list may not be changed. Make your own copy first: new ArrayList<>(...).";
            case ArithmeticException _ -> " Nothing can be divided by 0: look at that case first.";
            case ClassCastException _ -> " A cast only says what an object is, it cannot change it, and this one is something else.";
            case java.util.IllegalFormatConversionException x when x.getConversion() == 'd' -> " %d takes whole numbers only, and it was given something else.";
            case java.util.IllegalFormatConversionException x when x.getConversion() == 'f' -> " %f takes a number with a decimal point (a double), and it was given something else.";
            case java.util.IllegalFormatPrecisionException _ -> " A whole number (%d) has no decimals to count. %02d fills it up with zeros to two digits.";
            case java.util.MissingFormatArgumentException _ -> " The pattern has more places (%) than there are values after it.";
            default -> "";
        };
    }

    // ---------- other programs ----------

    record Ran(int code, String out, String err, boolean late) {}

    /** Starts a program in a folder, waits at most so many seconds, and keeps what it printed (a few screens of it). */
    static Ran start(Path in, int seconds, List<String> command) throws IOException, InterruptedException {
        now = String.join(" ", command.stream().filter(c -> !c.startsWith("-XX") && !c.startsWith("-Xs")).toList());
        Path out = Files.createTempFile("out", ".txt");
        Path err = Files.createTempFile("err", ".txt");
        Process p = new ProcessBuilder(command).directory(in.toFile()).redirectInput(Path.of("/dev/null").toFile())
                .redirectOutput(out.toFile()).redirectError(err.toFile()).start();
        boolean late = !p.waitFor(seconds, TimeUnit.SECONDS);
        if (late) {
            p.descendants().forEach(ProcessHandle::destroyForcibly);
            p.destroyForcibly().waitFor(5, TimeUnit.SECONDS);
        }
        return new Ran(late ? -1 : p.exitValue(), head(out), head(err), late);
    }

    static String head(Path file) throws IOException {
        try (var in = Files.newInputStream(file)) {
            return new String(in.readNBytes(200_000), StandardCharsets.UTF_8);
        } finally {
            Files.deleteIfExists(file);
        }
    }

    /** Writes the compiled classes of a file into a folder, so another java can start them. */
    static Path write(Code code, Path into) throws IOException {
        for (var c : code.bytes.entrySet()) {
            Path file = into.resolve(c.getKey().replace('.', '/') + ".class");
            Files.createDirectories(file.getParent());
            Files.write(file, c.getValue().toByteArray());
        }
        return into;
    }

    /** The class of a file that can be started: the one with a main method, the one named like the file first. */
    static String mainClass(Code code) {
        for (Class<?> c : code.classes()) {
            if (Arrays.stream(c.getDeclaredMethods()).anyMatch(m -> m.getName().equals("main"))) return c.getName();
        }
        throw no("could not find a main method in " + code.file + ". It should start with: public static void main(String[] args)");
    }

    static String javaBin(String tool) {
        return Path.of(System.getProperty("java.home"), "bin", tool).toString();
    }
}
