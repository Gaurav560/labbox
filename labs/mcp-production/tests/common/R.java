package com.opsdesk.check;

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

    /** The longest one task's check may take. Both tasks of a chapter must fit in the lab's time for a Check. */
    static final int SECONDS = 95;

    /**
     * Runs one task's check; anything unexpected becomes a clear failure for that task only. A check that gets no further
     * is stopped, so the other task still gets its result, and the output shows where it waited.
     */
    public static void task(String task, Check check) {
        var problem = new java.util.concurrent.atomic.AtomicReference<Throwable>();
        var t = new Thread(() -> {
            try {
                check.run();
            } catch (Throwable e) {
                problem.set(e);
            }
        }, "check-" + task);
        t.setDaemon(true);
        t.start();
        try {
            t.join(SECONDS * 1000L);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        if (t.isAlive()) {
            for (var line : t.getStackTrace()) System.out.println(task + " waits at " + line);
            fail(task, "after " + SECONDS + " seconds this check was still waiting for Opsdesk. Does something in your code wait without an end?");
            return;
        }
        Throwable e = problem.get();
        if (e != null) {
            fail(task, "the check stopped with " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).lines().findFirst().orElse(""));
        }
    }

    @FunctionalInterface
    public interface Check {
        void run() throws Exception;
    }
}
