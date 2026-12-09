"""Pro and payments (owner, 9 December; app/billing.py): prices with GST, the free lessons, orders, signature
verification, the webhook, terms that add up and end."""
import hashlib
import hmac
import json
import random
from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import billing
from app.config import get_settings
from app.db import engine
from app.labs import get_lab
from app.models import Payment, User, utcnow

LAB = "python-basics"


@pytest.fixture(scope="module")
def api() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def paywall(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "PAYWALL", True)


def signup(api: TestClient) -> tuple[dict, int]:
    r = api.post("/api/auth/signup", json={"username": f"payer{random.randint(0, 10**8)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    api.cookies.clear()
    uid = r.json()["user"]["id"]
    with Session(engine) as s:  # a free learner, whatever the site's "everyone is Pro" setting says
        u = s.get(User, uid)
        u.plan, u.pro_until = "free", None
        s.add(u)
        s.commit()
    return {"Authorization": f"Bearer {r.json()['token']}"}, uid


def sign(order_id: str, payment_id: str, secret: str = "fake-secret") -> str:
    return hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


def buy(api: TestClient, h: dict, plan: str = "pro_6m") -> dict:
    order = api.post("/api/billing/order", headers=h, json={"plan": plan}).json()
    pay = f"pay_{random.randint(0, 10**9)}"
    r = api.post("/api/billing/verify", headers=h, json={"razorpay_order_id": order["order_id"], "razorpay_payment_id": pay,
                                                          "razorpay_signature": sign(order["order_id"], pay)})
    assert r.status_code == 200, r.text
    return {"order": order, "payment_id": pay, "me": r.json()}


def test_prices_include_gst(api):
    plans = {p["id"]: p for p in api.get("/api/billing/plans").json()}
    # Prices include GST (owner, 9 December): Rs 4,999 and Rs 7,999 are what the buyer pays.
    assert plans["pro_6m"]["total_paise"] == 499_900 and plans["pro_6m"]["base_paise"] == 423_644
    assert plans["pro_12m"]["total_paise"] == 799_900 and plans["pro_12m"]["gst_paise"] == 122_019


def test_a_free_learner_gets_the_first_five_steps_of_chapter_one(api):
    h, _ = signup(api)
    lab = get_lab(LAB)
    first, second = lab.chapters[0].id, lab.chapters[1].id
    c = api.get(f"/api/labs/{LAB}/chapters/{first}", headers=h).json()
    assert len(c["steps"]) == 5 and c["locked_from"] == 5 and c["total_steps"] == len(lab.chapter_steps(first))
    assert api.get(f"/api/labs/{LAB}/chapters/{second}", headers=h).status_code == 402
    assert api.get(f"/api/labs/{LAB}/chapters/{first}/steps/6/code", headers=h).status_code == 402
    assert api.post(f"/api/labs/{LAB}/check", headers=h, json={"chapter_id": second}).status_code == 402
    detail = api.get(f"/api/labs/{LAB}", headers=h).json()
    assert detail["chapters"][0]["locked"] is False and all(ch["locked"] for ch in detail["chapters"][1:])
    assert api.get("/api/me", headers=h).json()["plan"] == "free"


def test_a_late_task_in_chapter_one_needs_pro(api):
    h, uid = signup(api)
    lab = get_lab(LAB)
    first = lab.chapters[0].id
    free = billing.free_tasks(lab, first)
    late = [t.id for t in lab.chapter(first).tasks if t.id not in free]
    if not late:
        pytest.skip("chapter 1 of this lab has no task after the free steps")
    assert api.post(f"/api/labs/{LAB}/chapters/{first}/tasks/{late[0]}/hint", headers=h).status_code == 402


def test_paying_opens_everything_for_six_months(api):
    h, uid = signup(api)
    got = buy(api, h)
    until = got["me"]["pro_until"]
    assert got["me"]["pro"] is True and until is not None
    me = api.get("/api/me", headers=h).json()
    assert me["plan"] == "pro"
    second = get_lab(LAB).chapters[1].id
    assert api.get(f"/api/labs/{LAB}/chapters/{second}", headers=h).status_code == 200
    with Session(engine) as s:
        u = s.get(User, uid)
        days = (u.pro_until - utcnow().replace(tzinfo=None) if u.pro_until.tzinfo is None else u.pro_until - utcnow()).days
        assert 180 <= days <= 185
        p = s.exec(select(Payment).where(Payment.razorpay_order_id == got["order"]["order_id"])).one()
        assert p.status == "paid" and p.amount_paise == 499_900 and p.paid_via == "checkout"


def test_a_second_purchase_adds_its_months(api):
    h, uid = signup(api)
    buy(api, h, "pro_6m")
    buy(api, h, "pro_12m")
    with Session(engine) as s:
        u = s.get(User, uid)
        end = u.pro_until if u.pro_until.tzinfo is None else u.pro_until.replace(tzinfo=None)
        days = (end - utcnow().replace(tzinfo=None)).days
        assert 540 <= days <= 552


def test_a_bad_signature_grants_nothing(api):
    h, uid = signup(api)
    order = api.post("/api/billing/order", headers=h, json={"plan": "pro_6m"}).json()
    r = api.post("/api/billing/verify", headers=h, json={"razorpay_order_id": order["order_id"], "razorpay_payment_id": "pay_x",
                                                          "razorpay_signature": "0" * 64})
    assert r.status_code == 400
    assert api.get("/api/me", headers=h).json()["plan"] == "free"


def test_someone_elses_order_cannot_be_verified(api):
    h1, _ = signup(api)
    h2, _ = signup(api)
    order = api.post("/api/billing/order", headers=h1, json={"plan": "pro_6m"}).json()
    r = api.post("/api/billing/verify", headers=h2, json={"razorpay_order_id": order["order_id"], "razorpay_payment_id": "pay_y",
                                                           "razorpay_signature": sign(order["order_id"], "pay_y")})
    assert r.status_code == 404


def test_verifying_twice_extends_once(api):
    h, uid = signup(api)
    got = buy(api, h)
    again = api.post("/api/billing/verify", headers=h, json={"razorpay_order_id": got["order"]["order_id"],
                     "razorpay_payment_id": got["payment_id"], "razorpay_signature": sign(got["order"]["order_id"], got["payment_id"])})
    assert again.status_code == 200 and again.json()["pro_until"] == got["me"]["pro_until"]


def hook(api: TestClient, payload: dict, secret: str = "test-hook-secret"):
    body = json.dumps(payload).encode()
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return api.post("/api/billing/webhook", content=body, headers={"X-Razorpay-Signature": sig, "Content-Type": "application/json"})


def test_the_webhook_grants_a_payment_the_page_never_reported(api):
    h, uid = signup(api)
    order = api.post("/api/billing/order", headers=h, json={"plan": "pro_12m"}).json()
    event = {"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_hook1", "order_id": order["order_id"], "amount": 799_900}}}}
    assert hook(api, event, "wrong").status_code == 400
    assert hook(api, event).json() == {"result": "granted"}
    assert hook(api, event).json() == {"result": "granted"}  # idempotent
    assert api.get("/api/me", headers=h).json()["plan"] == "pro"
    with Session(engine) as s:
        assert s.exec(select(Payment).where(Payment.razorpay_order_id == order["order_id"])).one().paid_via == "webhook"


