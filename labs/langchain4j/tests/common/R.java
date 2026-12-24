package com.setu.check;

import java.io.PrintStream;
import java.util.Map;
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
            String why = String.valueOf(t.getMessage()).lines().findFirst().orElse("");
            // FakeOpenAi says "your code never called the model" itself; everything else is an error out of the learner's code.
            fail(task, why.startsWith("your code ") ? why : "your code stopped with " + t.getClass().getSimpleName() + ": " + why);
        }
    }

    /** The kind of an error and the first line of its message, for the "you got" line of a failure. */
    public static String shortError(Throwable t) {
        return t.getClass().getSimpleName() + ": " + firstLine(t);
    }

    /** The first line of an error's message, without a full stop at its end: it is quoted inside a sentence. */
    public static String firstLine(Throwable t) {
        String line = String.valueOf(t.getMessage()).lines().findFirst().orElse("").strip();
        return line.endsWith(".") && !line.endsWith("..") ? line.substring(0, line.length() - 1) : line;
    }

    @FunctionalInterface
    public interface Check {
        void run() throws Exception;
    }
}
