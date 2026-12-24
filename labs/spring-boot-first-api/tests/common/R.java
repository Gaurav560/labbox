package com.shop.check;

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
            fail(task, stopped(t));
        }
    }

    /** The first cause in its own words. When the learner's code threw it: also the file and the line. */
    static String stopped(Throwable t) {
        Throwable cause = t;
        while (cause.getCause() != null && cause.getCause() != cause) {
            cause = cause.getCause();
        }
        String text = cause.getClass().getSimpleName() + (cause.getMessage() == null ? "" : ": " + cause.getMessage().lines().findFirst().orElse(""));
        if (cause instanceof UnsupportedOperationException && cause.getMessage() == null) {
            text += ": a list or map that cannot be changed was changed (List.of and toList() make such lists; build a new one instead)";
        }
        String checks = R.class.getPackageName() + ".";                       // com.shop.check.
        String own = checks.substring(0, checks.length() - "check.".length()); // com.shop.
        for (StackTraceElement line : cause.getStackTrace()) {
            if (line.getClassName().startsWith(own) && !line.getClassName().startsWith(checks) && line.getLineNumber() > 0) {
                return "your code stopped with " + text + " (" + line.getFileName() + ", line " + line.getLineNumber() + ")";
            }
        }
        return "the check stopped with " + text;
    }

    @FunctionalInterface
    public interface Check {
        void run() throws Exception;
    }
}
