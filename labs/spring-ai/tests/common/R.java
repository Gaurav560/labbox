package com.atlas.check;

/** Prints one @@RESULT line per task. Checks never fail the build: every task always gets a result. */
public final class R {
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
        System.out.println("@@RESULT {\"task\": \"" + esc(task) + "\", \"passed\": true, \"message\": \"" + esc(message) + "\"}");
    }

    public static void fail(String task, String message) {
        System.out.println("@@RESULT {\"task\": \"" + esc(task) + "\", \"passed\": false, \"message\": \"Not yet: " + esc(message) + "\"}");
    }

    public static void fail(String task, String message, String expected, String actual) {
        System.out.println("@@RESULT {\"task\": \"" + esc(task) + "\", \"passed\": false, \"message\": \"Not yet: " + esc(message)
                + "\", \"expected\": \"" + esc(expected) + "\", \"actual\": \"" + esc(actual) + "\"}");
    }

    /** Runs one task's check; anything unexpected becomes a clear failure for that task only. */
    public static void task(String task, Check check) {
        try {
            check.run();
        } catch (Throwable t) {
            // An exception thrown by the learner's code reaches the check wrapped in a ServletException: show the real one.
            boolean theirs = t.getClass().getSimpleName().equals("ServletException");
            Throwable root = t;
            while (theirs && root.getCause() != null && root.getCause() != root) root = root.getCause();
            fail(task, (theirs ? "your code stopped with " : "the check stopped with ") + root.getClass().getSimpleName() + ": " + String.valueOf(root.getMessage()).lines().findFirst().orElse(""));
        }
    }

    @FunctionalInterface
    public interface Check {
        void run() throws Exception;
    }
}
