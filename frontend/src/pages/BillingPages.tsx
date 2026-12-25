/* Purchases and tax invoices (owner, 9 December; backend app/billing.py). /purchases lists the learner's Pro status and
   payments with their invoices; /invoice/:orderId is a printable tax invoice in Telusko's format (seller GSTIN, SAC
   999299, CGST and SGST in Maharashtra, IGST elsewhere). Same file on both designs. */
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, billingApi, type BillingMe, type ProInvoice } from "../api";
import { rupees } from "../billing";
import { InfoLayout } from "./InfoPages";

const day = (iso: string | null | undefined) =>
  iso ? new Date(/Z|\+/.test(iso) ? iso : `${iso}Z`).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "";

export function PurchasesPage() {
  const [me, setMe] = useState<BillingMe | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    document.title = "Purchases | LabBox by Telusko";
    billingApi.me().then(setMe).catch((e) => setError(e instanceof ApiError ? e.message : "Your purchases could not load."));
  }, []);
  return (
    <InfoLayout title="Purchases and invoices">
      {error && <p className="error">{error}</p>}
      {me && (
        <>
          <p className="purchases-status">
            {me.pro
              ? <>You are on <strong>Pro</strong>{me.pro_until ? <> until <strong>{day(me.pro_until)}</strong></> : null}.</>
              : <>The first scenes of every course are free for you. <Link to="/pricing#get-pro">Get Pro</Link> to open the rest.</>}
          </p>
          {me.payments.length === 0 ? <p className="muted">No purchases yet.</p> : (
            <table className="purchases">
              <thead><tr><th>Date</th><th>Plan</th><th>Amount</th><th>Status</th><th>Invoice</th></tr></thead>
              <tbody>
                {me.payments.map((p) => (
                  <tr key={p.order_id}>
                    <td>{day(p.paid_at ?? p.created_at)}</td>
                    <td>{p.label}</td>
                    <td className="num">{rupees(p.amount_paise)}</td>
                    <td>{p.refunded_at ? `Refunded ${day(p.refunded_at)}` : p.status === "paid" ? "Paid" : "Not completed"}</td>
                    <td>{p.invoice_no ? <Link to={`/invoice/${encodeURIComponent(p.order_id)}`}>{p.invoice_no}</Link> : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="muted small-text">Refunds follow the <Link to="/refund-policy">refund and cancellation policy</Link>.</p>
        </>
      )}
    </InfoLayout>
  );
}

export function InvoicePage() {
  const { orderId = "" } = useParams();
  const [inv, setInv] = useState<ProInvoice | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    billingApi.invoice(orderId).then((i) => { setInv(i); document.title = `Invoice ${i.invoice_no} | LabBox by Telusko`; })
      .catch((e) => setError(e instanceof ApiError ? e.message : "The invoice could not load."));
  }, [orderId]);
  if (error) return <main className="invoice-page"><p className="error">{error}</p><Link to="/purchases">Back to purchases</Link></main>;
  if (!inv) return <main className="invoice-page"><p className="muted">Loading the invoice...</p></main>;
  const amt = (p: number) => (p / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return (
    <main className="invoice-page">
      <div className="invoice-actions no-print">
        <Link to="/purchases">← Purchases</Link>
        <button className="btn btn-primary" onClick={() => window.print()}>Print or save as PDF</button>
      </div>
      <article className="invoice" aria-label={`Invoice ${inv.invoice_no}`}>
        <header className="invoice-head">
          <div>
            <p className="invoice-gstin">GSTIN: {inv.seller.gstin}</p>
            <p className="invoice-seller">{inv.seller.name.toUpperCase()}</p>
            <p className="invoice-muted">{inv.seller.address}</p>
          </div>
          <span className="invoice-mark">LabBox by Telusko</span>
        </header>
        <h1>{inv.refunded_at ? "INVOICE (REFUNDED)" : "TAX INVOICE"}</h1>
        <section className="invoice-meta">
          <div>
            <p className="invoice-label">INVOICE TO</p>
            <p className="invoice-buyer">{inv.buyer.company || inv.buyer.name}</p>
            {inv.buyer.company && <p>{inv.buyer.name}</p>}
            {inv.buyer.gstin && <p>GSTIN: {inv.buyer.gstin}</p>}
            {inv.buyer.email && <p>{inv.buyer.email}</p>}
            <p>{inv.buyer.state}</p>
          </div>
          <dl>
            <dt>INVOICE NO</dt><dd>{inv.invoice_no}</dd>
            <dt>DATE</dt><dd>{day(inv.date)}</dd>
            <dt>PLACE OF SUPPLY</dt><dd>{inv.place_of_supply}</dd>
          </dl>
        </section>
        <table className="invoice-lines">
          <thead><tr><th>#</th><th>HSN/SAC</th><th>PRODUCT</th><th>TYPE</th><th>QTY</th><th>RATE</th><th>AMOUNT</th></tr></thead>
          <tbody>
            {inv.lines.map((l, i) => (
              <tr key={i}><td>{i + 1}</td><td>{l.sac}</td><td>{l.product}</td><td>{l.kind}</td><td className="num">{l.qty}</td><td className="num">{amt(l.rate_paise)}</td><td className="num">{amt(l.amount_paise)}</td></tr>
            ))}
          </tbody>
        </table>
        <table className="invoice-totals">
          <tbody>
            <tr><th>Taxable value</th><td className="num">{amt(inv.taxable_paise)}</td></tr>
            {inv.zero_rated
              ? <tr><th>GST: zero-rated export of services</th><td className="num">0.00</td></tr>
              : inv.igst_paise > 0
              ? <tr><th>IGST 18%</th><td className="num">{amt(inv.igst_paise)}</td></tr>
              : <><tr><th>CGST 9%</th><td className="num">{amt(inv.cgst_paise)}</td></tr><tr><th>SGST 9%</th><td className="num">{amt(inv.sgst_paise)}</td></tr></>}
            <tr className="invoice-total"><th>Total (INR)</th><td className="num">{amt(inv.total_paise)}</td></tr>
          </tbody>
        </table>
        <p className="invoice-muted">Paid through Razorpay. Payment id {inv.payment_id ?? "pending"}, order {inv.order_id}.</p>
        <p className="invoice-muted">This is a computer-generated invoice and needs no signature.</p>
      </article>
    </main>
  );
}
