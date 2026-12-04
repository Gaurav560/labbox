"""Tracing setup: one TracerProvider for Ledgerline, sending spans wherever the caller says."""
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

TRACER = trace.get_tracer("ledgerline")


def setup(exporter) -> TracerProvider:
    """Send every finished span to the exporter. Call once, before Ledgerline answers anything."""
    provider = TracerProvider(resource=Resource.create({"service.name": "ledgerline"}))
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return provider
