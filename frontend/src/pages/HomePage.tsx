import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { api, type CatalogLab } from "../api";
import { useAuth } from "../auth";
import Logo from "../components/Logo";
import { Copyright, SiteLinks } from "../components/SiteFooter";
import HomeAiLabs from "../components/HomeAiLabs";
import HeroPanels from "../components/HeroPanels";
import HomeJarvis from "../components/HomeJarvis";
import HomeAiTools from "../components/HomeAiTools";
import { chosenFill } from "../components/heroFills";
import HeroStrip from "../components/HeroStrip";
import { useHeroVariant } from "../heroVariant";
import { HomeFaq } from "../components/HomeSections";
import HomeCertificate from "../components/HomeCertificate";
import UkiyoMachine from "../components/UkiyoMachine";
import { byCategory, TRACK_LABEL } from "../components/UkiyoDirectory";
import { TRACK_INK, TrackArt } from "../components/UkiyoArt";
import { SITE } from "../site";
import { useTheme } from "../theme";
import { SHOW_UPCOMING, UpcomingCards } from "../components/Upcoming";

/*
 * The public home page in the Ukiyo design (owner, 25 November: "redesign the home page; the inside looks cool").
 * One language with the inside: a framed woodblock print in the hero, fine rules instead of cards, serif headings,
 * one red button per screen, and the dashboard's own directory of labs.
 */

