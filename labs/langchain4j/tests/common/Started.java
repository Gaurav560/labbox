package com.setu.check;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

/**
 * Code that starts a program and waits for its answer, as an MCP client does with its server. A client waits up to a minute for a program
 * that has ended long ago; here the wait ends with the program, and the check can show the command that was really started.
 */
public final class Started {
    /** The program that was started, as its list of arguments: "java" "-cp" ...; null while none was seen. */
    static volatile String command;

    private Started() {}

    /** The started program is gone, so nobody will answer. */
    static final class Ended extends Exception {
    }

    /** What the code returns, but not later than the given time, and not when its program has ended. A program with the forbidden text in its command is stopped at once (null for none). */
    static <T> T get(Callable<T> code, int seconds, String forbidden) throws Exception {
        command = null;
        CompletableFuture<T> result = new CompletableFuture<>();
        Thread.ofPlatform().daemon().start(() -> {
            try {
                result.complete(code.call());
            } catch (Throwable e) {
                result.completeExceptionally(e);
            }
        });
        long end = System.nanoTime() + seconds * 1_000_000_000L, alive = 0;
        while (!result.isDone() && System.nanoTime() < end) {
            List<ProcessHandle> children = ProcessHandle.current().descendants().toList();
            for (ProcessHandle p : children) {
                String args;
                try {
                    args = proc(p, "cmdline");
                } catch (IOException e) {
                    continue;   // it has just ended
                }
                if (!args.isBlank() && !args.contains("jspawnhelper")) {
                    command = "\"" + String.join("\" \"", args.split("\0")) + "\"";
                    alive = System.nanoTime();
                }
                if (forbidden != null && args.contains(forbidden)) {
                    for (int i = 0; i < 50; i++) {
                        ProcessHandle.current().descendants().forEach(ProcessHandle::destroyForcibly);
                        Thread.sleep(20);
                    }
                    throw new Ended();
                }
            }
            if (command != null && children.isEmpty() && System.nanoTime() - alive > 2_000_000_000L) throw new Ended();
            Thread.sleep(10);
        }
        return result.get(1, TimeUnit.SECONDS);
    }

    /** cmdline or environ of a running program. */
    static String proc(ProcessHandle p, String file) throws IOException {
        return Files.readString(Path.of("/proc/" + p.pid() + "/" + file), StandardCharsets.ISO_8859_1);
    }
}
