/* The Pro card (owner, 9 December): where the free lessons end, and on a chapter that needs Pro. Two plans with GST
   included, one button each; a visitor is sent to log in first. Same file on both designs. */
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { billingApi, type ProPlan } from "../api";
import { useAuth } from "../auth";
import { buyPro, rupees } from "../billing";

export default function ProWall({ title, children, onUnlocked }: { title?: string; children?: React.ReactNode; onUnlocked?: () => void }) {
  const { user, refresh } = useAuth();
  const where = useLocation();
  const [plans, setPlans] = useState<ProPlan[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [done, setDone] = useState<string | null>(null);
  useEffect(() => { billingApi.plans().then(setPlans).catch(() => setPlans([])); }, []);

  const buy = async (id: string) => {
    setBusy(id);
    setError("");
    try {
      const me = await buyPro(id);
      if (me?.pro) {
        await refresh();
        setDone(me.pro_until ? new Date(me.pro_until).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" }) : "");
        onUnlocked?.();
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "The payment did not go through. Try again.");
    } finally {
      setBusy(null);
    }
  };

  if (done !== null) {
    return (
      <section className="prowall is-done" aria-live="polite">
        <h3>You are Pro{done ? ` until ${done}` : ""}.</h3>
        <p>Every lab and chapter is open now. Carry on where you were.</p>
      </section>
    );
  }
  const next = encodeURIComponent(where.pathname + where.search);
  return (
    <section className="prowall" aria-label="LabBox Pro">
      <h3>{title ?? "The free lessons end here"}</h3>
      <p className="prowall-lead">{children ?? <>Pro opens every lab: all chapters, tasks, checks and the tutor, on a real machine. One plan, every course.</>}</p>
      <div className="prowall-plans">
        {plans.map((p) => (
          <div key={p.id} className={`prowall-plan ${p.months === 12 ? "is-year" : ""}`}>
            <p className="prowall-term">{p.months === 12 ? "12 months" : "6 months"}</p>
            <p className="prowall-price">{rupees(p.base_paise)} <span>+ GST</span></p>
            <p className="prowall-total">{rupees(p.total_paise)} with 18% GST{p.months === 12 ? `, ${rupees(Math.round(p.total_paise / 12))} a month` : ""}</p>
            {user ? (
              <button className={`btn ${p.months === 12 ? "btn-primary" : ""}`} disabled={busy !== null} onClick={() => void buy(p.id)}>
                {busy === p.id ? "Opening the payment window..." : `Get Pro for ${p.months} months`}
              </button>
            ) : (
              <Link className={`btn ${p.months === 12 ? "btn-primary" : ""}`} to={`/login?next=${next}`}>Log in to get Pro</Link>
            )}
          </div>
        ))}
      </div>
      {error && <p className="error">{error}</p>}
      <p className="prowall-fine">Paid securely through Razorpay (UPI, cards, net banking). Prices include 18% GST. <Link to="/pricing">What Pro includes</Link></p>
    </section>
  );
}