def test_the_webhook_refuses_a_wrong_amount(api):
    h, _ = signup(api)
    order = api.post("/api/billing/order", headers=h, json={"plan": "pro_12m"}).json()
    event = {"event": "order.paid", "payload": {"payment": {"entity": {"id": "pay_hook2", "order_id": order["order_id"], "amount": 100}}}}
    assert hook(api, event).json() == {"result": "amount mismatch"}
    assert api.get("/api/me", headers=h).json()["plan"] == "free"


def test_an_ended_term_reads_as_free(api):
    h, uid = signup(api)
    with Session(engine) as s:
        u = s.get(User, uid)
        u.plan, u.pro_until = "pro", utcnow() - timedelta(days=1)
        s.add(u)
        s.commit()
    assert api.get("/api/me", headers=h).json()["plan"] == "free"
    assert api.get(f"/api/labs/{LAB}/chapters/{get_lab(LAB).chapters[1].id}", headers=h).status_code == 402


def test_pro_with_no_end_stays_open(api):
    h, uid = signup(api)
    with Session(engine) as s:
        u = s.get(User, uid)
        u.plan, u.pro_until = "pro", None
        s.add(u)
        s.commit()
    assert api.get(f"/api/labs/{LAB}/chapters/{get_lab(LAB).chapters[1].id}", headers=h).status_code == 200


def test_add_months_keeps_the_day_or_the_months_end():
    from datetime import datetime
    assert billing.add_months(datetime(2026, 8, 31), 6) == datetime(2027, 2, 28)
    assert billing.add_months(datetime(2026, 12, 12), 12) == datetime(2027, 12, 12)


