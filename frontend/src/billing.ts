/* Buying Pro (owner, 9 December; backend app/billing.py). The server creates a Razorpay order for the plan; Razorpay's
   own checkout window takes the payment; the server verifies Razorpay's signature before the account becomes Pro. The
   checkout script loads from Razorpay only when a learner starts paying. Same file on both designs. */
import { billingApi, type BillingMe, type ProBuyer } from "./api";

declare global {
  interface Window { Razorpay?: new (options: Record<string, unknown>) => { open: () => void; on: (event: string, fn: (r: unknown) => void) => void } }
}

let loading: Promise<void> | null = null;
function loadCheckout(): Promise<void> {
  if (window.Razorpay) return Promise.resolve();
  loading ??= new Promise<void>((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => { loading = null; reject(new Error("The payment window could not load. Check your connection and try again.")); };
    document.head.appendChild(s);
  });
  return loading;
}

export const rupees = (paise: number) =>
  `₹${(paise / 100).toLocaleString("en-IN", { minimumFractionDigits: paise % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;

/** Opens Razorpay's checkout for a plan. Resolves with the new Pro status once the server verified the payment, or
 *  null when the learner closed the window without paying. */
export async function buyPro(plan: string, buyer: ProBuyer): Promise<BillingMe | null> {
  const order = await billingApi.order(plan, buyer);
  await loadCheckout();
  if (!window.Razorpay) throw new Error("The payment window could not load.");
  return new Promise<BillingMe | null>((resolve, reject) => {
    const rz = new window.Razorpay!({
      key: order.key_id,
      order_id: order.order_id,
      amount: order.amount_paise,
      currency: order.currency,
      name: "LabBox by Telusko",
      description: `${order.label}, GST included`,
      prefill: { name: order.name, email: order.email ?? "" },
      theme: { color: "#e5484d" },
      modal: { ondismiss: () => resolve(null) },
      handler: (r: { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string }) => {
        billingApi.verify(r).then(resolve, reject);
      },
    });
    rz.on("payment.failed", () => { /* Razorpay shows the failure in its own window; the learner can try again there */ });
    rz.open();
  });
}
