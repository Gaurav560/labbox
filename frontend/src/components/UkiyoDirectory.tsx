import { useMemo, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import type { LabAccess, LabInfo, Progress } from "../api";
import LockIcon from "./LockIcon";
import { labBrand } from "../brand";
import { BrushLevel, InkProgress, Seal, TRACK_INK, TRACK_MOTIF, TrackArt } from "./UkiyoArt";
import { HERO_COURSES } from "./heroCourses";

/*
 * The lab directory of the Ukiyo design: category tiles (a print, the name, how many labs) that narrow a list of lab
 * rows grouped by category. The dashboard shows it with each learner's progress; the home page shows the same
 * directory to visitors (owner, 25 November: the home page should look like the inside).
 */

export const TRACK_LABEL: Record<string, string> = {
  languages: "Languages",
  frameworks: "Frameworks",
  databases: "Databases",
  devops: "DevOps",
  "system-design": "System design",
  ai: "AI",
  cloud: "Cloud",
  aws: "AWS",
  interview: "Interview",
};

// Labs show by category, in this order (owner, 23 November); a track missing here still shows, after these. A category in
// UPCOMING shows a quiet "coming soon" line without labs: "cloud" and "aws" stood there until 25 December, and go back in
// when a lab of theirs is being written.
export const CATEGORY_ORDER = ["ai", "languages", "frameworks", "system-design", "databases", "devops", "cloud", "aws", "interview"];
const UPCOMING = new Set<string>();
const LEVEL_ORDER: Record<string, number> = { beginner: 0, intermediate: 1, advanced: 2 };
// AI labs follow the home page's order (owner, 2 December: the Forward Deployed Engineer first on the dashboard too);
// an AI lab not in that list comes after them.
const AI_RANK = new Map(HERO_COURSES.map((c, i) => [c.id, i]));
const aiRank = (l: { id: string; track: string }) => (l.track === "ai" ? AI_RANK.get(l.id) ?? 99 : 0);
// The AI labs still being written, shown under the AI labs as "Coming soon" (not links).
const AI_SOON = HERO_COURSES.filter((c) => !c.live);
const SOON_LOGO: Record<string, string> = {
  "agent-security": "owasp", "evals-and-observability": "pytest", "coding-agents": "claude", "mcp-servers": "mcp", "agent-from-scratch": "python",
};

/** What a row needs: the public catalog has all of it; the dashboard's labs add progress. */
export type DirectoryLab = LabInfo & { id: string; title: string; chapter_count: number; description?: string; progress?: Progress; access?: LabAccess; listed?: boolean };
type Group<L> = { id: string; labs: L[] };

/** How many of these labs the site offers: an old short lab that only this learner still sees is shown, not counted. */
export const offered = (labs: { id: string; listed?: boolean }[]) => labs.filter((l) => l.listed !== false).length;

export function byCategory<L extends DirectoryLab>(labs: L[]): Group<L>[] {
  const ids = [...CATEGORY_ORDER, ...labs.map((l) => l.track).filter((t) => !CATEGORY_ORDER.includes(t))];
  return [...new Set(ids)]
    .map((id) => ({
      id,
      labs: labs
        .filter((l) => l.track === id)
        // AI labs in the home page's order; the others from the easiest on: beginner courses first, the shorter one first,
        // then A to Z (Docker above Kubernetes, Python above Rust). Old short labs a learner still has come last.
        .sort((a, b) => aiRank(a) - aiRank(b) || Number(a.listed === false) - Number(b.listed === false)
          || (LEVEL_ORDER[a.level ?? ""] ?? 9) - (LEVEL_ORDER[b.level ?? ""] ?? 9) || a.chapter_count - b.chapter_count || a.title.localeCompare(b.title)),
    }))
    .filter((g) => g.labs.length > 0 || UPCOMING.has(g.id));
}

/** The categories as compact tiles: a print, the name, how many labs. Picking one narrows the directory. */
export function Categories<L extends DirectoryLab>({ groups, shown, onShow }: { groups: Group<L>[]; shown: string; onShow: (id: string) => void }) {
  return (
    <nav className="u-cats" aria-label="Categories" style={{ "--n": groups.length + 1 } as CSSProperties}>
      <button type="button" className="u-cat is-all" aria-pressed={shown === "all"} onClick={() => onShow("all")}>
        <span className="u-cat-art" aria-hidden="true"><img className="u-print u-labprint" src="/ukiyo/great-wave.webp" alt="" /></span>
        <span className="u-cat-name">All labs</span>
        <span className="u-cat-count">{groups.reduce((n, g) => n + offered(g.labs), 0)}</span>
      </button>
      {groups.map((g) => (
        <button type="button" key={g.id} className={`u-cat ${g.labs.length ? "" : "is-soon"}`} aria-pressed={shown === g.id}
          onClick={() => onShow(shown === g.id ? "all" : g.id)} style={{ "--ink": TRACK_INK[g.id] ?? "var(--text)" } as CSSProperties}>
          <span className="u-cat-art" aria-hidden="true"><TrackArt track={g.id} /></span>
          <span className="u-cat-name">{TRACK_LABEL[g.id] ?? g.id}</span>
          <span className="u-cat-count">{offered(g.labs) || "soon"}</span>
          <span className="u-cat-motif">{TRACK_MOTIF[g.id] ?? ""}</span>
        </button>
      ))}
    </nav>
  );
}

/** How long a lab takes: "45 min" or "about 9 h". */
function duration(minutes: number): string {
  return minutes < 90 ? `${minutes} min` : `about ${Math.round(minutes / 60)} h`;
}

/** One lab: its logo, title and line, level, size and (signed in) progress. The whole row is the link. */
export function LabRow({ lab, to }: { lab: DirectoryLab; to: string }) {
  const done = lab.progress?.passed_tasks ?? 0;
  const total = lab.progress?.total_tasks ?? 0;
  const finished = total > 0 && done === total;
  const brand = labBrand(lab.cover_credit);
  const locked = lab.access === "locked";  // a limit is on and this lab is not unlocked (owner, 26 November)
  return (
    <li className={`u-row ${finished ? "is-done" : ""} ${locked ? "is-locked" : ""}`}>
      <Link to={to} className="u-row-link">
        <span className="u-row-logo" aria-hidden="true">
          {brand ? <img src={brand.logo} alt="" /> : <span className="u-row-mono">{lab.title.slice(0, 1)}</span>}
        </span>
        <span className="u-row-main">
          <strong className="u-row-title">{lab.title}</strong>
          <span className="u-row-line">{lab.subtitle || lab.description}</span>
        </span>
        <span className="u-row-level"><BrushLevel level={lab.level} /></span>
        <span className="u-row-size">
          {lab.chapter_count} chapter{lab.chapter_count === 1 ? "" : "s"}
          {lab.progress && <><br />{total} task{total === 1 ? "" : "s"}</>}
          {lab.progress && lab.estimated_minutes && <><br />{duration(lab.estimated_minutes)}</>}
        </span>
        <span className="u-row-progress">
          {!lab.progress ? (lab.estimated_minutes ? <small className="muted">{duration(lab.estimated_minutes)}</small> : null)
            : locked ? <small className="u-row-lock"><LockIcon size={13} />Locked</small>
            : finished ? <Seal lines={["✓"]} size={30} title="Finished" />
            : done ? <><InkProgress value={done / total} label={`${lab.title}: ${done} of ${total} tasks`} /><small>{done} / {total}</small></>
            : <small className="muted">Not started</small>}
        </span>
        <span className="u-row-go" aria-hidden="true">→</span>
      </Link>
    </li>
  );
}

/** Category tiles, then one ruled group of rows per category. `link` gives each row's target. */
export function Directory<L extends DirectoryLab>({ labs, link, initial = "all" }: { labs: L[]; link: (lab: L) => string; initial?: string }) {
  const [shown, setShown] = useState<string>(initial);
  const groups = useMemo(() => byCategory(labs), [labs]);
  return (
    <>
      <Categories groups={groups} shown={shown} onShow={setShown} />
      {groups.filter((g) => shown === "all" || g.id === shown).map((g) => (
        <section key={g.id} id={`category-${g.id}`} className="u-group" aria-label={TRACK_LABEL[g.id] ?? g.id}
          style={{ "--ink": TRACK_INK[g.id] ?? "var(--text)" } as CSSProperties}>
          <h3 className="u-group-title">
            <span className="u-group-art" aria-hidden="true"><TrackArt track={g.id} /></span>
            <span className="u-group-name">{TRACK_LABEL[g.id] ?? g.id}</span>
            <span className="u-group-count">{g.labs.length ? `${offered(g.labs)} lab${offered(g.labs) === 1 ? "" : "s"}` : "coming soon"}</span>
          </h3>
          {g.labs.length ? (
            <ol className="u-rows">
              {g.labs.map((lab) => <LabRow key={lab.id} lab={lab} to={link(lab)} />)}
              {g.id === "ai" && AI_SOON.filter((c) => !labs.some((l) => l.id === c.id)).map((c) => (
                <li key={c.id} className="u-row is-soon">
                  <div className="u-row-link" aria-label={`${c.title}: coming soon`}>
                    <span className="u-row-logo" aria-hidden="true">
                      {SOON_LOGO[c.id] ? <img src={`/logos/${SOON_LOGO[c.id]}.svg`} alt="" /> : <span className="u-row-mono">{c.title.slice(0, 1)}</span>}
                    </span>
                    <span className="u-row-main">
                      <strong className="u-row-title">{c.title}</strong>
                      <span className="u-row-line">{c.line}</span>
                    </span>
                    <span className="u-row-level" />
                    <span className="u-row-size" />
                    <span className="u-row-progress"><small className="u-row-soon">Coming soon</small></span>
                    <span className="u-row-go" aria-hidden="true" />
                  </div>
                </li>
              ))}
            </ol>
          ) : (
            <p className="u-soon">{TRACK_LABEL[g.id] ?? g.id} labs are being written. They will appear here.</p>
          )}
        </section>
      ))}
    </>
  );
}
