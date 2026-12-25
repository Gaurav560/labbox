/* A wrong address (25 December): it took a visitor to the sign-in page and a learner to the dashboard, both without a word.
   A course or a lab that does not exist shows this page too (what="course", what="lab"). Same file on both designs. */
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../auth";
import { SITE } from "../site";
import { InfoLayout } from "./InfoPages";

export default function NotFoundPage({ what = "page" }: { what?: "page" | "course" | "lab" }) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  return (
    <InfoLayout title={`This ${what} does not exist`}
      intro={<p>There is nothing at <code>{pathname}</code>. The link may be old, or a letter in it is wrong.</p>}>
      <p className="nf-ways">
        <Link className="btn btn-primary" to={user ? "/labs" : "/"}>{user ? "Your labs" : "Home page, with every lab"}</Link>
        {user ? <Link className="btn" to="/?home">Home page</Link> : <Link className="btn" to="/login">Log in</Link>}
        <Link className="btn" to="/faq">Questions and answers</Link>
      </p>
      <p>Did one of our own pages send you here? Tell us, and we will repair it: <a href={`mailto:${SITE.contactEmail}`}>{SITE.contactEmail}</a>.</p>
    </InfoLayout>
  );
}
