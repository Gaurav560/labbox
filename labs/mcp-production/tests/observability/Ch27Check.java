package com.opsdesk.check;

import java.util.List;
import java.util.Map;

import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.data.SpanData;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 10: a span per tool call, joined to the caller's trace. Spans are collected in memory for the check. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch27Check {

    static final int PORT = Ports.free();
    static final FakeAuth AUTH = new FakeAuth();
    static final InMemorySpanExporter SPANS = InMemorySpanExporter.create();

    @TestConfiguration
    static class Collect {
        @Bean
        InMemorySpanExporter checkSpans() {
            return SPANS;
        }
    }

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
        r.add("spring.security.oauth2.resourceserver.jwt.issuer-uri", AUTH::issuer);
        r.add("spring.security.oauth2.resourceserver.jwt.jwk-set-uri", AUTH::jwks);
    }

    @AfterAll
    static void stop() {
        AUTH.stop();
    }

    @Autowired
    SdkTracerProvider tracing;

    Modern client() {
        var m = new Modern(PORT);
        m.extraHeaders.put("Authorization", "Bearer " + AUTH.token("http://localhost:8080/mcp",
                List.of("incidents:read", "incidents:write"), "check-engineer", Map.of("team", "payments")));
        return m;
    }

    List<SpanData> toolSpans(String tool) {
        tracing.forceFlush().join(5, java.util.concurrent.TimeUnit.SECONDS);
        return SPANS.getFinishedSpanItems().stream().filter(s -> s.getName().equals("tools/call " + tool)).toList();
    }

    static String attr(SpanData s, String key) {
        return s.getAttributes().get(AttributeKey.stringKey(key));
    }

    @Test
    void otelSpans() {
        R.task("otel_spans", () -> {
            var m = client();
            for (int i = 0; i < 3; i++) m.tool("search_incidents", Map.of("service", "CHECKOUT"));
            m.tool("get_incident", Map.of("id", "INC-9999"));
            var spans = toolSpans("search_incidents");
            if (spans.isEmpty()) {
                R.fail("otel_spans", "no span named \"tools/call search_incidents\" was recorded. Wrap every tool in wrapEveryTool (on "
                        + "ApplicationReadyEvent), and keep every trace: management.tracing.sampling.probability=1.0.");
                return;
            }
            if (spans.size() < 3) {
                R.fail("otel_spans", "three calls, but only " + spans.size() + " span(s): most traces are dropped by default. Set "
                        + "management.tracing.sampling.probability=1.0.", "3 spans", spans.size() + " span(s)");
                return;
            }
            var s = spans.get(0);
            if (!"tools/call".equals(attr(s, "mcp.method.name")) || !"search_incidents".equals(attr(s, "gen_ai.tool.name"))
                    || !"execute_tool".equals(attr(s, "gen_ai.operation.name"))) {
                R.fail("otel_spans", "set the MCP attributes on the span: mcp.method.name, gen_ai.operation.name and gen_ai.tool.name.",
                        "tools/call, execute_tool, search_incidents", s.getAttributes().toString());
                return;
            }
            var bad = toolSpans("get_incident");
            if (bad.isEmpty() || !"tool_error".equals(attr(bad.get(0), "error.type"))) {
                R.fail("otel_spans", "get_incident for an unknown id answers isError: its span should say error.type tool_error (finish(...)).",
                        "error.type=tool_error", bad.isEmpty() ? "(no span)" : bad.get(0).getAttributes().toString());
                return;
            }
            R.pass("otel_spans", "Each tool call has its span, named and tagged with the MCP conventions; the failed lookup is marked tool_error.");
        });
    }

    @Test
    void traceContext() {
        R.task("trace_context", () -> {
            String trace = "4bf92f3577b34da6a3ce929d0e0e4736", parent = "00f067aa0ba902b7";
            client().call("tools/call", Map.of("name", "service_status", "arguments", Map.of("service", "SEARCH"),
                    "_meta", Map.of("traceparent", "00-" + trace + "-" + parent + "-01")), "service_status");
            var spans = toolSpans("service_status");
            if (spans.isEmpty()) {
                R.fail("trace_context", "finish otel_spans first: no tool span was recorded.");
                return;
            }
            var s = spans.get(spans.size() - 1);
            if (!trace.equals(s.getTraceId()) || !parent.equals(s.getParentSpanId())) {
                R.fail("trace_context", "the request carried _meta.traceparent, but the tool span started a trace of its own. In parent(...), "
                        + "extract the context with the text map propagator.", "trace " + trace + ", parent " + parent,
                        "trace " + s.getTraceId() + ", parent " + s.getParentSpanId());
                return;
            }
            R.pass("trace_context", "A call carrying _meta.traceparent was recorded inside the caller's trace, as a child of the caller's span.");
        });
    }
}
