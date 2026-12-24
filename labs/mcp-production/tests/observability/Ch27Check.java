package com.opsdesk.check;

import java.util.List;
import java.util.Map;

import io.modelcontextprotocol.modern.McpSchema;
import io.modelcontextprotocol.modern.server.McpSyncResponse;
import io.modelcontextprotocol.modern.server.feature.McpSyncTool;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.data.SpanData;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.beans.factory.SmartInitializingSingleton;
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

        /** Two tools that break, one at once and one inside its stream. They are there before Opsdesk is ready, so they get wrapped too. */
        @Bean
        SmartInitializingSingleton checkTools(InMemorySyncToolRepository tools) {
            return () -> {
                tools.add(McpSyncTool.of(tool("check_breaks"), (ctx, request) -> {
                    throw new IllegalStateException("this tool breaks on purpose");
                }));
                tools.add(McpSyncTool.of(tool("check_breaks_later"), (ctx, request) -> McpSyncResponse.streaming(notifier -> {
                    throw new IllegalStateException("this tool breaks on purpose");
                })));
            };
        }

        static McpSchema.Tool tool(String name) {
            return McpSchema.Tool.builder(name, Map.of("type", "object")).description("Only for this check.").build();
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

    /** The names of the spans that did arrive, to show what is there instead. */
    static String seen() {
        var names = SPANS.getFinishedSpanItems().stream().map(SpanData::getName).distinct().limit(8).toList();
        return names.isEmpty() ? "(no spans at all)" : String.join(", ", names);
    }

    @Test
    void otelSpans() {
        R.task("otel_spans", () -> {
            var m = client();
            for (int i = 0; i < 3; i++) m.tool("search_incidents", Map.of("service", "CHECKOUT"));
            m.tool("get_incident", Map.of("id", "INC-9999"));
            m.tool("export_logs", Map.of("service", "CHECKOUT", "hours", 12)); // at least 480 ms of work
            var spans = toolSpans("search_incidents");
            if (spans.isEmpty() && SPANS.getFinishedSpanItems().stream().anyMatch(x -> x.getName().contains("search_incidents"))) {
                R.fail("otel_spans", "the span for search_incidents has another name. Every tool span is called \"tools/call \", then the tool's name.",
                        "tools/call search_incidents", seen());
                return;
            }
            if (spans.isEmpty()) {
                R.fail("otel_spans", "search_incidents was called three times, and there is no span \"tools/call search_incidents\". Is every tool wrapped once "
                        + "Opsdesk is ready (ApplicationReadyEvent)? And does application.properties keep every trace? Without a word there, nine of ten are dropped.",
                        "3 spans tools/call search_incidents", seen());
                return;
            }
            if (spans.size() < 3) {
                R.fail("otel_spans", "three calls, but only " + spans.size() + " span(s): most traces are dropped by default. Set "
                        + "management.tracing.sampling.probability=1.0.", "3 spans", spans.size() + " span(s)");
                return;
            }
            if (spans.size() > 3) {
                R.fail("otel_spans", "three calls, but " + spans.size() + " spans: every tool is wrapped more than once.", "3 spans", spans.size() + " spans");
                return;
            }
            var s = spans.get(0);
            if (!"tools/call".equals(attr(s, "mcp.method.name")) || !"search_incidents".equals(attr(s, "gen_ai.tool.name"))
                    || !"execute_tool".equals(attr(s, "gen_ai.operation.name"))) {
                R.fail("otel_spans", "set the MCP attributes on the span: mcp.method.name, gen_ai.operation.name and gen_ai.tool.name.",
                        "tools/call, execute_tool, search_incidents", s.getAttributes().toString());
                return;
            }
            if (s.getKind() != SpanKind.SERVER || !"2026-07-28".equals(attr(s, "mcp.protocol.version"))) {
                R.fail("otel_spans", "two things about the span: its kind is SpanKind.SERVER, and its attribute mcp.protocol.version is the version of this "
                        + "request (ctx.protocolVersion()).", "SERVER, 2026-07-28", s.getKind() + ", " + attr(s, "mcp.protocol.version"));
                return;
            }
            var bad = toolSpans("get_incident");
            if (bad.isEmpty() || !"tool_error".equals(attr(bad.get(0), "error.type"))) {
                R.fail("otel_spans", "get_incident for an unknown id answers isError: its span should say error.type tool_error (finish(...)).",
                        "error.type=tool_error", bad.isEmpty() ? "(no span)" : bad.get(0).getAttributes().toString());
                return;
            }
            var export = toolSpans("export_logs");
            if (export.isEmpty()) {
                R.fail("otel_spans", "export_logs left no span. It answers with a Streaming response: its span must end too, when the body has done its work.",
                        "a span tools/call export_logs", seen());
                return;
            }
            long millis = (export.get(0).getEndEpochNanos() - export.get(0).getStartEpochNanos()) / 1_000_000;
            if (millis < 400) {
                R.fail("otel_spans", "export_logs worked for about half a second, but its span ended after " + millis + " ms. The handler only returns a Streaming "
                        + "response, and the work follows in its body: end the span there.", "480 ms or more", millis + " ms");
                return;
            }
            for (String name : List.of("check_breaks", "check_breaks_later")) {
                boolean later = name.endsWith("later");
                var answer = m.tool(name, Map.of());
                var broken = toolSpans(name);
                String what = later ? "a tool threw an exception inside its stream" : "a tool threw an exception";
                if (broken.isEmpty()) {
                    R.fail("otel_spans", what + ", and its span never ended, so nobody will see it. End the span when the tool throws, too.",
                            "one span with the status ERROR", "(no span)");
                    return;
                }
                var x = broken.get(0);
                if (x.getStatus().getStatusCode() != StatusCode.ERROR || x.getEvents().stream().noneMatch(e -> e.getName().equals("exception"))) {
                    R.fail("otel_spans", what + ". Its span should show it: the exception recorded, and the status ERROR.", "status ERROR and an exception",
                            "status " + x.getStatus().getStatusCode() + (x.getEvents().isEmpty() ? ", no exception" : ", and " + x.getEvents().get(0).getName()));
                    return;
                }
                if (answer.error().isMissingNode() && !answer.result().path("isError").asBoolean()) {
                    R.fail("otel_spans", what + ", but the caller got an answer as if all was well. Throw the exception again after you recorded it.",
                            "an error for the caller", answer.last().toString());
                    return;
                }
            }
            // A client that declares no capabilities at all: chapter 3's rollback_deploy refuses it before the tool runs.
            var refused = m.tool("rollback_deploy", Map.of("handle", "rb_check"));
            if (refused.error().path("code").asInt() != -32021) {
                R.fail("otel_spans", "your wrapper took something away from a tool. rollback_deploy must still refuse a client that cannot show a form (chapter 3): "
                        + "give the new tool the original's requiredCapabilities() too.", "error -32021", refused.last().toString());
                return;
            }
            R.pass("otel_spans", "Each tool call has its span, named and tagged with the MCP conventions. The failed lookup is marked tool_error, and the "
                    + "export's span lasts as long as its work.");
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
                R.fail("trace_context", "the request carried a traceparent in _meta, but its tool span is in another trace. parent(...) should take "
                        + "the caller's context out of meta.", "trace " + trace + ", parent " + parent,
                        "trace " + s.getTraceId() + ", parent " + s.getParentSpanId());
                return;
            }
            client().tool("draft_status", Map.of("handle", "rb_check"));
            var plain = toolSpans("draft_status");
            if (plain.isEmpty()) {
                R.fail("trace_context", "a call without a traceparent left no span at all. Spring Boot keeps one trace in ten: finish otel_spans first "
                        + "(management.tracing.sampling.probability=1.0).", "a span named tools/call draft_status", "(no span)");
                return;
            }
            if (!io.opentelemetry.api.trace.SpanId.isValid(plain.get(0).getParentSpanId())) {
                R.fail("trace_context", "a call without a traceparent should stay inside the trace of its own HTTP request, as before: then parent(...) is "
                        + "the current context.", "a parent span in Opsdesk", "no parent");
                return;
            }
            R.pass("trace_context", "A call carrying _meta.traceparent was recorded inside the caller's trace, as a child of the caller's span.");
        });
    }
}
