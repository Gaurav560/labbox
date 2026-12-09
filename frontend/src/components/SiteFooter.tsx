import { Link } from "react-router-dom";
import { SITE } from "../site";
import { SHOW_UPCOMING } from "./Upcoming";

/** Links to the FAQ and the legal pages, shown at the bottom of public pages. */
export function SiteLinks({ className = "", faq = true }: { className?: string; faq?: boolean }) {
  return (
    <nav aria-label="About" className={`site-links ${className}`}>
      {faq && <Link to="/faq">FAQs</Link>}
      <Link to="/pricing">Pricing</Link>
      <Link to="/support">Support</Link>
      <Link to="/feedback">Feedback</Link>
      {SHOW_UPCOMING && <Link to="/coming-soon">Coming soon</Link>}
      <Link to="/privacy">Privacy policy</Link>
      <Link to="/terms">Terms of Service</Link>
      <Link to="/refund-policy">Refund policy</Link>
    </nav>
  );
}

export function Copyright() {
  return <span className="muted small-text">© {new Date().getFullYear()} {SITE.company}. {SITE.product} is a product of {SITE.company}.</span>;
}
