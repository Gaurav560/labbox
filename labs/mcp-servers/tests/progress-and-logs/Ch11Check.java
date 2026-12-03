package com.opsdesk.check;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.regex.Pattern;
import java.util.stream.Stream;

import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Chapter 11: progress a client can show, and logs that are safe to keep. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch11Check {

    static final Pattern CARD = Pattern.compile("\\b(?:\\d[ -]?){12,18}\\d\\b");

    @LocalServerPort
    int port;

    McpSyncClient client(List<McpSchema.ProgressNotification> progress) {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(20)).progressConsumer(progress::add).build();
        c.initialize();
        return c;
    }

    static String text(McpSchema.CallToolResult r) {
        return r.content().stream().filter(x -> x instanceof McpSchema.TextContent)
                .map(x -> ((McpSchema.TextContent) x).text()).reduce("", (a, b) -> a + b);
    }

    static McpSchema.CallToolResult export(McpSyncClient c, String service, int hours, String token) {
        var b = McpSchema.CallToolRequest.builder().name("export_logs").arguments(Map.of("service", service, "hours", hours));
        if (token != null) b.progressToken(token);
        return c.callTool(b.build());
    }

    @Test
    void exportProgress() {
        R.task("export_progress", () -> {
            List<McpSchema.ProgressNotification> got = new CopyOnWriteArrayList<>();
            try (McpSyncClient c = client(got)) {
                var r = export(c, "CHECKOUT", 6, "check-progress-1");
                Thread.sleep(500);
                if (Boolean.TRUE.equals(r.isError())) {
                    R.fail("export_progress", "export_logs for 6 hours of checkout came back as an error.", "an export", text(r));
                    return;
                }
                var mine = got.stream().filter(p -> "check-progress-1".equals(String.valueOf(p.progressToken()))).toList();
                if (mine.isEmpty()) {
                    R.fail("export_progress", "the client sent a progressToken but received no progress. Add an McpSyncRequestContext parameter "
                            + "and call ctx.progress(p -> p.progress(done).total(hours).message(...)) after each hour.");
                    return;
                }
                for (int i = 1; i < mine.size(); i++) {
                    if (mine.get(i).progress() <= mine.get(i - 1).progress()) {
                        R.fail("export_progress", "progress must go up with every notification (the specification says MUST).",
                                "increasing values", mine.stream().map(p -> String.valueOf(p.progress())).toList().toString());
                        return;
                    }
                }
                var last = mine.get(mine.size() - 1);
                if (last.total() == null || !last.total().equals(last.progress())) {
                    R.fail("export_progress", "give a total, so a client can draw a bar, and end with progress equal to the total.",
                            "the last notification at its total", "progress " + last.progress() + ", total " + last.total());
                    return;
                }
                if (mine.size() < 3) {
                    R.fail("export_progress", "report after each hour, not only at the end: the person waiting wants to see it move.",
                            "6 notifications for 6 hours", mine.size() + " notification(s)");
                    return;
                }
                if (mine.stream().anyMatch(p -> p.message() == null || p.message().isBlank())) {
                    R.fail("export_progress", "add a short message to each notification, like \"Read hour 2 of 6\": hosts show it next to the bar.");
                    return;
                }
                R.pass("export_progress", "A 6-hour export sent " + mine.size() + " progress notifications, from \"" + mine.get(0).message()
                        + "\" to \"" + last.message() + "\", each one higher than the last, ending at the total.");
            }
        });
    }

    @Test
    void safeLogging() {
        R.task("safe_logging", () -> {
            try (Stream<Path> files = Files.walk(Path.of("src/main/java"))) {
                var printing = files.filter(p -> p.toString().endsWith(".java")).filter(p -> {
                    try {
                        return Files.readString(p).matches("(?s).*System\\.(out|err)\\.print.*");
                    } catch (IOException e) {
                        return false;
                    }
                }).map(p -> p.getFileName().toString()).toList();
                if (!printing.isEmpty()) {
                    R.fail("safe_logging", "println is still used in " + String.join(", ", printing) + ". Use an SLF4J logger: it has levels and "
                            + "timestamps, and one setting can send it elsewhere; a stdio server (chapter 14) must keep stdout for the protocol.");
                    return;
                }
            }
            var appender = new ListAppender<ILoggingEvent>();
            appender.start();
            var root = (Logger) LoggerFactory.getLogger(org.slf4j.Logger.ROOT_LOGGER_NAME);
            root.addAppender(appender);
            McpSchema.CallToolResult r;
            try (McpSyncClient c = client(new CopyOnWriteArrayList<>())) {
                r = export(c, "CHECKOUT", 24, null);
            } finally {
                root.detachAppender(appender);
            }
            String result = text(r);
            if (CARD.matcher(result).find()) {
                R.fail("safe_logging", "the export still contains full card numbers. Pass every line through Redact.cards before it leaves the tool: "
                        + "the result goes into a model's context and the assistant's history.", "card **** 4444", result.lines().filter(l -> CARD.matcher(l).find()).findFirst().orElse(""));
                return;
            }
            long noisy = appender.list.stream().filter(e -> e.getFormattedMessage().contains("Progress notification not supported")).count();
            if (noisy > 0) {
                R.fail("safe_logging", "an export without a progress token logged \"Progress notification not supported by the client!\" " + noisy
                        + " times. Report progress only when ctx.requestMeta() holds a progressToken.", "no warnings", noisy + " warnings");
                return;
            }
            var mine = appender.list.stream().filter(e -> e.getLoggerName().startsWith("com.opsdesk")).toList();
            var leaked = mine.stream().filter(e -> CARD.matcher(e.getFormattedMessage()).find()).findFirst();
            if (leaked.isPresent()) {
                R.fail("safe_logging", "a log line contains a full card number. Logs are kept for months and read by many people: log counts, not lines.",
                        "no card numbers", leaked.get().getFormattedMessage());
                return;
            }
            var info = mine.stream().filter(e -> e.getLevel().isGreaterOrEqual(Level.INFO)).toList();
            if (info.stream().noneMatch(e -> e.getFormattedMessage().contains("checkout"))) {
                R.fail("safe_logging", "log one line at INFO for each export with an SLF4J logger, naming the service and the counts, like "
                        + "export_logs service=checkout hours=24 lines=...");
                return;
            }
            if (info.size() > 3) {
                R.fail("safe_logging", "one export wrote " + info.size() + " log lines at INFO or above. One summary line is enough; a line per warning "
                        + "floods the logs (and costs money to store).", "1 line", info.size() + " lines");
                return;
            }
            R.pass("safe_logging", "One export, one log line: \"" + info.get(0).getFormattedMessage() + "\". No println, and no card number in "
                    + "the logs or in the export.");
        });
    }
}
