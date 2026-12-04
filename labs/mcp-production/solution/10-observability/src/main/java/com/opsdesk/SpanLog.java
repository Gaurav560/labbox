package com.opsdesk;

import java.util.Collection;
import java.util.concurrent.TimeUnit;

import io.opentelemetry.sdk.common.CompletableResultCode;
import io.opentelemetry.sdk.trace.data.SpanData;
import io.opentelemetry.sdk.trace.export.SpanExporter;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/**
 * Writes every finished span to the log, one line each, so you can see traces in the lab without a tracing backend.
 * In production, spans go to an OpenTelemetry collector instead (management.opentelemetry.tracing.export.otlp.endpoint).
 */
@Component
public class SpanLog implements SpanExporter {

    private static final Logger log = LoggerFactory.getLogger(SpanLog.class);

    @Override
    public CompletableResultCode export(Collection<SpanData> spans) {
        for (SpanData s : spans) {
            log.info("span name=\"{}\" trace={} span={} parent={} ms={} status={} attributes={}", s.getName(), s.getTraceId(),
                    s.getSpanId(), s.getParentSpanId(), TimeUnit.NANOSECONDS.toMillis(s.getEndEpochNanos() - s.getStartEpochNanos()),
                    s.getStatus().getStatusCode(), s.getAttributes().asMap());
        }
        return CompletableResultCode.ofSuccess();
    }

    @Override
    public CompletableResultCode flush() {
        return CompletableResultCode.ofSuccess();
    }

    @Override
    public CompletableResultCode shutdown() {
        return CompletableResultCode.ofSuccess();
    }
}
