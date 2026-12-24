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

    // TODO (task otel_spans): when Opsdesk is ready, wrap every tool, so that each call records one span: its name, its
    // TODO (task otel_spans): tags, its parent, what went wrong, and an end when the work is really done.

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

    /** A builder for a tool's span. It knows the parent already. */
    Span.Builder spanBuilder(Map<String, Object> meta) {
        // TODO (task trace_context): a client can send its own trace context in _meta. When it does, the tool's span belongs
        // TODO (task trace_context): into the client's trace.
        return tracer.spanBuilder();
    }

    /** How to read one key from _meta. */
    static final Propagator.Getter<Map<String, Object>> META = new Propagator.Getter<>() {
        public String get(Map<String, Object> carrier, String key) {
            Object v = carrier == null ? null : carrier.get(key);
            return v == null ? null : String.valueOf(v);
        }
    };
}
