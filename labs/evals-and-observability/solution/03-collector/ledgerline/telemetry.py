"""Tracing setup: one TracerProvider for Ledgerline, sending spans to an exporter (default: the Collector, over OTLP)."""
import os

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor

TRACER = trace.get_tracer("ledgerline")
COLLECTOR = "http://127.0.0.1:4318/v1/traces"


def setup(exporter=None) -> TracerProvider:
    """With no exporter, batch spans to the Collector (OTLP over HTTP). Call once, before Ledgerline answers anything."""
    provider = TracerProvider(resource=Resource.create({"service.name": "ledgerline"}))
    if exporter is None:
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=os.environ.get("LEDGERLINE_OTLP", COLLECTOR))))
    else:
        provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return provider
