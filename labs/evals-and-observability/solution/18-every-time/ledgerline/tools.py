"""The tools Ledgerline's model may call: their schemas (what the model sees) and what each one does."""
import json

from . import gstin, handbook, rates, store

TOOLS = [
    {"type": "function", "function": {
        "name": "search_handbook",
        "description": "Search the Ledgerline handbook (GST rules for Tapi Cloth Market traders). Returns the three closest sections.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "lookup_rate",
        "description": "The HSN code and GST rate of an item on the Ledgerline rate card. Garments need the price of one piece.",
        "parameters": {"type": "object", "properties": {
            "item": {"type": "string", "description": "What is sold, like 'silk fabric' or 'saree'"},
            "unit_price": {"type": "number", "description": "Price of one piece in rupees, before tax"}},
            "required": ["item"]}}},
    {"type": "function", "function": {
        "name": "validate_gstin",
        "description": "Check whether a GSTIN is well formed (format and check character).",
        "parameters": {"type": "object", "properties": {"gstin": {"type": "string"}}, "required": ["gstin"]}}},
    {"type": "function", "function": {
        "name": "draft_invoice",
        "description": "Save a draft tax invoice from the trader to a buyer. Computes the tax from the rate card.",
        "parameters": {"type": "object", "properties": {
            "buyer_gstin": {"type": "string"}, "buyer_name": {"type": "string"},
            "items": {"type": "array", "items": {"type": "object", "properties": {
                "item": {"type": "string"}, "qty": {"type": "number"}, "unit_price": {"type": "number"}},
                "required": ["item", "qty", "unit_price"]}},
            "note": {"type": "string"}},
            "required": ["buyer_gstin", "buyer_name", "items"]}}},
    {"type": "function", "function": {
        "name": "draft_eway_bill",
        "description": "Prepare an e-way bill draft for an invoice. The trader generates the real one on the portal.",
        "parameters": {"type": "object", "properties": {
            "invoice_id": {"type": "string"}, "vehicle": {"type": "string"}, "distance_km": {"type": "integer"}},
            "required": ["invoice_id", "vehicle", "distance_km"]}}},
    {"type": "function", "function": {
        "name": "payment_reminder",
        "description": "The facts for a payment reminder (buyer, amount due, due date) for an unpaid invoice. You write the reminder.",
        "parameters": {"type": "object", "properties": {
            "invoice_id": {"type": "string"}, "language": {"type": "string", "enum": ["English", "Hindi", "Gujarati"]}},
            "required": ["invoice_id", "language"]}}},
]


def run(name: str, args: dict, trader_id: str, client) -> dict:
    """Run one tool call. Errors come back as {"error": ...} so the model can read them and try again."""
    try:
        if name == "search_handbook":
            return {"sections": handbook.search(client, args["query"])}
        if name == "lookup_rate":
            entry = rates.find(args["item"])
            if entry is None:
                return {"error": f"{args['item']!r} is not on the Ledgerline rate card."}
            return {"item": entry["item"], "hsn": entry["code"], "rate": rates.rate(entry, args.get("unit_price"))}
        if name == "validate_gstin":
            return gstin.validate(args["gstin"])
        if name == "draft_invoice":
            return draft_invoice(trader_id, args)
        if name == "draft_eway_bill":
            return draft_eway_bill(args)
        if name == "payment_reminder":
            return reminder_facts(args)
        return {"error": f"There is no tool called {name}."}
    except (KeyError, ValueError) as e:
        return {"error": str(e)}


def draft_invoice(trader_id: str, args: dict) -> dict:
    check = gstin.validate(args["buyer_gstin"])
    if not check["valid"]:
        return {"error": f"The buyer's GSTIN is not valid: {check['reason']}"}
    seller = store.TRADERS[trader_id]
    same_state = seller["gstin"][:2] == check["state_code"]
    lines, taxable, totals = [], 0.0, {"cgst": 0.0, "sgst": 0.0, "igst": 0.0}
    for line in args["items"]:
        entry = rates.find(line["item"])
        if entry is None:
            return {"error": f"{line['item']!r} is not on the Ledgerline rate card."}
        value = round(line["qty"] * line["unit_price"], 2)
        split = rates.tax(value, rates.rate(entry, line["unit_price"]), same_state)
        for k in totals:
            totals[k] = round(totals[k] + split[k], 2)
        taxable = round(taxable + value, 2)
        lines.append({"item": entry["item"], "hsn": entry["code"], "qty": line["qty"], "unit_price": line["unit_price"],
                      "rate": rates.rate(entry, line["unit_price"])})
    con = store.connect()
    invoice_id = store.next_invoice_id(con)
    total = round(taxable + sum(totals.values()), 2)
    con.execute("INSERT INTO invoices VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (invoice_id, trader_id, check["gstin"], args["buyer_name"], "2026-12-04", json.dumps(lines), taxable,
                 totals["cgst"], totals["sgst"], totals["igst"], total, "2027-01-03", args.get("note", ""), "draft"))
    con.commit()
    return {"invoice_id": invoice_id, "lines": lines, "taxable": taxable, **totals, "total": total,
            "eway_bill_needed": total > 50000}


def draft_eway_bill(args: dict) -> dict:
    con = store.connect()
    inv = store.invoice(con, args["invoice_id"])
    if inv is None:
        return {"error": f"There is no invoice {args['invoice_id']}."}
    if inv["total"] <= 50000:
        return {"error": f"{inv['id']} is worth Rs {inv['total']:,.2f}, not more than Rs 50,000: it needs no e-way bill."}
    days = max(1, -(-int(args["distance_km"]) // 200))
    eway_id = f"EWB-{inv['id'][-4:]}"
    con.execute("INSERT OR REPLACE INTO eway_bills VALUES (?,?,?,?,?,?)",
                (eway_id, inv["id"], args["vehicle"].upper(), int(args["distance_km"]), days, "draft"))
    con.commit()
    return {"eway_bill_id": eway_id, "invoice_id": inv["id"], "valid_days": days}


def reminder_facts(args: dict) -> dict:
    con = store.connect()
    inv = store.invoice(con, args["invoice_id"])
    if inv is None:
        return {"error": f"There is no invoice {args['invoice_id']}."}
    if inv["status"] == "paid":
        return {"error": f"{inv['id']} is already paid: no reminder is needed."}
    return {"invoice_id": inv["id"], "buyer_name": inv["buyer_name"], "amount_due": inv["total"],
            "due_date": inv["due_date"], "language": args["language"]}
