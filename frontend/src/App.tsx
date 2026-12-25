import { lazy, Suspense, useEffect, useLayoutEffect, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation, useNavigationType, useParams } from "react-router-dom";
import { useAuth } from "./auth";
import HomePage from "./pages/HomePage";
import { ComingSoonPage, FaqPage, PricingPage, SupportPage, FeedbackPage, PrivacyPage, RefundPage, TermsPage } from "./pages/InfoPages";
import { InvoicePage, PurchasesPage } from "./pages/BillingPages";
import CustomLabsPage from "./pages/CustomLabsPage";
import { HackathonPage, HackathonsPage } from "./pages/HackathonsPage";
import CertificatePage from "./pages/CertificatePage";
import CertificatesPage from "./pages/CertificatesPage";
import LabsPage from "./pages/LabsPage";
import VerifyPage from "./pages/VerifyPage";
import UkiyoArtPage from "./pages/UkiyoArtPage";
import HeroLab from "./pages/HeroLab";
import LibraryPage from "./pages/LibraryPage";
import LeaderboardPage from "./pages/LeaderboardPage";
import QuizPage from "./pages/QuizPage";
import ChallengesPage from "./pages/ChallengesPage";
import LoginPage from "./pages/LoginPage";
import NotFoundPage from "./pages/NotFoundPage";
import OnboardingPage from "./pages/OnboardingPage";
import { SHOW_UPCOMING } from "./components/Upcoming";
import { SITE } from "./site";
import ActiveTime from "./components/ActiveTime";
import LessonBar from "./components/LessonBar";

// A page's code is loaded when first needed. If that fails (Chrome drops downloads when the network
// changes, or a deploy replaced the files), try again, then reload the page once (at most every 30 s).
function lazyPage<T extends { default: React.ComponentType }>(load: () => Promise<T>) {
  return lazy(async () => {
    try {
      return await load();
    } catch {
      await new Promise((r) => setTimeout(r, 1000));
      try {
        return await load();
      } catch (e) {
        const KEY = "labbox.reloadedForCode";
        let last = 0;
        try { last = Number(sessionStorage.getItem(KEY) || 0); } catch { /* storage blocked */ }
        if (Date.now() - last > 30_000) {
          try { sessionStorage.setItem(KEY, String(Date.now())); } catch { /* storage blocked */ }
          window.location.reload();
          return new Promise<T>(() => {}); // the reload takes over
        }
        throw e;
      }
    }
  });
}

// The lab page pulls in Monaco and xterm, so load it only when needed.
const LabPage = lazyPage(() => import("./pages/LabPage"));
const CoursePage = lazyPage(() => import("./pages/CoursePage"));
const AdminPage = lazyPage(() => import("./pages/AdminPage")); // only admins ever load it

