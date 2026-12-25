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
            // An exception thrown by the learner's code reaches the check wrapped in a ServletException, or directly
            // when the check calls the learner's method itself: show the real one.
            boolean theirs = t.getClass().getSimpleName().equals("ServletException") || inTheirCode(t);
            Throwable root = t;
            while (theirs && root.getCause() != null && root.getCause() != root) root = root.getCause();
            String kind = root.getClass().getSimpleName(), said = root.getMessage() == null ? "" : ": " + root.getMessage().lines().findFirst().orElse("");
            if (kind.equals("STException")) said += ". It came from a template: between two braces there has to be one name, like {age}, without spaces or other signs";
            fail(task, (theirs ? "your code stopped with " : "the check stopped with ") + kind + said);
        }
    }

    /** Did this exception come out of a class of the learner's (their package, but not this one with the checks)? */
    private static boolean inTheirCode(Throwable t) {
        String checks = R.class.getPackageName(), theirs = checks.substring(0, checks.lastIndexOf('.'));
        for (StackTraceElement e : t.getStackTrace()) {
            if (e.getClassName().startsWith(checks + ".")) return false;
            if (e.getClassName().startsWith(theirs + ".")) return true;
        }
        return false;
    }

    @FunctionalInterface
    public interface Check {
        void run() throws Exception;
    }
}
