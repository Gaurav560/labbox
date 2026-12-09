"""Pro and payments (owner, 9 December: paid from launch on 12 December 2026).

What is sold: one Pro plan that opens every lab. Two terms, prices INCLUSIVE of GST (owner, 9 December, "keep the price
inclusive of taxes for now"):
  pro_6m   Rs 4,999  (6 months)
  pro_12m  Rs 7,999  (12 months)
On the invoice, a buyer in India pays 18% GST inside that price (taxable value = price / 1.18): CGST 9% + SGST 9% in
Maharashtra (the seller's state), IGST 18% elsewhere. A buyer outside India is zero-rated (export of services): the whole
price is the taxable value and no GST is charged.
What is free: in every lab, the first FREE_STEPS (5) lesson steps of chapter 1, with their tasks, checks and machine.
Everything else (later steps, other chapters, their checks and the tutor on them) answers 402 "pro_required".

Who is Pro: admins; and accounts with plan "pro" whose pro_until is empty (Pro given by hand or by the "everyone is
Pro" setting, no end) or in the future. An expired paid Pro reads as free; nothing has to run at midnight.

How a payment works (Razorpay Standard Checkout): the server creates an order for the plan's price (POST /v1/orders),
the page opens Razorpay's checkout with that order, and Razorpay hands the page razorpay_order_id, razorpay_payment_id
and razorpay_signature. The server checks the signature (HMAC-SHA256 of "order_id|payment_id" with the key secret)
before it grants anything; the page's word alone grants nothing. Razorpay's webhook (order.paid / payment.captured,
signed with RAZORPAY_WEBHOOK_SECRET) grants the same payment if the page never came back. Granting is idempotent: a
payment extends Pro once, however many times it is reported. A second purchase adds its months to what is left.

Keys live in backend/.env (RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, RAZORPAY_WEBHOOK_SECRET). RAZORPAY_FAKE=true (tests)
creates orders locally and never calls Razorpay."""
import calendar
import hashlib
import hmac
import json
import logging
import secrets
from datetime import datetime, timezone

import httpx
from fastapi import HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from .config import get_settings
from .labs import LabConfig
from .models import Payment, User, utcnow

log = logging.getLogger("labbox.billing")

GST_RATE = 0.18
PLANS: dict[str, dict] = {
    "pro_6m": {"label": "Pro, 6 months", "months": 6, "price_paise": 499_900},
    "pro_12m": {"label": "Pro, 12 months", "months": 12, "price_paise": 799_900},
}
PRO_REQUIRED = "pro_required"

# The seller on every tax invoice (owner, 9 December: Telusko's own invoice format). SAC 999299: other education and
# training services. LabBox invoices run in their own series, LB/<financial year>/<5 digits>, apart from Telusko's TE series.
SELLER = {"name": "Telusko Edutech Pvt Ltd", "gstin": "27AAHCT3749F1Z4", "address": "Mumbai, Maharashtra, India",
          "state": "Maharashtra", "state_code": "27"}
SAC = "999299"
STATES = [
    "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh", "Chhattisgarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir",
    "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
    "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal", "Outside India",
]
GSTIN_RE = __import__("re").compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def total_paise(plan_id: str) -> int:
    """What the buyer pays: the price, GST included."""
    return PLANS[plan_id]["price_paise"]


def taxable_paise(total: int, state: str) -> int:
    """The value before GST inside an inclusive price: total / 1.18 in India; the whole price outside India (zero-rated)."""
    return total if state == "Outside India" else round(total / (1 + GST_RATE))


class PlanOut(BaseModel):
    id: str
    label: str
    months: int
    base_paise: int
    gst_paise: int
    total_paise: int


def plans() -> list[PlanOut]:
    out = []
    for pid, p in PLANS.items():
        total = total_paise(pid)
        base = taxable_paise(total, "")  # in India; GST is inside the price
        out.append(PlanOut(id=pid, label=p["label"], months=p["months"], base_paise=base, gst_paise=total - base,
                           total_paise=total))
    return out


