package com.opsdesk;

import java.time.Duration;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.modelcontextprotocol.modern.McpSchema;
import io.modelcontextprotocol.modern.server.McpSyncResponse;
import io.modelcontextprotocol.modern.server.feature.McpSyncTool;

import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

/**
 * How many calls each tool gets, how many of them fail, and how long they take (chapter 10). A trace shows one call, and only
 * some calls have one. These numbers count every call. The names come from OpenTelemetry's MCP conventions.
 */
@Component
public class ToolNumbers {

    private final InMemorySyncToolRepository tools;
    private final MeterRegistry numbers;

    public ToolNumbers(InMemorySyncToolRepository tools, MeterRegistry numbers) {
        this.tools = tools;
        this.numbers = numbers;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void countEveryTool() {
        for (var t : tools.list(null, null).tools()) {
            McpSyncTool original = tools.find(null, t.name());
            tools.remove(t.name());
            tools.add(McpSyncTool.of(original.definition(), original.requiredCapabilities(), counted(original)));
        }
    }

    McpSyncTool.Handler counted(McpSyncTool original) {
        String tool = original.definition().name();
        return (ctx, request) -> {
            var clock = Timer.start(numbers);
            McpSyncResponse<McpSchema.CallToolOutcome> response;
            try {
                response = original.handler().call(ctx, request);
            } catch (RuntimeException e) {
                stop(clock, tool, e.getClass().getSimpleName());
                throw e;
            }
            if (response instanceof McpSyncResponse.Streaming<McpSchema.CallToolOutcome> streaming) {
                return McpSyncResponse.streaming(notifier -> {
                    try {
                        var outcome = streaming.body().run(notifier);
                        stop(clock, tool, errorOf(outcome));
                        return outcome;
                    } catch (RuntimeException e) {
                        stop(clock, tool, e.getClass().getSimpleName());
                        throw e;
                    }
                });
            }
            stop(clock, tool, errorOf(((McpSyncResponse.Result<McpSchema.CallToolOutcome>) response).result()));
            return response;
        };
    }

    /** One more call in the numbers: which tool, which error, and how long it took. The slowest one is forgotten after 20 to 30 minutes. */
    private void stop(Timer.Sample clock, String tool, String error) {
        clock.stop(Timer.builder("mcp.server.operation.duration")
                .tag("mcp.method.name", "tools/call").tag("gen_ai.tool.name", tool).tag("error.type", error)
                .distributionStatisticExpiry(Duration.ofMinutes(10)).register(numbers));
    }

    private static String errorOf(McpSchema.CallToolOutcome outcome) {
        return outcome instanceof McpSchema.CallToolResult r && Boolean.TRUE.equals(r.isError()) ? "tool_error" : "none";
    }
}
