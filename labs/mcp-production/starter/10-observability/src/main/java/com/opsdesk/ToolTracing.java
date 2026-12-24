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

    // TODO (task otel_spans): when Opsdesk is ready, wrap every tool, so that each call records one span: its name, its
    // TODO (task otel_spans): attributes, its parent, what went wrong, and an end when the work is really done.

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
        // TODO (task trace_context): a client can send its own trace context in _meta. When it does, the tool's span belongs
        // TODO (task trace_context): into the client's trace.
        return Context.current();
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
