"""Compare Ledgerline's hand-made chat spans (chapter 2) with the spans of the official OpenAI instrumentation
(opentelemetry-instrumentation-genai-openai), on the same recorded question, and write the differences to skew.json.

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
os.environ.setdefault("LEDGERLINE_DB", os.path.join(tempfile.mkdtemp(), "ledgerline.db"))

# TODO (task version_skew): switch the OpenAI instrumentation library on, then import Ledgerline and ask QUESTION once, as
# TODO (task version_skew): trader T101. Each model call now leaves two chat spans, yours and the library's.
# TODO (task version_skew): Compare the first of each, and write what differs, and the names of the library's metrics, to
# TODO (task version_skew): skew.json.
