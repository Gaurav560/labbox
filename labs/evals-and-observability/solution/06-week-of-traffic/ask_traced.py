"""Ask Ledgerline a few recorded questions with tracing on, so spans reach the Collector.
With LEDGERLINE_CAPTURE_CONTENT=1 the chat spans carry the messages too.

  python ask_traced.py
"""
import os
import tempfile

from ledgerline import telemetry

provider = telemetry.setup()
os.environ.setdefault("LEDGERLINE_DB", os.path.join(tempfile.mkdtemp(), "ledgerline.db"))
from ledgerline.agent import Ledgerline  # noqa: E402

bot = Ledgerline()
for n, (trader, q) in enumerate([("T101", "GST on a saree priced at Rs 1,001 a piece?"), ("T109", "24AYTPJ8814D1Z8 sahi hai kya?"),
                                 ("T101", "Do I need an e-way bill for goods worth Rs 48,000 plus 5% GST?")]):
    print(q, "->", bot.answer(f"traced-{n}", trader, q)[:80])
provider.shutdown()  # send the last batch before the program ends