# ---------- who is Pro, and what a free learner may open

def _aware(at: datetime) -> datetime:
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def is_pro(user: User, now: datetime | None = None) -> bool:
    if user.is_admin:
        return True
    if user.plan != "pro":
        return False
    if user.pro_until is None:
        return True  # given by hand or by "everyone is Pro": no end
    return _aware(user.pro_until) > _aware(now or utcnow())


PAYWALL_KEY = "paywall"
_paywall_cache: tuple[float, bool] = (0.0, True)


def paywall_on() -> bool:
    """The paywall applies when PAYWALL is true (config) and the site setting "paywall" is not "off" (set with
    `scripts/labbox paywall on|off`; browser-test runs switch it off and put it back). Read at most every 15 s."""
    global _paywall_cache
    if not get_settings().PAYWALL:
        return False
    import time

    from .db import engine
    from .models import SiteSetting

    at, on = _paywall_cache
    if time.monotonic() - at < 15:
        return on
    with Session(engine) as session:
        row = session.get(SiteSetting, PAYWALL_KEY)
        on = not (row is not None and row.value == "off")
    _paywall_cache = (time.monotonic(), on)
    return on


def set_paywall(session: Session, on: bool) -> None:
    global _paywall_cache
    from .models import SiteSetting

    row = session.get(SiteSetting, PAYWALL_KEY) or SiteSetting(key=PAYWALL_KEY)
    row.value = "on" if on else "off"
    row.updated_at = utcnow()
    session.add(row)
    session.commit()
    _paywall_cache = (0.0, True)


def free_steps() -> int:
    return get_settings().FREE_STEPS


def chapter_access(user: User, lab: LabConfig, chapter_id: str) -> str:
    """"full" (Pro), "preview" (a free learner in chapter 1: the first free_steps() steps) or "locked"."""
    if not paywall_on() or is_pro(user) or (lab.owner_user_id is not None and lab.owner_user_id == user.id):
        return "full"
    from sqlmodel import Session as _Session

    from . import hackathons
    from .db import engine

    with _Session(engine) as session:  # a live hackathon opens its problems to its entrants, free (owner, 9 December)
        if hackathons.opens(session, user, lab, chapter_id):
            return "full"
    return "preview" if lab.chapters and lab.chapters[0].id == chapter_id else "locked"


def free_tasks(lab: LabConfig, chapter_id: str) -> set[str]:
    """The tasks a free learner may do in chapter 1: those in its first free_steps() steps."""
    return {s.task for s in lab.chapter_steps(chapter_id)[: free_steps()] if s.task}


def pro_error(message: str = "This part of the course is in LabBox Pro.") -> HTTPException:
    return HTTPException(402, {"code": PRO_REQUIRED, "message": message}, headers={"X-Labbox-Pro": "1"})


def require_chapter(user: User, lab: LabConfig, chapter_id: str) -> str:
    access = chapter_access(user, lab, chapter_id)
    if access == "locked":
        raise pro_error("Chapter 1's first lessons are free. The rest of this course is in LabBox Pro.")
    return access


def require_task(user: User, lab: LabConfig, chapter_id: str, task_id: str) -> None:
    if require_chapter(user, lab, chapter_id) == "preview" and task_id not in free_tasks(lab, chapter_id):
        raise pro_error("This task comes after the free lessons. It is in LabBox Pro.")


def require_step(user: User, lab: LabConfig, chapter_id: str, step: int) -> None:
    if require_chapter(user, lab, chapter_id) == "preview" and step >= free_steps():
        raise pro_error("The free lessons end here. The rest of this course is in LabBox Pro.")


# ---------- orders, verification and granting

