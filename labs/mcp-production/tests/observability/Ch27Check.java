package com.opsdesk.check;

import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.modelcontextprotocol.modern.McpSchema;
import io.modelcontextprotocol.modern.server.McpSyncResponse;
import io.modelcontextprotocol.modern.server.feature.McpSyncTool;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;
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
    /** For OpenTelemetry's own API: the span that was current while a tool of this check did its work. */
    static final Map<String, String> CURRENT = new ConcurrentHashMap<>();
    /** The tools whose exception came out of the learner's wrapper again. */
    static final Set<String> THROWN = ConcurrentHashMap.newKeySet();

    @TestConfiguration
    static class Collect {
        @Bean
        InMemorySpanExporter checkSpans() {
            return SPANS;
        }

        /**
         * Two tools that break, and two whose work Spring records with a span of its own: of each pair, one at once and one
         * inside its stream. They are there before Opsdesk is ready, so they get wrapped too.
         */
        @Bean
        SmartInitializingSingleton checkTools(InMemorySyncToolRepository tools, ObservationRegistry spring) {
            return () -> {
                tools.add(McpSyncTool.of(tool("check_breaks"), (ctx, request) -> {
                    throw new IllegalStateException("this tool breaks on purpose");
                }));
                tools.add(McpSyncTool.of(tool("check_breaks_later"), (ctx, request) -> McpSyncResponse.streaming(notifier -> {
                    throw new IllegalStateException("this tool breaks on purpose");
                })));
                tools.add(McpSyncTool.of(tool("check_works"), (ctx, request) -> McpSyncResponse.result(work("check_works", spring))));
                tools.add(McpSyncTool.of(tool("check_works_later"), (ctx, request) ->
                        McpSyncResponse.streaming(notifier -> work("check_works_later", spring))));
            };
        }

        /** As a call to a model does it: Spring records a span for this work, wherever Spring thinks that it is. */
        static McpSchema.CallToolOutcome work(String tool, ObservationRegistry spring) {
            CURRENT.put(tool, Span.current().getSpanContext().getSpanId());
            return Observation.createNotStarted("check.work", spring).contextualName("the work of " + tool).observe(() ->
                    McpSchema.CallToolResult.builder().content(List.of(McpSchema.TextContent.builder("done").build())).isError(false).build());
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

    @Autowired
    org.springframework.core.env.Environment env;

    @Autowired
    InMemorySyncToolRepository tools;

    /** Notes whether an exception comes out of the tool as the learner wrapped it. */
    void watch(String name) {
        McpSyncTool wrapped = tools.find(null, name);
        tools.remove(name);
        tools.add(McpSyncTool.of(wrapped.definition(), wrapped.requiredCapabilities(), (ctx, request) -> {
            try {
                var response = wrapped.handler().call(ctx, request);
                if (response instanceof McpSyncResponse.Streaming<McpSchema.CallToolOutcome> later) {
                    return McpSyncResponse.streaming(notifier -> {
                        try {
                            return later.body().run(notifier);
                        } catch (RuntimeException e) {
                            THROWN.add(name);
                            throw e;
                        }
                    });
                }
                return response;
            } catch (RuntimeException e) {
                THROWN.add(name);
                throw e;
            }
        }));
    }

    Modern client() {
        var m = new Modern(PORT);
        m.extraHeaders.put("Authorization", "Bearer " + AUTH.token("http://localhost:8080/mcp",
                List.of("incidents:read", "incidents:write"), "check-engineer", Map.of("team", "payments")));
        return m;
    }

    List<SpanData> toolSpans(String tool) {
        return spans("tools/call " + tool);
    }

    List<SpanData> spans(String name) {
        tracing.forceFlush().join(5, java.util.concurrent.TimeUnit.SECONDS);
        return SPANS.getFinishedSpanItems().stream().filter(s -> s.getName().equals(name)).toList();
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
            var first = m.tool("search_incidents", Map.of("service", "CHECKOUT"));
            if (first.last().toString().contains("Unknown tool")) {
                R.fail("otel_spans", "Opsdesk has no tool search_incidents any more. Your method took the tools out of the repository; after each remove(name), the wrapped one has to go in: tools.add(...).",
                        "the same tools as before", "Unknown tool: search_incidents");
                return;
            }
            for (int i = 0; i < 2; i++) m.tool("search_incidents", Map.of("service", "CHECKOUT"));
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
            double share = env.getProperty("management.tracing.sampling.probability", Double.class, 0.1);
            if (share < 1) {
                R.fail("otel_spans", "all three spans arrived by luck: Opsdesk keeps only a share of " + share + " of its traces. In this lab, keep them all.",
                        "management.tracing.sampling.probability=1.0", String.valueOf(share));
                return;
            }
            var s = spans.get(0);
            if (!"tools/call".equals(attr(s, "mcp.method.name")) || !"search_incidents".equals(attr(s, "gen_ai.tool.name"))
                    || !"execute_tool".equals(attr(s, "gen_ai.operation.name"))) {
                R.fail("otel_spans", "three facts belong on the span as tags: mcp.method.name, gen_ai.operation.name and gen_ai.tool.name.",
                        "tools/call, execute_tool, search_incidents", s.getAttributes().toString());
                return;
            }
            if (s.getKind() != SpanKind.SERVER || !"2026-07-28".equals(attr(s, "mcp.protocol.version"))) {
                R.fail("otel_spans", "two things about the span: its kind is SERVER (Span.Kind.SERVER), and its tag mcp.protocol.version is the version of "
                        + "this request (ctx.protocolVersion()).", "SERVER, 2026-07-28", s.getKind() + ", " + attr(s, "mcp.protocol.version"));
                return;
            }
            var bad = toolSpans("get_incident");
            if (bad.isEmpty()) {
                R.fail("otel_spans", "search_incidents has its spans. get_incident was called too, and has none: wrap every tool, not only some. tools.list(null, null).tools() gives you all of them.",
                        "a span tools/call get_incident", seen());
                return;
            }
            if (!"tool_error".equals(attr(bad.get(0), "error.type"))) {
                R.fail("otel_spans", "get_incident for an unknown id answers isError: its span should say error.type tool_error (finish(...)).",
                        "error.type=tool_error", bad.get(0).getAttributes().toString());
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
            for (String name : List.of("check_works", "check_works_later")) {
                boolean later = name.endsWith("later");
                m.tool(name, Map.of());
                var own = toolSpans(name);
                var inner = spans("the work of " + name);
                if (own.isEmpty() && !inner.isEmpty()) {
                    R.fail("otel_spans", "Opsdesk's own tools have their spans, and a tool that came in a moment later has none (this check brings four). Wrap the tools when Opsdesk is ready, and all of them are "
                            + "there: that is ApplicationReadyEvent.", "a span tools/call " + name, seen());
                    return;
                }
                if (own.isEmpty() || inner.isEmpty()) {
                    R.fail("otel_spans", "a tool of this check that " + (later ? "answers with a Streaming" : "answers at once") + " has no span, or its work was never done.",
                            "a span tools/call " + name + ", and its work under it", seen());
                    return;
                }
                String id = own.get(0).getSpanId();
                if (id.equals(inner.get(0).getParentSpanId())) continue;
                if (id.equals(CURRENT.get(name))) {
                    R.fail("otel_spans", "what Spring records while a tool works, such as a call to a model, stands beside the tool's span, not under it. Spring does not see "
                            + "a span that OpenTelemetry's makeCurrent() made current. Use Spring's tracer: tracer.withSpan(span).", "the tool's work under the tool's span",
                            "the work is under another span");
                } else {
                    R.fail("otel_spans", (later ? "the body of a Streaming ran outside the tool's span" : "a tool did its work outside its span") + ". Then nobody can see "
                            + "what the tool spent its time on. Make the span the current one while the " + (later ? "body" : "original handler") + " runs: withSpan(span), in a try.",
                            "the tool's work under the tool's span", "the work is under another span");
                }
                return;
            }
            for (String name : List.of("check_breaks", "check_breaks_later")) {
                boolean later = name.endsWith("later");
                watch(name);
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
                if (!THROWN.contains(name)) {
                    R.fail("otel_spans", what + ", and your wrapper kept it for itself. Throw it again after you recorded it: what the caller hears about it is not the "
                            + "wrapper's business.", "the exception goes on", "the wrapper answered: " + answer.last().path("result"));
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
                R.fail("trace_context", "the request carried a traceparent in _meta, but its tool span is in another trace. spanBuilder(meta) should "
                        + "take the caller's trace out of meta.", "trace " + trace + ", parent " + parent,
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
                R.fail("trace_context", "a call without a traceparent should stay inside the trace of its own HTTP request, as before: then the parent is "
                        + "the span that is current.", "a parent span in Opsdesk", "no parent");
                return;
            }
            R.pass("trace_context", "A call carrying _meta.traceparent was recorded inside the caller's trace, as a child of the caller's span.");
        });
    }
}