export default function HomePage() {
  const hero = useHeroVariant();
  const { user } = useAuth();
  const { theme, toggle } = useTheme();
  const [catalog, setCatalog] = useState<CatalogLab[] | null>(null);

  useEffect(() => {
    document.title = "LabBox by Telusko: AI labs and hands-on tech labs";
    api.catalog().then(setCatalog).catch(() => setCatalog([]));
  }, []);

  const live = useMemo(() => catalog ?? [], [catalog]);
  const groups = useMemo(() => byCategory(live).filter((g) => g.labs.length), [live]);
  const cta = user ? (
    <Link className="h-btn h-btn-primary" to="/labs">Continue learning →</Link>
  ) : (
    <Link className="h-btn h-btn-primary" to="/login?signup=1">Get started →</Link>
  );
  const allLabs = user ? "/labs" : "/login?signup=1";

  return (
    <div className="home u-home">
      <header className="home-header">
        <Logo to="/" />
        <nav aria-label="Main" className="home-nav">
          <a href="#hero">AI labs</a>{/* jumps to the hero's AI labs (owner, 1 December; was the AI section, 27 November) */}
          <Link to="/library">Premium Reads</Link>
          <Link to="/pricing">Pricing</Link>
          {SHOW_UPCOMING && <a href="#soon">Coming soon</a>}
          <a href="#faq">FAQs</a>
        </nav>
        <span className="spacer" />
        <button className="h-icon" onClick={toggle} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}>
          {theme === "dark" ? "☀" : "☾"}
        </button>
        {user ? (
          <Link className="h-btn h-btn-primary h-btn-sm" to="/labs">Continue learning →</Link>
        ) : (
          <Link className="h-btn h-btn-ghost h-btn-sm" to="/login">Log in</Link>
        )}
      </header>

      <main>
        {/* The hero (owner, 27 November): "The AI wave is here. Learn to ride it." beside the picture that says it, an
            engineer riding a wave of light toward the city (made for LabBox in woodblock style); no terminal over it. */}
        {/* The hero (owner, 30 November): the words in one row above a dark screen of course posters (HeroPanels),
            after a Netflix concept the owner picked; one poster open, a click opens another, the open one opens the course. */}
        {/* Two heroes, one per visitor, 70 to 30 (owner, 30 November; heroVariant.ts) */}
        {hero === "cards" ? (
          <section id="hero" className="uh-hero is-strip" aria-labelledby="hero-title">
            <div className="uh-hero-text">
              <p className="uh-for">Only for serious upskillers</p>
              <h1 id="hero-title"><span className="uh-line">The AI wave is here.</span> <em className="uh-line"><span className="uh-mark">Learn to ride or drown.</span></em></h1>
              <p className="uh-lead">Build real AI apps in your browser. A lab machine with an editor, a terminal and real models is ready in about a minute.</p>
              <p className="uh-promise"><span>No tutorial hell.</span> <em>You learn by building.</em></p>
              <div className="uh-cta">{cta}</div>
            </div>
            <HeroStrip look="editorial" />
          </section>
        ) : (
          <section id="hero" className="uh-hero is-screen" aria-labelledby="hero-title">
            {/* Owner, 30 November: only the two bold lines on the far left, written bottom to top; the rest below the posters. */}
            <h1 id="hero-title" className="uh-hero-vert"><span className="uh-line">The AI wave is here.</span> <em className="uh-line"><span className="uh-mark">Learn to ride or drown.</span></em></h1>
            <HeroPanels fill={chosenFill()} />
            <div className="uh-hero-rest">
              <div>
                <p className="uh-for">Only for serious upskillers</p>
                <p className="uh-lead">Build real AI apps in your browser. A lab machine with an editor, a terminal and real models is ready in about a minute.</p>
                <p className="uh-promise"><span>No tutorial hell.</span> <em>You learn by building.</em></p>
              </div>
              <div className="uh-cta">{cta}</div>
            </div>
          </section>
        )}

        {/* The lab machine, right after the hero (owner, 1 December) */}
        <section id="machine" className="uh-section uh-machine" aria-labelledby="machine-title">
          <UkiyoMachine signedIn={!!user} />
        </section>

        {/* AI labs first, with the Forward Deployed Engineer course in the spotlight (owner, 27 November) */}
        <div className="uh-ai">
          <HomeAiLabs
            labs={live}
            signedIn={!!user}
            thumb={(lab) => <img src={`/home/ai/${lab.id}.webp`} alt="" loading="lazy" />}
            spotArt={<>
              <img src="/home/fde-spotlight.webp" width={1800} height={872} alt="Woodblock print: Utagawa Hiroshige, View toward Kasumigaseki in Edo, about 1830. A wide street of white-walled mansions climbs toward red-lit trees, crowds and processions in the foreground." />
            </>}
            title={<>Build with real models. <em>Start with the job itself.</em></>}
            lead="Each AI lab is a real build on a lab machine in your browser: model calls, RAG search, agents and evals, through the LabBox gateway."
          />
        </div>

        {/* Jarvis, the personal AI agent (owner, 1 December: "add Jarvis to the homepage") */}
        <HomeJarvis signedIn={!!user} />

        {/* AI code completion and personal API keys (owner, 1 December) */}
        <HomeAiTools />

        {live.length > 0 && (
          <section id="labs" className="uh-section uh-labs" aria-labelledby="labs-title">
            <header className="uh-head">
              <p className="u-kicker">Labs</p>
              <h2 id="labs-title">Pick a lab. <em>Start in a minute.</em></h2>
              <p className="uh-section-lead">From your first line of Python to a system under load. Every lab runs in a real machine.</p>
            </header>
            {/* A folding screen: one tall panel per category; the one under the pointer opens wider and lists its labs
                (owner, 25 November, picked from eight layouts) */}
            <div className="uh-screen">
              {groups.map((g) => {
                const label = TRACK_LABEL[g.id] ?? g.id;
                return (
                  <Link key={g.id} to={allLabs} className="uh-panel" aria-label={label}
                    style={{ "--ink": TRACK_INK[g.id] ?? "var(--text)" } as CSSProperties}>
                    <span className="uh-panel-art" aria-hidden="true"><TrackArt track={g.id} /></span>
                    <span className="uh-panel-shade" aria-hidden="true" />
                    <span className="uh-panel-name" aria-hidden="true">{label}</span>
                    <span className="uh-panel-open" aria-hidden="true">
                      <strong>{label}</strong>
                      <ul>{[...g.labs].sort((a, b) => Number(b.id === "forward-deployed-engineer") - Number(a.id === "forward-deployed-engineer"))
                        .map((l) => <li key={l.id}>{l.title}</li>)}</ul>{/* Forward Deployed Engineer first (owner, 1 December) */}
                    </span>
                  </Link>
                );
              })}
            </div>
            <p className="uh-all"><Link to={allLabs}>See labs →</Link></p>
          </section>
        )}

        <section id="certificates" className="uh-section uh-certs" aria-labelledby="cert-title">
          <header className="uh-head">
            <p className="u-kicker">Certificates</p>
            <h2 id="cert-title">Finish a lab. <em>Share the proof.</em></h2>
            <p className="uh-section-lead">Every lab you finish gives you a certificate with its own link, made automatically. Post it on LinkedIn, X, WhatsApp or anywhere else.</p>
          </header>
          <HomeCertificate />
        </section>

        {/* What is coming (owner, 29 November): display only, the owner says when each one is built. */}
        {SHOW_UPCOMING && (
        <section id="soon" className="uh-section uh-soon" aria-labelledby="soon-title">
          <header className="uh-head">
            <p className="u-kicker">Coming soon</p>
            <h2 id="soon-title">What we are building next. <em>For learners who want more.</em></h2>
          </header>
          <UpcomingCards />
          <p className="uh-all"><Link to="/coming-soon">More about what is coming →</Link></p>
        </section>
        )}

        <section className="uh-final" aria-labelledby="final-title">
          <figure className="uh-final-print">
            <div className="uh-frame"><img src="/ukiyo/hira-evening-snow.webp" width={1200} height={607} alt="Woodblock print: Utagawa Hiroshige, Evening Snow on Mount Hira, about 1834" /></div>
            <figcaption className="u-print-credit">Utagawa Hiroshige, Evening Snow on Mount Hira, Eight Views of Omi, about 1834</figcaption>
          </figure>
          <div className="uh-final-text">
            <p className="u-kicker">Begin</p>
            <h2 id="final-title">Your machine is ready <em>when you are.</em></h2>
            <p>Sign up, pick a goal, and you are writing code on a real machine within a minute.</p>
            {user ? (
              <Link className="h-btn h-btn-primary" to="/labs">Continue learning →</Link>
            ) : (
              <Link className="h-btn h-btn-primary" to="/login?signup=1">Start your first lab →</Link>
            )}
          </div>
        </section>

        <section id="faq" className="uh-section" aria-labelledby="faq-title">
          <div className="h-faq-wrap">
            <div className="h-faq-intro">
              <p className="u-kicker">FAQs</p>
              <h2 id="faq-title">Questions, <em>answered.</em></h2>
              <p className="h-faq-lead">Everything about how a lab works, what it costs and what happens to your code. Still curious? Write to <a href={`mailto:${SITE.contactEmail}`}>{SITE.contactEmail}</a>.</p>
              <p className="h-faq-more"><Link to="/faq">All questions →</Link></p>
            </div>
            <HomeFaq />
          </div>
        </section>
      </main>

      <footer className="home-footer">
        <div className="home-footer-brand">
          <Logo />
          <span className="muted small-text">Hands-on AI labs, plus system design, languages, databases and DevOps.</span>
        </div>
        <SiteLinks faq={false} />
        <Copyright />
      </footer>
    </div>
  );
}
