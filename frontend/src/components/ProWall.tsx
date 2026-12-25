/* The Pro card (owner, 9 December): where the free scenes end, and on a chapter that needs Pro. Two plans with GST
   included, one button each; a visitor is sent to log in first. Same file on both designs. */
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { billingApi, type ProPlan } from "../api";
import { firstName, useAuth } from "../auth";
import { buyPro, rupees } from "../billing";

export default function ProWall({ title, children, onUnlocked }: { title?: string; children?: React.ReactNode; onUnlocked?: () => void }) {
  const { user, refresh } = useAuth();
  const where = useLocation();
  const [plans, setPlans] = useState<ProPlan[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [done, setDone] = useState<string | null>(null);
  // Invoice details (owner, 9 December): GST depends on the buyer's state; a GSTIN lets a business claim the tax.
  const [states, setStates] = useState<string[]>([]);
  const [name, setName] = useState(() => user?.display_name || firstName(user) || "");
  const [state, setState] = useState("");
  const [gstin, setGstin] = useState("");
  const [company, setCompany] = useState("");
  useEffect(() => { if (!name && user) setName(user.display_name || firstName(user) || ""); }, [user]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    billingApi.plans().then(setPlans).catch(() => setPlans([]));
    billingApi.states().then(setStates).catch(() => setStates([]));
  }, []);

  const buy = async (id: string) => {
    setBusy(id);
    setError("");
    try {
      if (!name.trim() || !state) {
        setError("Add the name and state for your GST invoice first.");
        return;
      }
      const me = await buyPro(id, { name: name.trim(), state, gstin: gstin.trim() || null, company: company.trim() || null });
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
      <h3>{title ?? "The free scenes end here"}</h3>
      <p className="prowall-lead">{children ?? <>Pro opens every lab: all chapters, tasks, checks and the tutor, on a real machine. One plan, every course.</>}</p>
      {user && (
        <fieldset className="prowall-buyer">
          <legend>For your GST invoice</legend>
          <label>Name<input value={name} onChange={(e) => setName(e.target.value)} maxLength={120} autoComplete="name" /></label>
          <label>State
            <select value={state} onChange={(e) => setState(e.target.value)}>
              <option value="">Choose your state</option>
              {states.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
          <details>
            <summary>Buying for a business? Add your GSTIN</summary>
            <label>Company<input value={company} onChange={(e) => setCompany(e.target.value)} maxLength={160} autoComplete="organization" /></label>
            <label>GSTIN<input value={gstin} onChange={(e) => setGstin(e.target.value.toUpperCase())} maxLength={15} placeholder="27AAHCT3749F1Z4" /></label>
          </details>
        </fieldset>
      )}
      <div className="prowall-plans">
        {plans.map((p) => (
          <div key={p.id} className={`prowall-plan ${p.months === 12 ? "is-year" : ""}`}>
            <p className="prowall-term">{p.months === 12 ? "12 months" : "6 months"}</p>
            <p className="prowall-price">{rupees(p.total_paise)} <span>GST included</span></p>
            <p className="prowall-total">{p.months === 12 ? `${rupees(Math.round(p.total_paise / 12))} a month, billed once` : "Billed once for 6 months"}</p>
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
      <p className="prowall-fine">Paid securely through Razorpay (UPI, cards, net banking). Prices include GST; your invoice is under Purchases. {where.pathname !== "/pricing" && <><Link to="/pricing">What Pro includes</Link> · </>}<Link to="/refund-policy">Refunds</Link></p>
    </section>
  );
}
