"""Compare Ledgerline's hand-made chat spans (chapter 2) with the spans of the official OpenAI instrumentation
(opentelemetry-instrumentation-openai-v2), on the same recorded question, and write the differences to skew.json.

  python compare_names.py
"""
import json
import os
import tempfile

from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from ledgerline import telemetry

QUESTION = "GST on a saree priced at Rs 1,001 a piece?"
memory = InMemorySpanExporter()
telemetry.setup(memory)
reader = InMemoryMetricReader()
metrics.set_meter_provider(MeterProvider(metric_readers=[reader]))
os.environ.setdefault("LEDGERLINE_DB", tempfile.mktemp(suffix=".db"))

# TODO (task version_skew): switch the official instrumentation on before Ledgerline is imported
# TODO (task version_skew): (from opentelemetry.instrumentation.openai_v2 import OpenAIInstrumentor; OpenAIInstrumentor().instrument()),
# TODO (task version_skew): ask QUESTION once (trader T101), then compare the first hand-made chat span (scope "ledgerline")
# TODO (task version_skew): with the first chat span from any other scope (the instrumentation's): s.instrumentation_scope.name.
# TODO (task version_skew): write skew.json with "only_hand" and "only_instrumentation" (sorted gen_ai.* attribute names
# TODO (task version_skew): found on one side only) and "metrics" (the sorted names of every metric the reader collected).