def add_months(at: datetime, months: int) -> datetime:
    month0 = at.month - 1 + months
    year, month = at.year + month0 // 12, month0 % 12 + 1
    day = min(at.day, calendar.monthrange(year, month)[1])
    return at.replace(year=year, month=month, day=day)


class OrderOut(BaseModel):
    key_id: str
    order_id: str
    amount_paise: int
    currency: str
    plan: str
    label: str
    name: str
    email: str | None = None


def _keys() -> tuple[str, str]:
    s = get_settings()
    if not s.RAZORPAY_KEY_ID or not s.RAZORPAY_KEY_SECRET:
        raise HTTPException(503, "Payments are not set up on this server yet.")
    return s.RAZORPAY_KEY_ID, s.RAZORPAY_KEY_SECRET


class BuyerIn(BaseModel):
    name: str
    state: str
    gstin: str | None = None
    company: str | None = None


def clean_buyer(b: BuyerIn) -> BuyerIn:
    name = b.name.strip()[:120]
    if not name:
        raise HTTPException(400, "Enter the name for the invoice.")
    if b.state not in STATES:
        raise HTTPException(400, "Choose your state (or Outside India) for the invoice.")
    gstin = (b.gstin or "").strip().upper() or None
    if gstin and not GSTIN_RE.match(gstin):
        raise HTTPException(400, "That GSTIN does not look right: 15 characters, like 27AAHCT3749F1Z4.")
    company = (b.company or "").strip()[:160] or None
    return BuyerIn(name=name, state=b.state, gstin=gstin, company=company)


def create_order(session: Session, user: User, plan_id: str, buyer: BuyerIn | None = None) -> OrderOut:
    if plan_id not in PLANS:
        raise HTTPException(400, f"Unknown plan {plan_id!r}")
    assert user.id is not None
    buyer = clean_buyer(buyer or BuyerIn(name=user.username, state="Outside India"))
    amount = total_paise(plan_id)
    receipt = f"u{user.id}-{plan_id}-{secrets.token_hex(4)}"
    s = get_settings()
    if s.RAZORPAY_FAKE:
        key_id, order_id = "rzp_test_fake", f"order_fake{secrets.token_hex(7)}"
    else:
        key_id, secret = _keys()
        try:
            r = httpx.post("https://api.razorpay.com/v1/orders", auth=(key_id, secret), timeout=20, json={
                "amount": amount, "currency": "INR", "receipt": receipt,
                "notes": {"user_id": str(user.id), "plan": plan_id}})
        except httpx.HTTPError as e:
            log.warning("Razorpay order failed: %s", type(e).__name__)
            raise HTTPException(502, "Could not reach the payment provider. Try again in a minute.") from e
        if r.status_code >= 400:
            log.warning("Razorpay order refused: %s %s", r.status_code, r.text[:300])
            raise HTTPException(502, "The payment provider refused the order. Try again, or write to us.")
        order_id = r.json()["id"]
    session.add(Payment(user_id=user.id, plan=plan_id, amount_paise=amount, currency="INR",
                        razorpay_order_id=order_id, receipt=receipt, status="created", buyer_name=buyer.name,
                        buyer_email=user.email, buyer_state=buyer.state, buyer_gstin=buyer.gstin, buyer_company=buyer.company))
    session.commit()
    return OrderOut(key_id=key_id, order_id=order_id, amount_paise=amount, currency="INR", plan=plan_id,
                    label=PLANS[plan_id]["label"], name=user.username, email=user.email)


def signature_ok(order_id: str, payment_id: str, signature: str, secret: str) -> bool:
    want = hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, signature or "")


def _secret() -> str:
    s = get_settings()
    return "fake-secret" if s.RAZORPAY_FAKE else _keys()[1]


def financial_year(at: datetime) -> str:
    """The Indian financial year (April to March) of a moment, in India time: 2026-27."""
    from zoneinfo import ZoneInfo

    d = _aware(at).astimezone(ZoneInfo("Asia/Kolkata"))
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start}-{str(start + 1)[2:]}"


