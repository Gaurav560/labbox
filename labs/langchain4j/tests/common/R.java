package com.setu.check;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/** Prints one @@RESULT line per task. Checks never fail the build: every task always gets a result. */
public final class R {
    /** No task waits longer than this for the learner's code. */
    static final int SECONDS = 90;
    /** The screen as it was at the start: a check may catch what the learner's code prints. */
    private static final PrintStream OUT = System.out;
    /** The first result of each task. */
    private static final Map<String, String> RESULTS = new ConcurrentHashMap<>();

    private R() {}

    static String esc(String s) {
        if (s == null) return "";
        StringBuilder b = new StringBuilder();
        for (char c : s.toCharArray()) {
            switch (c) {
                case '"' -> b.append("\\\"");
                case '\\' -> b.append("\\\\");
                case '\n' -> b.append("\\n");
                case '\r' -> { }
                case '\t' -> b.append("\\t");
                default -> b.append(c < 0x20 ? ' ' : c);
            }
        }
        return b.toString();
    }

    public static void pass(String task, String message) {
        RESULTS.putIfAbsent(task, "@@RESULT {\"task\": \"" + esc(task) + "\", \"passed\": true, \"message\": \"" + esc(message) + "\"}");
    }

    public static void fail(String task, String message) {
        RESULTS.putIfAbsent(task, "@@RESULT {\"task\": \"" + esc(task) + "\", \"passed\": false, \"message\": \"Not yet: " + esc(message) + "\"}");
    }

    public static void fail(String task, String message, String expected, String actual) {
        RESULTS.putIfAbsent(task, "@@RESULT {\"task\": \"" + esc(task) + "\", \"passed\": false, \"message\": \"Not yet: " + esc(message)
                + "\", \"expected\": \"" + esc(expected) + "\", \"actual\": \"" + esc(actual) + "\"}");
    }

    /** Runs one task's check. An unexpected error, or code that never finishes, becomes a clear failure for that task only. */
    public static void task(String task, Check check) {
        Thread t = new Thread(() -> run(task, check), task);
        t.setDaemon(true);   // an endless loop must not keep the program alive
        t.start();
        try {
            t.join(SECONDS * 1000L);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        fail(task, "your code did not finish in " + SECONDS + " seconds, so the check stopped waiting. Look for a loop that never ends, or for a wait that nothing ends.");
        OUT.println(RESULTS.get(task));
    }

    private static void run(String task, Check check) {
        try {
            check.run();
        } catch (Throwable t) {
            // FakeOpenAi says "your code never called the model" itself; everything else is an error out of the learner's code.
            String why = firstLine(cause(t));
            fail(task, why.startsWith("your code ") ? why : stopped(t));
        }
    }

    /** "your code stopped with NullPointerException: ... (Rules.java, line 23)": the error that says what went wrong, and where. */
    public static String stopped(Throwable t) {
        return "your code stopped with " + shortError(cause(t)) + place(t)
                + (cause(t) instanceof StackOverflowError ? ". A method calls itself again and again, without an end"
                : cause(t) instanceof UnsupportedOperationException && cause(t).getMessage() == null ? ". A list that was made with List.of(...) or toList() cannot be changed. Work on a copy: new ArrayList<>(...)"
                : unreachable(t) ? ". The call went to an address that cannot be reached. A model that is built without the given baseUrl calls OpenAI's own address, and your lab machine has no internet" : "");
    }

    private static final Set<String> NO_WAY = Set.of("UnresolvedAddressException", "UnknownHostException", "ConnectException");

    /** The call went to an address that nobody answers: another model than the one that the check gave. */
    public static boolean unreachable(Throwable t) {
        return NO_WAY.contains(cause(t).getClass().getSimpleName());
    }

    /** Errors that only carry another one: "Failed to invoke agent method", with the real reason inside. */
    private static final Set<String> WRAPPERS = Set.of("AgentInvocationException", "InvocationTargetException", "UndeclaredThrowableException",
            "CompletionException", "ExecutionException", "ExceptionInInitializerError", "BeanCreationException", "UnsatisfiedDependencyException",
            "BeanInstantiationException", "RuntimeException");

    /** The error that says what went wrong: the outer ones that only wrap it are taken off. */
    public static Throwable cause(Throwable t) {
        while (t.getCause() != null && t.getCause() != t
                && (WRAPPERS.contains(t.getClass().getSimpleName()) || t.getMessage() == null || t.getMessage().equals(t.getCause().toString()))) {
            t = t.getCause();
        }
        return t;
    }

    /** The line of the learner's own code that an error came from, " (Rules.java, line 23)", or nothing. */
    static String place(Throwable t) {
        String found = "";
        for (int i = 0; t != null && i < 20; t = t.getCause(), i++) {
            for (StackTraceElement e : t.getStackTrace()) {
                if (e.getClassName().startsWith("com.setu.") && !e.getClassName().startsWith("com.setu.check.") && e.getLineNumber() > 0) {
                    found = " (" + e.getFileName() + ", line " + e.getLineNumber() + ")";
                    break;
                }
            }
        }
        return found;   // the innermost error's line, when it has one
    }

    /** The kind of an error and the first line of its message, for the "you got" line of a failure. */
    public static String shortError(Throwable t) {
        String line = firstLine(t);
        return t.getClass().getSimpleName() + (line.isEmpty() ? "" : ": " + line);
    }

    /** The first line of an error's message, without a full stop at its end: it is quoted inside a sentence. */
    public static String firstLine(Throwable t) {
        if (t.getMessage() == null) return "";
        String line = t.getMessage().lines().findFirst().orElse("").strip();
        return line.endsWith(".") && !line.endsWith("..") ? line.substring(0, line.length() - 1) : line;
    }

    /** What the code prints on the screen while it runs: a method that prints its answer in place of returning it gets a message of its own. */
    public static String printed(Check code) throws Exception {
        PrintStream screen = System.out;
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        System.setOut(new PrintStream(bytes, true, StandardCharsets.UTF_8));
        try {
            code.run();
        } finally {
            System.setOut(screen);
        }
        return bytes.toString(StandardCharsets.UTF_8);
    }

    @FunctionalInterface
    public interface Check {
        void run() throws Exception;
    }
}
