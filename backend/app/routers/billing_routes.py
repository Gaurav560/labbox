"""Pro and payments (owner, 9 December; app/billing.py). The plans are public; buying needs an account. The webhook is
Razorpay's own call, signed with RAZORPAY_WEBHOOK_SECRET, and carries no login."""
from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel
from sqlmodel import Session

from .. import billing
from ..auth import get_current_user
from ..db import get_session
from ..models import User

router = APIRouter(prefix="/api/billing", tags=["billing"])


@router.get("/plans", response_model=list[billing.PlanOut])
def plans() -> list[billing.PlanOut]:
    return billing.plans()


@router.get("/me", response_model=billing.BillingMe)
def me(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> billing.BillingMe:
    return billing.me(session, user)


class OrderIn(BaseModel):
    plan: str
    buyer: billing.BuyerIn | None = None  # for the tax invoice: name, state, optional GSTIN and company


@router.get("/states", response_model=list[str])
def states() -> list[str]:
    return billing.STATES


@router.post("/order", response_model=billing.OrderOut)
def order(body: OrderIn, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> billing.OrderOut:
    return billing.create_order(session, user, body.plan, body.buyer)


@router.get("/invoices/{order_id}", response_model=billing.InvoiceOut)
def invoice(order_id: str, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> billing.InvoiceOut:
    return billing.invoice(session, user, order_id)


class VerifyIn(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


@router.post("/verify", response_model=billing.BillingMe)
def verify(body: VerifyIn, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> billing.BillingMe:
    billing.verify(session, user, body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature)
    return billing.me(session, user)


@router.post("/webhook")
async def webhook(request: Request, x_razorpay_signature: str = Header(""), session: Session = Depends(get_session)) -> dict:
    return {"result": billing.webhook(session, await request.body(), x_razorpay_signature)}