def next_invoice_no(session: Session, at: datetime) -> str:
    """The next number in this financial year's series: consecutive, unique (an index guards it), 16 characters."""
    prefix = f"LB/{financial_year(at)}/"
    taken = session.exec(select(Payment.invoice_no).where(Payment.invoice_no.startswith(prefix))).all()  # type: ignore[union-attr]
    last = max((int(n.rsplit("/", 1)[1]) for n in taken if n), default=0)
    return f"{prefix}{last + 1:05d}"


def grant(session: Session, payment: Payment, payment_id: str, via: str) -> User:
    """Mark the payment paid and extend the learner's Pro by its months. Idempotent per payment."""
    user = session.get(User, payment.user_id)
    assert user is not None
    if payment.status in ("paid", "refunded"):
        return user  # granted once; a refunded payment never grants again
    now = utcnow()
    start = user.pro_until if (user.plan == "pro" and user.pro_until and _aware(user.pro_until) > _aware(now)) else now
    if user.plan == "pro" and user.pro_until is None and not user.is_admin:
        start = now  # Pro with no end (given by hand) becomes a paid term from today
    payment.status, payment.razorpay_payment_id, payment.paid_at, payment.paid_via = "paid", payment_id, now, via
    payment.invoice_no = payment.invoice_no or next_invoice_no(session, now)
    user.plan = "pro"
    user.pro_until = add_months(start, PLANS[payment.plan]["months"])
    session.add(payment)
    session.add(user)
    session.commit()
    session.refresh(user)
    log.info("payment %s (%s, %d paise) granted Pro to user %s until %s via %s", payment.razorpay_order_id, payment.plan,
             payment.amount_paise, user.id, user.pro_until, via)
    return user


def verify(session: Session, user: User, order_id: str, payment_id: str, signature: str) -> User:
    payment = session.exec(select(Payment).where(Payment.razorpay_order_id == order_id)).first()
    if payment is None or payment.user_id != user.id:
        raise HTTPException(404, "No such order for this account.")
    if not signature_ok(order_id, payment_id, signature, _secret()):
        payment.status = "failed"
        session.add(payment)
        session.commit()
        raise HTTPException(400, "The payment could not be verified. If money left your account, write to us with the payment id.")
    return grant(session, payment, payment_id, "checkout")


def webhook(session: Session, body: bytes, signature: str) -> str:
    secret = get_settings().RAZORPAY_WEBHOOK_SECRET
    if not secret:
        raise HTTPException(503, "Webhook secret not set")
    want = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, signature or ""):
        raise HTTPException(400, "Bad signature")
    event = json.loads(body)
    kind = event.get("event", "")
    if kind == "refund.processed":
        refund = (event.get("payload", {}).get("refund") or {}).get("entity") or {}
        return refund_payment(session, refund.get("payment_id") or "", int(refund.get("amount") or 0))
    if kind not in ("order.paid", "payment.captured"):
        return "ignored"
    entity = (event.get("payload", {}).get("payment") or {}).get("entity") or {}
    order_id, payment_id = entity.get("order_id"), entity.get("id")
    payment = session.exec(select(Payment).where(Payment.razorpay_order_id == order_id)).first() if order_id else None
    if payment is None:
        return "unknown order"
    if entity.get("amount") is not None and int(entity["amount"]) != payment.amount_paise:
        log.warning("webhook amount %s does not match order %s (%s)", entity.get("amount"), order_id, payment.amount_paise)
        return "amount mismatch"
    grant(session, payment, payment_id or "", "webhook")
    return "granted"


