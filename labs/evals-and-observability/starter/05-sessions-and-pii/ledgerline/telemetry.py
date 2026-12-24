"""Tracing setup: one TracerProvider for Ledgerline, sending spans to an exporter (default: the Collector, over OTLP)."""
import os

from opentelemetry import baggage, trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor

TRACER = trace.get_tracer("ledgerline")
COLLECTOR = "http://127.0.0.1:4318/v1/traces"
KEYS = ("gen_ai.conversation.id", "ledgerline.trader_id")  # the baggage entries every span should carry


class BaggageToAttributes(SpanProcessor):
    """Copies the KEYS baggage entries onto every span when it starts."""

    def on_start(self, span, parent_context=None):
        # TODO (task conversation_ids): copy the KEYS entries from the baggage onto this new span. A span that starts
        # TODO (task conversation_ids): outside a trader's turn finds nothing in the baggage, and stays as it is.
        pass


def setup(exporter=None) -> TracerProvider:
    """With no exporter, batch spans to the Collector (OTLP over HTTP). Call once, before Ledgerline answers anything."""
    provider = TracerProvider(resource=Resource.create({"service.name": "ledgerline"}))
    provider.add_span_processor(BaggageToAttributes())  # first, so the ids are on the span before it is exported
    if exporter is None:
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=os.environ.get("LEDGERLINE_OTLP", COLLECTOR))))
    else:
        provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return provider
