package com.opsdesk;

import java.util.Map;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import io.micrometer.tracing.otel.bridge.OtelSpan;
import io.micrometer.tracing.propagation.Propagator;
import io.modelcontextprotocol.modern.McpSchema;
import io.modelcontextprotocol.modern.server.McpSyncResponse;
import io.modelcontextprotocol.modern.server.feature.McpSyncTool;
import io.opentelemetry.api.trace.StatusCode;

import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

/**
 * One span for every tool call, named and tagged as OpenTelemetry's MCP conventions suggest. Every tool is wrapped once, when
 * Opsdesk is ready, so no tool can forget. The tracer is Spring's own, from Micrometer Tracing: what Spring records while a
 * tool works, such as a call to a model, then stands under the tool's span.
 */
@Component
public class ToolTracing {

    private final InMemorySyncToolRepository tools;
    private final Tracer tracer;
    private final Propagator propagator;

    public ToolTracing(InMemorySyncToolRepository tools, Tracer tracer, Propagator propagator) {
        this.tools = tools;
        this.tracer = tracer;
        this.propagator = propagator;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void wrapEveryTool() {
        for (var t : tools.list(null, null).tools()) {
            McpSyncTool original = tools.find(null, t.name());
            tools.remove(t.name());
            tools.add(McpSyncTool.of(original.definition(), original.requiredCapabilities(), traced(original)));
        }
    }

    McpSyncTool.Handler traced(McpSyncTool original) {
        String name = original.definition().name();
        return (ctx, request) -> {
            Span span = spanBuilder(request.meta())
                    .name("tools/call " + name)
                    .kind(Span.Kind.SERVER)
                    .tag("mcp.method.name", "tools/call")
                    .tag("gen_ai.operation.name", "execute_tool")
                    .tag("gen_ai.tool.name", name)
                    .tag("mcp.protocol.version", ctx.protocolVersion())
                    .start();
            McpSyncResponse<McpSchema.CallToolOutcome> response;
            try (Tracer.SpanInScope ignored = tracer.withSpan(span)) {
                response = original.handler().call(ctx, request);
            } catch (RuntimeException e) {
                span.error(e);
                span.end();
                throw e;
            }
            if (response instanceof McpSyncResponse.Streaming<McpSchema.CallToolOutcome> streaming) {
                // Tools that report progress run later, as a stream: record the stream too.
                return McpSyncResponse.streaming(notifier -> {
                    try (Tracer.SpanInScope ignored = tracer.withSpan(span)) {
                        var outcome = streaming.body().run(notifier);
                        finish(span, outcome);
                        return outcome;
                    } catch (RuntimeException e) {
                        span.error(e);
                        span.end();
                        throw e;
                    }
                });
            }
            finish(span, ((McpSyncResponse.Result<McpSchema.CallToolOutcome>) response).result());
            return response;
        };
    }

    /** A tool that answered isError gets error.type "tool_error", the convention for errors the tool itself reported. */
    static void finish(Span span, McpSchema.CallToolOutcome outcome) {
        if (outcome instanceof McpSchema.CallToolResult r && Boolean.TRUE.equals(r.isError())) {
            span.tag("error.type", "tool_error");
            OtelSpan.toOtel(span).setStatus(StatusCode.ERROR);
        } else if (outcome instanceof McpSchema.InputRequiredResult) {
            span.tag("mcp.result.type", "input_required");
        }
        span.end();
    }

    /** A builder for a tool's span: in the caller's trace, if _meta brings its trace context (traceparent, tracestate). */
    Span.Builder spanBuilder(Map<String, Object> meta) {
        return propagator.extract(meta, META);
    }

    /** How to read one key from _meta. */
    static final Propagator.Getter<Map<String, Object>> META = new Propagator.Getter<>() {
        public String get(Map<String, Object> carrier, String key) {
            Object v = carrier == null ? null : carrier.get(key);
            return v == null ? null : String.valueOf(v);
        }
    };
}
