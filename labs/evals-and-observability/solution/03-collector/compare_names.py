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

from opentelemetry.instrumentation.genai.openai import OpenAIInstrumentor  # noqa: E402

OpenAIInstrumentor().instrument()
from ledgerline.agent import Ledgerline  # noqa: E402

Ledgerline().answer("compare", "T101", QUESTION)
chats = [s for s in memory.get_finished_spans() if s.name.startswith("chat")]
hand = next(s for s in chats if s.instrumentation_scope.name == "ledgerline")
lib = next(s for s in chats if s.instrumentation_scope.name != "ledgerline")  # opentelemetry.instrumentation.genai.openai
names = lambda s: {k for k in s.attributes if k.startswith("gen_ai.")}  # noqa: E731
data = reader.get_metrics_data()
skew = {"only_hand": sorted(names(hand) - names(lib)), "only_instrumentation": sorted(names(lib) - names(hand)),
        "metrics": sorted({m.name for rm in data.resource_metrics for sm in rm.scope_metrics for m in sm.metrics})}
json.dump(skew, open("skew.json", "w"), indent=1)
print(json.dumps(skew, indent=1))
FINISH = "gen_ai.response.finish_reasons"
print("finish reasons:", list(hand.attributes[FINISH]), "by hand,", list(lib.attributes[FINISH]), "from the library")
