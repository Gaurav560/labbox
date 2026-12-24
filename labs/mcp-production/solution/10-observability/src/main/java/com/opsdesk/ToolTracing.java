package com.opsdesk;

import java.util.Map;

import io.modelcontextprotocol.modern.McpSchema;
import io.modelcontextprotocol.modern.server.McpSyncResponse;
import io.modelcontextprotocol.modern.server.feature.McpSyncTool;
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;

import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

/**
 * One OpenTelemetry span for every tool call, named and tagged as OpenTelemetry's MCP conventions suggest. Every tool
 * is wrapped once, when Opsdesk is ready, so no tool can forget.
 */
@Component
public class ToolTracing {

    private final InMemorySyncToolRepository tools;
    private final OpenTelemetry otel;
    private final Tracer tracer;

    public ToolTracing(InMemorySyncToolRepository tools, OpenTelemetry otel) {
        this.tools = tools;
        this.otel = otel;
        this.tracer = otel.getTracer("opsdesk");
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
            Span span = tracer.spanBuilder("tools/call " + name)
                    .setParent(parent(request.meta()))
                    .setSpanKind(SpanKind.SERVER)
                    .setAttribute("mcp.method.name", "tools/call")
                    .setAttribute("gen_ai.operation.name", "execute_tool")
                    .setAttribute("gen_ai.tool.name", name)
                    .setAttribute("mcp.protocol.version", String.valueOf(ctx.protocolVersion()))
                    .startSpan();
            McpSyncResponse<McpSchema.CallToolOutcome> response;
            try (Scope ignored = span.makeCurrent()) {
                response = original.handler().call(ctx, request);
            } catch (RuntimeException e) {
                span.recordException(e);
                span.setStatus(StatusCode.ERROR);
                span.setAttribute("error.type", e.getClass().getName());
                span.end();
                throw e;
            }
            if (response instanceof McpSyncResponse.Streaming<McpSchema.CallToolOutcome> streaming) {
                // Tools that report progress run later, as a stream: time the stream too.
                return McpSyncResponse.streaming(notifier -> {
                    try (Scope ignored = span.makeCurrent()) {
                        var outcome = streaming.body().run(notifier);
                        finish(span, outcome);
                        return outcome;
                    } catch (RuntimeException e) {
                        span.recordException(e);
                        span.setStatus(StatusCode.ERROR);
                        span.setAttribute("error.type", e.getClass().getName());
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
            span.setAttribute("error.type", "tool_error");
            span.setStatus(StatusCode.ERROR);
        } else if (outcome instanceof McpSchema.InputRequiredResult) {
            span.setAttribute("mcp.result.type", "input_required");
        }
        span.end();
    }

    /** The caller's trace, if the request carries W3C trace context in _meta (traceparent, tracestate). */
    Context parent(Map<String, Object> meta) {
        if (meta == null || !meta.containsKey("traceparent")) {
            return Context.current();
        }
        return otel.getPropagators().getTextMapPropagator().extract(Context.current(), meta, META);
    }

    static final TextMapGetter<Map<String, Object>> META = new TextMapGetter<>() {
        public Iterable<String> keys(Map<String, Object> carrier) {
            return carrier.keySet();
        }

        public String get(Map<String, Object> carrier, String key) {
            Object v = carrier == null ? null : carrier.get(key);
            return v == null ? null : String.valueOf(v);
        }
    };
}