/** Until the server has said who is signed in. It may be away for a moment (a release, no network): auth.tsx asks again. */
function Waiting() {
  const { noAnswer } = useAuth();
  return (
    <div className="center-screen">
      <div role="status">
        Loading...
        {noAnswer && <p className="muted small-text">LabBox cannot be reached right now. This page tries again every few seconds.</p>}
      </div>
    </div>
  );
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const { pathname, search } = useLocation();
  if (loading) return <Waiting />;
  // Logged out: log in first, then come back here (owner, 25 November: "AI labs" must land on the AI labs).
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(pathname + search)}`} replace />;
  return <>{children}</>;
}

/** Waits for the sign-in check, then shows the page signed in or not (the AI courses' intro pages are public). */
function AuthReady({ children }: { children: ReactNode }) {
  const { loading } = useAuth();
  if (loading) return <Waiting />;
  return <>{children}</>;
}

function SkillsRedirect() {
  const { labId = "" } = useParams();
  return <Navigate to={`/courses/${labId}`} replace />;
}

/**
 * A new page opens at its top (owner, 25 November: pages "auto scroll downwards"). Without this, an in-app link keeps
 * the old page's scroll position. Back and forward (POP) keep the browser's own restore; a #section link and a
 * ?tab= change on the same page do not jump.
 */
function ScrollToTop() {
  const { pathname, hash } = useLocation();
  const nav = useNavigationType();
  useLayoutEffect(() => {
    if (nav !== "POP" && !hash) window.scrollTo(0, 0);
  }, [pathname]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

// The browser tab's name for the pages that do not set one themselves, so that two tabs can be told apart (25 December).
const TITLES: Record<string, string> = { "/labs": "Your labs", "/login": "Log in", "/welcome": "Welcome", "/admin": "Admin", "/ukiyo/art": "The LabBox prints" };

/** It stands before the routes, so its effect runs before the page's own, which may know better (a course's name). A page that
 * says nothing gets the site's name, never the name of the page before it. */
function PageTitle() {
  const { pathname } = useLocation();
  useEffect(() => {
    document.title = TITLES[pathname] ? `${TITLES[pathname]} | ${SITE.full}` : `${SITE.full}: learn tech by doing`;
  }, [pathname]);
  return null;
}

const JarvisLive = lazy(() => import("./components/JarvisLive")); // Jarvis on every signed-in page (specs/jarvis.md)

export default function App() {
  return (
    <>
    <ScrollToTop />
    <PageTitle />
    <Suspense fallback={null}><JarvisLive /></Suspense>
    <ActiveTime />
    <LessonBar />
    <Routes>
      <Route path="/" element={<HomeOrDashboard />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/faq" element={<FaqPage />} />
      <Route path="/pricing" element={<PricingPage />} />
      <Route path="/support" element={<SupportPage />} />
      <Route path="/feedback" element={<FeedbackPage />} />
      <Route path="/contact" element={<Navigate to="/support" replace />} />{/* people type it */}
      <Route path="/coming-soon" element={SHOW_UPCOMING ? <ComingSoonPage /> : <Navigate to="/" replace />} />
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/refund-policy" element={<RefundPage />} />
      <Route path="/purchases" element={<RequireAuth><PurchasesPage /></RequireAuth>} />
      <Route path="/custom-labs" element={<RequireAuth><CustomLabsPage /></RequireAuth>} />
      <Route path="/invoice/:orderId" element={<RequireAuth><InvoicePage /></RequireAuth>} />
      <Route path="/labs" element={<RequireAuth><LabsPage /></RequireAuth>} />
      <Route path="/library" element={<LibraryPage />} />
      <Route path="/leaderboard" element={<LeaderboardPage />} />
      <Route path="/challenges" element={<ChallengesPage />} />
      <Route path="/quiz" element={<QuizPage />} />
      <Route path="/hackathons" element={<HackathonsPage />} />
      <Route path="/hackathons/:slug" element={<HackathonPage />} />
      <Route path="/quiz/:code" element={<RequireAuth><QuizPage /></RequireAuth>} />
      {/* Certificates (owner, 27 November): a certificate's page is public; the address shared is /c/<id>. */}
      <Route path="/certificates" element={<RequireAuth><CertificatesPage /></RequireAuth>} />
      <Route path="/certificates/:id" element={<CertificatePage />} />
      <Route path="/verify" element={<VerifyPage />} />
      <Route path="/verify/:id" element={<VerifyPage />} />
      <Route path="/ukiyo/art" element={<UkiyoArtPage />} />
      {/* Hero designs side by side, development only (owner, 30 November) */}
      {import.meta.env.DEV && <Route path="/hero-lab" element={<HeroLab />} />}
      <Route
        path="/courses/:labId"
        element={<AuthReady><Suspense fallback={<div className="center-screen">Loading...</div>}><CoursePage /></Suspense></AuthReady>}
      />
      <Route
        path="/labs/:labId"
        element={<RequireAuth><Suspense fallback={<div className="center-screen">Loading...</div>}><LabPage /></Suspense></RequireAuth>}
      />
      <Route path="/welcome" element={<RequireAuth><OnboardingPage /></RequireAuth>} />
      {/* The Skill maps section was folded into each lab's course page (owner, 22 November); old links still land. */}
      <Route path="/skills/:labId" element={<SkillsRedirect />} />
      <Route path="/skills" element={<Navigate to="/labs" replace />} />
      <Route path="/tracks/:track" element={<Navigate to="/labs" replace />} />
      <Route
        path="/admin"
        element={<RequireAuth><Suspense fallback={<div className="center-screen">Loading...</div>}><AdminPage /></Suspense></RequireAuth>}
      />
      <Route path="*" element={<AuthReady><NotFoundPage /></AuthReady>} />
    </Routes>
    </>
  );
}

/** Signed-in learners land on their dashboard; the marketing page stays at /?home for everyone. */
function HomeOrDashboard() {
  const { user, loading, noAnswer } = useAuth();
  const { search } = useLocation();
  if (loading) return noAnswer ? <Waiting /> : null;
  if (user && !new URLSearchParams(search).has("home")) return <Navigate to="/labs" replace />;
  return <HomePage />;
}