def refund_payment(session: Session, payment_id: str, amount: int) -> str:
    """A refund made in Razorpay's dashboard (refund.processed): the payment is marked refunded and the Pro months it
    bought are taken back from the learner's term (never before now). Idempotent."""
    payment = session.exec(select(Payment).where(Payment.razorpay_payment_id == payment_id)).first() if payment_id else None
    if payment is None:
        return "unknown payment"
    if payment.refunded_at is not None:
        return "refunded"
    now = utcnow()
    payment.refunded_at, payment.refund_paise, payment.status = now, amount, "refunded"
    user = session.get(User, payment.user_id)
    if user is not None and user.pro_until is not None:
        months = PLANS.get(payment.plan, {}).get("months", 0)
        back = add_months(_aware(user.pro_until), -months)
        user.pro_until = max(back, _aware(now))
        session.add(user)
    session.add(payment)
    session.commit()
    log.info("payment %s refunded (%d paise); Pro of user %s now until %s", payment_id, amount, payment.user_id,
             user.pro_until if user else None)
    return "refunded"


class PaymentOut(BaseModel):
    plan: str
    label: str
    amount_paise: int
    status: str
    order_id: str
    payment_id: str | None
    created_at: datetime
    paid_at: datetime | None
    invoice_no: str | None = None
    refunded_at: datetime | None = None


class BillingMe(BaseModel):
    pro: bool
    plan: str
    pro_until: datetime | None
    free_steps: int
    payments: list[PaymentOut]


def me(session: Session, user: User) -> BillingMe:
    rows = session.exec(select(Payment).where(Payment.user_id == user.id).order_by(Payment.created_at.desc())).all()
    return BillingMe(pro=is_pro(user), plan=user.plan, pro_until=user.pro_until, free_steps=free_steps(), payments=[
        PaymentOut(plan=p.plan, label=PLANS.get(p.plan, {}).get("label", p.plan), amount_paise=p.amount_paise, status=p.status,
                   order_id=p.razorpay_order_id, payment_id=p.razorpay_payment_id, created_at=p.created_at, paid_at=p.paid_at,
                   invoice_no=p.invoice_no, refunded_at=p.refunded_at)
        for p in rows if p.status != "created"])


class InvoiceLine(BaseModel):
    sac: str
    product: str
    kind: str
    qty: int
    rate_paise: int
    amount_paise: int


class InvoiceOut(BaseModel):
    invoice_no: str
    date: datetime
    seller: dict
    buyer: dict
    place_of_supply: str
    lines: list[InvoiceLine]
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    zero_rated: bool = False
    total_paise: int
    payment_id: str | None
    order_id: str
    refunded_at: datetime | None


def invoice(session: Session, user: User, order_id: str) -> InvoiceOut:
    payment = session.exec(select(Payment).where(Payment.razorpay_order_id == order_id)).first()
    if payment is None or (payment.user_id != user.id and not user.is_admin) or not payment.invoice_no:
        raise HTTPException(404, "No invoice for this order.")
    base = taxable_paise(payment.amount_paise, payment.buyer_state)
    tax = payment.amount_paise - base  # 0 outside India (zero-rated export of services)
    same_state = payment.buyer_state == SELLER["state"]
    cgst = tax // 2 if same_state else 0
    sgst = tax - cgst if same_state else 0
    return InvoiceOut(
        invoice_no=payment.invoice_no, date=payment.paid_at or payment.created_at, seller=SELLER,
        buyer={"name": payment.buyer_name, "company": payment.buyer_company, "gstin": payment.buyer_gstin,
               "email": payment.buyer_email, "state": payment.buyer_state},
        place_of_supply=payment.buyer_state or SELLER["state"],
        lines=[InvoiceLine(sac=SAC, product=f"LabBox {PLANS[payment.plan]['label']}", kind="Full payment", qty=1,
                           rate_paise=base, amount_paise=base)],
        taxable_paise=base, cgst_paise=cgst, sgst_paise=sgst, igst_paise=0 if same_state else tax,
        zero_rated=payment.buyer_state == "Outside India",
        total_paise=payment.amount_paise, payment_id=payment.razorpay_payment_id, order_id=payment.razorpay_order_id,
        refunded_at=payment.refunded_at)
