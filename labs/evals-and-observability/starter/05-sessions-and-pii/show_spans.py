"""Ask Ledgerline one question (through the replay server) and print the spans it recorded, as a tree.

  python show_spans.py "GST on a saree priced at Rs 1,001 a piece?"
"""
import json
import os
import sys
import tempfile

from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from ledgerline import telemetry

memory = InMemorySpanExporter()
telemetry.setup(memory)
os.environ.setdefault("LEDGERLINE_DB", os.path.join(tempfile.mkdtemp(), "ledgerline.db"))
from ledgerline.agent import Ledgerline  # noqa: E402

question = sys.argv[1] if len(sys.argv) > 1 else "GST on a saree priced at Rs 1,001 a piece?"
print("reply:", Ledgerline().answer("show", "T101", question))
spans = memory.get_finished_spans()
children = {}
for s in spans:
    children.setdefault(s.parent.span_id if s.parent else None, []).append(s)


def show(span, depth):
    ms = (span.end_time - span.start_time) / 1e6
    attrs = {k: v for k, v in span.attributes.items() if k.startswith(("gen_ai.", "ledgerline."))}
    print("  " * depth + f"{span.name} [{span.kind.name}] {ms:.0f} ms " + json.dumps(attrs, ensure_ascii=False))
    for c in sorted(children.get(span.context.span_id, []), key=lambda c: c.start_time):
        show(c, depth + 1)


for root in children.get(None, []):
    show(root, 0)