def order_for(api: TestClient, h: dict, plan: str, state: str, gstin: str | None = None):
    return api.post("/api/billing/order", headers=h, json={"plan": plan, "buyer": {"name": "Asha Rao", "state": state, "gstin": gstin, "company": "Rao Labs" if gstin else None}})


def pay(api: TestClient, h: dict, order: dict) -> str:
    pay_id = f"pay_{random.randint(0, 10**9)}"
    r = api.post("/api/billing/verify", headers=h, json={"razorpay_order_id": order["order_id"], "razorpay_payment_id": pay_id,
                                                          "razorpay_signature": sign(order["order_id"], pay_id)})
    assert r.status_code == 200, r.text
    return pay_id


def test_an_invoice_in_maharashtra_splits_cgst_and_sgst(api):
    h, _ = signup(api)
    order = order_for(api, h, "pro_6m", "Maharashtra", "27AAHCT3749F1Z4").json()
    pay(api, h, order)
    inv = api.get(f"/api/billing/invoices/{order['order_id']}", headers=h).json()
    assert inv["invoice_no"].startswith("LB/") and len(inv["invoice_no"]) == 16
    assert inv["seller"]["gstin"] == "27AAHCT3749F1Z4" and inv["lines"][0]["sac"] == "999299"
    assert inv["taxable_paise"] == 423_644 and inv["cgst_paise"] + inv["sgst_paise"] == 76_256 and inv["igst_paise"] == 0
    assert inv["cgst_paise"] == 38_128 and inv["total_paise"] == 499_900
    assert inv["buyer"]["gstin"] == "27AAHCT3749F1Z4" and inv["place_of_supply"] == "Maharashtra"


def test_an_invoice_elsewhere_charges_igst_and_numbers_run_on(api):
    h, _ = signup(api)
    o1 = order_for(api, h, "pro_12m", "Karnataka").json()
    pay(api, h, o1)
    o2 = order_for(api, h, "pro_6m", "Karnataka").json()
    pay(api, h, o2)
    i1 = api.get(f"/api/billing/invoices/{o1['order_id']}", headers=h).json()
    i2 = api.get(f"/api/billing/invoices/{o2['order_id']}", headers=h).json()
    assert i1["igst_paise"] == 122_019 and i1["cgst_paise"] == 0 and i1["total_paise"] == 799_900
    assert int(i2["invoice_no"].rsplit("/", 1)[1]) == int(i1["invoice_no"].rsplit("/", 1)[1]) + 1
    other, _ = signup(api)
    assert api.get(f"/api/billing/invoices/{o1['order_id']}", headers=other).status_code == 404


def test_buyer_details_are_checked(api):
    h, _ = signup(api)
    assert order_for(api, h, "pro_6m", "Atlantis").status_code == 400
    assert order_for(api, h, "pro_6m", "Kerala", "NOTAGSTIN").status_code == 400
    assert api.post("/api/billing/order", headers=h, json={"plan": "pro_6m", "buyer": {"name": " ", "state": "Kerala"}}).status_code == 400
    assert "Outside India" in api.get("/api/billing/states").json()


def test_a_refund_takes_its_months_back(api):
    h, uid = signup(api)
    order = order_for(api, h, "pro_6m", "Goa").json()
    pay_id = pay(api, h, order)
    event = {"event": "refund.processed", "payload": {"refund": {"entity": {"id": "rfnd_1", "payment_id": pay_id, "amount": 548_590}}}}
    assert hook(api, event).json() == {"result": "refunded"}
    assert hook(api, event).json() == {"result": "refunded"}  # idempotent
    assert api.get("/api/me", headers=h).json()["plan"] == "free"
    again = {"event": "order.paid", "payload": {"payment": {"entity": {"id": pay_id, "order_id": order["order_id"], "amount": 499_900}}}}
    assert hook(api, again).json() == {"result": "granted"}  # reported again: it must not give the Pro back
    assert api.get("/api/me", headers=h).json()["plan"] == "free"
    me = api.get("/api/billing/me", headers=h).json()
    assert me["payments"][0]["refunded_at"] is not None


def test_outside_india_is_zero_rated(api):
    h, _ = signup(api)
    order = order_for(api, h, "pro_6m", "Outside India").json()
    pay(api, h, order)
    inv = api.get(f"/api/billing/invoices/{order['order_id']}", headers=h).json()
    assert inv["zero_rated"] is True and inv["taxable_paise"] == 499_900 == inv["total_paise"]
    assert inv["cgst_paise"] == inv["sgst_paise"] == inv["igst_paise"] == 0
