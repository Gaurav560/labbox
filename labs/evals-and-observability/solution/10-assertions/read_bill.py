"""How well does today's model read a supplier's bill from a picture? We draw the bills ourselves, so we know what is on them.

  python read_bill.py          the bills at full size, 900 pixels wide
  python read_bill.py 300      the same bills as small pictures, 300 pixels wide
"""
import base64
import io
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont

from ledgerline import gstin

BILLS = [
    {"supplier": "KAMAL YARN AGENCY", "invoice_no": "KY/0871", "date": "11-12-2026", "gstin": "24CKRPL3945N1ZF",
     "taxable": 30100.00, "cgst": 752.50, "sgst": 752.50, "total": 31605.00},
    {"supplier": "NARMADA PRINTS", "invoice_no": "NP-2261", "date": "03-12-2026", "gstin": "24BQKPP7310M1ZI",
     "taxable": 68640.00, "cgst": 1716.00, "sgst": 1716.00, "total": 72072.00},
    {"supplier": "SHREE AMBICA SAREES", "invoice_no": "SA/5508", "date": "08-12-2026", "gstin": "24AFRPA2290L1ZB",
     "taxable": 113850.00, "cgst": 6831.00, "sgst": 6831.00, "total": 127512.00},
]
FIELDS = list(BILLS[0])
PROMPT = (f"Read this bill. Answer as JSON with the keys {', '.join(FIELDS)}. gstin is the supplier's GSTIN. "
          "Amounts are plain numbers. Give null for a value that you cannot read.")


def draw(bill: dict, width: int) -> Image.Image:
    """The bill as a picture, as wide as you ask."""
    img = Image.new("RGB", (900, 420), "white")
    pen = ImageDraw.Draw(img)
    lines = [(30, 25, bill["supplier"], 34), (620, 28, "TAX INVOICE", 26),
             (30, 80, f"Ring Road, Surat   GSTIN {bill['gstin']}", 20), (560, 80, f"No. {bill['invoice_no']}   Date {bill['date']}", 20)]
    for n, (name, key) in enumerate([("Taxable value", "taxable"), ("CGST", "cgst"), ("SGST", "sgst"), ("Total", "total")]):
        lines += [(520, 200 + 45 * n, name, 24), (740, 200 + 45 * n, f"{bill[key]:,.2f}", 24)]
    for x, y, text, size in lines:
        pen.text((x, y), text, fill="black", font=ImageFont.load_default(size))
    return img.resize((width, 420 * width // 900), Image.BILINEAR)


def read(picture: Image.Image) -> dict:
    """What the model reads. A picture goes to a model as text too: its bytes in base64, inside a data URL."""
    png = io.BytesIO()
    picture.save(png, "PNG")
    url = "data:image/png;base64," + base64.b64encode(png.getvalue()).decode()
    client = OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"])  # the gateway, not replay
    reply = client.chat.completions.create(model="lab-chat", temperature=0, response_format={"type": "json_object"}, messages=[
        {"role": "user", "content": [{"type": "text", "text": PROMPT}, {"type": "image_url", "image_url": {"url": url}}]}])
    return json.loads(reply.choices[0].message.content)


def suspicious(got: dict) -> dict:
    """What code can say about a reading when nobody knows the truth: field -> what does not fit."""
    found = {}
    if not gstin.validate(got.get("gstin"))["valid"]:
        found["gstin"] = "the check character does not fit"
    if abs(sum(got.get(key) or 0 for key in ("taxable", "cgst", "sgst")) - (got.get("total") or 0)) > 0.01:
        found["total"] = "the amounts do not add up"
    return found


if __name__ == "__main__":
    width = int(sys.argv[1]) if len(sys.argv) > 1 else 900
    with ThreadPoolExecutor(3) as pool:
        readings = list(pool.map(read, [draw(bill, width) for bill in BILLS]))
    right = 0
    for bill, got in zip(BILLS, readings):
        flags = suspicious(got)
        for field in FIELDS:
            if got.get(field) == bill[field]:
                right += 1
            else:
                print(f"{field:11} is {bill[field]}, read {got.get(field)}: {flags.get(field, 'NO CHECK SEES IT')}")
    print(f"{width} pixels wide: {right} of {len(BILLS) * len(FIELDS)} fields right")
