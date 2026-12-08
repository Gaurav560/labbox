import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import {
  admin, api, ApiError, library, libraryImage, type CatalogLab, type LibraryItem, type LibraryItemIn, type LibraryKind, type LibraryLevel,
  type AdminError, type AdminLabReport, type AdminLabRow, type AdminLearner, type LabAccessInfo, type LimitException, type AdminMachine, type AiUsage, type AdminWindow, type FunnelStep,
} from "../api";
import { useAuth } from "../auth";
import Logo from "../components/Logo";
import ThemeButton from "../components/ThemeButton";
import { LIBRARY_TABS } from "./LibraryPage";
import { contactApi, jarvisApi, type ContactMessage, type JarvisAdmin } from "../api";

// The admin area (Phase J): what to improve, and what is running. Only for accounts with is_admin;
// the backend refuses everyone else, this page only hides itself.

const TABS = [
  ["funnel", "Funnel"],
  ["labs", "Labs"],
  ["learners", "Learners"],
  ["access", "Lab access"],
  ["machines", "Machines"],
  ["ai", "OpenAI"],
  ["jarvis", "Jarvis"],
  ["errors", "Errors"],
  ["library", "Premium Reads"],
  ["messages", "Messages"],
] as const;
type Tab = (typeof TABS)[number][0];

const pct = (v: number | null | undefined) => (v == null ? "n/a" : `${Math.round(v * 100)}%`);
const when = (iso: string | null) => (iso ? new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`).toLocaleString() : "never");
const secs = (s: number | null) => (s == null ? "" : s < 90 ? `${Math.round(s)} s` : `${(s / 60).toFixed(1)} min`);

function useLoad<T>(load: () => Promise<T>, deps: unknown[]): [T | null, string | null, () => void] {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    setError(null);
    load().then((d) => live && setData(d)).catch((e) => live && setError(e instanceof ApiError ? e.message : String(e)));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, n]);
  return [data, error, () => setN((x) => x + 1)];
}

function Panel({ title, note, children, actions }: { title: string; note?: string; children: ReactNode; actions?: ReactNode }) {
  return (
    <section className="adm-panel">
      <div className="adm-panel-head">
        <div>
          <h2>{title}</h2>
          {note && <p className="muted small-text">{note}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}

function Bar({ value, max, tone = "brand" }: { value: number; max: number; tone?: "brand" | "warn" }) {
  return (
    <span className={`adm-bar adm-bar-${tone}`} aria-hidden="true">
      <span style={{ width: `${max && value > 0 ? Math.max(2, (100 * value) / max) : 0}%` }} />
    </span>
  );
}

function Loading({ error }: { error: string | null }) {
  return error ? <p className="adm-error" role="alert">{error}</p> : <p className="muted">Loading...</p>;
}

// ---------- tabs ----------

function FunnelTab() {
  const [win, setWin] = useState<AdminWindow>("30d");
  const [steps, error] = useLoad<FunnelStep[]>(() => admin.funnel(win), [win]);
  return (
    <Panel
      title="Funnel"
      note="Learners who signed up in this window, and how far they got. Paywall and payments join after Phase I."
      actions={
        <div className="adm-seg" role="group" aria-label="Window">
          {(["7d", "30d", "90d", "all"] as AdminWindow[]).map((w) => (
            <button key={w} aria-pressed={w === win} onClick={() => setWin(w)}>{w === "all" ? "All" : w}</button>
          ))}
        </div>
      }
    >
      {!steps ? <Loading error={error} /> : steps.length === 0 ? <p className="muted">No sign-ups in this window.</p> : (
        <ol className="adm-funnel">
          {steps.map((s) => (
            <li key={s.key}>
              <span className="adm-funnel-label">{s.label}</span>
              <Bar value={s.count} max={steps[0].count} />
              <span className="adm-num">{s.count}</span>
              <span className="muted small-text adm-funnel-drop">{s.of_previous == null ? "" : `${pct(s.of_previous)} of the step before`}</span>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}

function LabDetail({ id, onBack }: { id: string; onBack: () => void }) {
  const [r, error] = useLoad<AdminLabReport>(() => admin.lab(id), [id]);
  if (!r) return <Loading error={error} />;
  return (
    <>
      <button className="btn btn-small btn-ghost" onClick={onBack}>← All labs</button>
      <Panel title={r.title} note={`${r.learners} learners opened it. Tasks are ranked so the most confusing come first: low pass rate, failed checks and hints per learner.`}>
        <table className="adm-table">
          <thead><tr><th>Task</th><th>Tried</th><th>Pass rate</th><th>Failed checks / learner</th><th>Hints / learner</th><th>Confusion</th></tr></thead>
          <tbody>
            {r.tasks.map((t) => (
              <tr key={t.id}>
                <td>{t.title}<div className="muted small-text">{t.chapter_id}</div></td>
                <td className="adm-num">{t.attempted}</td>
                <td className="adm-num">{pct(t.pass_rate)}</td>
                <td className="adm-num">{t.failed_checks_per_learner}</td>
                <td className="adm-num">{t.hints_per_learner} <span className="muted small-text">of {t.hint_count}</span></td>
                <td><Bar value={t.confusion} max={Math.max(...r.tasks.map((x) => x.confusion), 0.01)} tone="warn" /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
      {r.chapters.map((c) => {
        const most = Math.max(...c.steps.map((s) => s.stopped_here), 1);
        return (
          <Panel key={c.id} title={c.title} note={`${c.started} started, ${c.completed} finished. "Stopped here": unfinished chapters left on that step for 2+ days.`}>
            <table className="adm-table">
              <thead><tr><th>Step</th><th>Stopped here</th><th>Avg time</th><th>Views</th></tr></thead>
              <tbody>
                {c.steps.map((s) => (
                  <tr key={s.index}>
                    <td><span className="muted small-text">{s.index + 1}. {s.type}</span> {s.title}</td>
                    <td><span className="adm-inline"><Bar value={s.stopped_here} max={most} tone="warn" /><span className="adm-num">{s.stopped_here}</span></span></td>
                    <td className="adm-num">{secs(s.avg_seconds)}</td>
                    <td className="adm-num">{s.views}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
        );
      })}
    </>
  );
}

function LabsTab() {
  const [params, setParams] = useSearchParams();
  const open = params.get("lab");
  const [rows, error] = useLoad<AdminLabRow[]>(() => admin.labs(), []);
  if (open) return <LabDetail id={open} onBack={() => setParams({ tab: "labs" })} />;
  return (
    <Panel title="Labs" note="Open a lab to see where learners stop and which tasks confuse them.">
      {!rows ? <Loading error={error} /> : (
        <table className="adm-table">
          <thead><tr><th>Lab</th><th>Learners</th><th>Chapters finished</th><th>Task pass rate</th><th>Most confusing task</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td><button className="adm-link" onClick={() => setParams({ tab: "labs", lab: r.id })}>{r.title}</button></td>
                <td className="adm-num">{r.learners}</td>
                <td className="adm-num">{r.chapters_completed}</td>
                <td className="adm-num">{pct(r.pass_rate)}</td>
                <td className="muted">{r.most_confusing_task ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

// ---------- lab access (owner, 26 November): how many labs a learner may have unlocked at once ----------

const labsWord = (n: number) => `${n} lab${n === 1 ? "" : "s"}`;
const LIMIT_CHOICES = [1, 2, 3, 4, 5, 6, 8, 10, 15, 20];

/** A number with a minus and a plus: the labs a learner may have unlocked at once. */
function Stepper({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  const set = (n: number) => onChange(Math.max(1, Math.min(100, n)));
  return (
    <span className="acc-stepper" role="group" aria-label="Labs at a time">
      <button type="button" onClick={() => set(value - 1)} disabled={value <= 1} aria-label="Fewer labs">−</button>
      <output aria-live="polite">{value}</output>
      <button type="button" onClick={() => set(value + 1)} disabled={value >= 100} aria-label="More labs">+</button>
    </span>
  );
}

/** One learner's own limit: every lab or a number (and, on the Learners tab, the site's setting). */
function LimitSelect({ value, onChange, label, siteLimit }: {
  value: number | null; onChange: (v: number | null) => void; label: string; siteLimit?: number | null;
}) {
  const choices = value && !LIMIT_CHOICES.includes(value) ? [...LIMIT_CHOICES, value].sort((a, b) => a - b) : LIMIT_CHOICES;
  return (
    <select className="acc-select" value={value == null ? "" : String(value)} aria-label={label}
      onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}>
      {siteLimit !== undefined && <option value="">Default ({siteLimit == null ? "every lab" : labsWord(siteLimit)})</option>}
      <option value="0">Every lab</option>
      {choices.map((c) => <option key={c} value={String(c)}>{labsWord(c)}</option>)}
    </select>
  );
}

/*
 * The Lab access tab. Every lab is open until an admin turns the limit on; then each learner unlocks up to N labs (a
 * finished lab, 80% of its tasks, frees its slot; Mondays allow a swap). Exceptions give one learner their own
 * number. Admins are never limited. The rules live in backend/app/slots.py.
 */
function AccessTab() {
  const [data, error, reload] = useLoad<LabAccessInfo>(() => admin.labAccess(), []);
  const [draft, setDraft] = useState<number | null | undefined>(undefined);  // undefined: no change
  const [saved, setSaved] = useState<string | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  if (!data) return <Panel title="Lab access"><Loading error={error} /></Panel>;

  const current = data.limit;
  const value = draft === undefined ? current : draft;
  const on = value != null;
  const dirty = draft !== undefined && draft !== current;
  const say = (v: number | null) => (v == null ? "every lab open" : `${labsWord(v)} at a time`);
  const change = (v: number | null) => { setSaved(null); setFailed(null); setDraft(v); };
  const save = () => admin.setLabAccess(value ?? null)
    .then(() => { setDraft(undefined); setSaved(`Saved: ${say(value)}. Learners see it at once.`); reload(); })
    .catch((e) => setFailed(e instanceof ApiError ? e.message : String(e)));

  return (
    <div className="acc">
      <section className="adm-panel acc-hero" aria-labelledby="acc-title">
        <h2 id="acc-title">Lab access</h2>
        <p className="acc-sentence">
          {on ? <>Each learner works in <strong>{labsWord(value!)}</strong> at a time.</>
            : <>Every learner can open <strong>every lab</strong>.</>}
        </p>
        <div className="acc-controls">
          <div className="adm-seg acc-seg" role="group" aria-label="Lab limit">
            <button type="button" aria-pressed={!on} onClick={() => change(null)}>Every lab</button>
            <button type="button" aria-pressed={on} onClick={() => change(value ?? 3)}>A few at a time</button>
          </div>
          {on && <Stepper value={value!} onChange={change} />}
        </div>
        <div className="acc-save" aria-live="polite">
          {dirty ? (
            <>
              <span>Not saved yet: {say(current)} becomes <strong>{say(value)}</strong>.</span>
              <button type="button" className="btn btn-small acc-save-btn" onClick={save}>Save</button>
              <button type="button" className="btn btn-small btn-ghost" onClick={() => setDraft(undefined)}>Undo</button>
            </>
          ) : saved ? <span className="acc-ok" role="status">✓ {saved}</span> : <span className="muted">Admins are never limited.</span>}
          {failed && <span className="adm-error" role="alert">{failed}</span>}
        </div>
      </section>

      <ol className={`acc-rules ${on ? "" : "is-idle"}`} aria-label="How the limit works">
        <li><span className="acc-n">1</span><strong>Unlock</strong><p>A learner presses Unlock on a lab's course page. A locked lab shows that page and nothing more.</p></li>
        <li><span className="acc-n">2</span><strong>Finish at 80%</strong><p>When 80% of a lab's tasks have passed, its slot frees itself and the lab stays open.</p></li>
        <li><span className="acc-n">3</span><strong>Swap on Mondays</strong><p>On Mondays (India time) a learner may swap an unfinished lab out. Progress is kept.</p></li>
      </ol>
      {!on && <p className="muted small-text acc-idle-note">These rules start once a limit is on.</p>}

      <Exceptions list={data.exceptions} siteLimit={current} onChange={reload} />
    </div>
  );
}

/** Learners with their own limit, which beats the setting for everyone. Add one by name; Remove gives the default back. */
function Exceptions({ list, siteLimit, onChange }: { list: LimitException[]; siteLimit: number | null; onChange: () => void }) {
  const [typed, setTyped] = useState("");
  const [found, setFound] = useState<AdminLearner[]>([]);
  const [failed, setFailed] = useState<string | null>(null);
  useEffect(() => {
    const q = typed.trim();
    if (!q) { setFound([]); return; }
    const t = setTimeout(() => admin.learners(q).then((r) => setFound(r.filter((u) => !u.is_admin).slice(0, 5))).catch(() => setFound([])), 250);
    return () => clearTimeout(t);
  }, [typed]);
  const set = (id: number, v: number | null) => {
    setFailed(null);
    admin.setLearnerLimit(id, v).then(onChange).catch((e) => setFailed(e instanceof ApiError ? e.message : String(e)));
  };
  const mine = new Set(list.map((x) => x.id));
  return (
    <section className="adm-panel acc-exc" aria-labelledby="acc-exc-title">
      <h2 id="acc-exc-title">Exceptions</h2>
      <p className="muted small-text">Learners with their own number. It beats the setting above, either way.</p>
      {list.length > 0 ? (
        <ul className="acc-exc-list">
          {list.map((x) => (
            <li key={x.id}>
              <span className="acc-exc-name">{x.username}</span>
              <LimitSelect value={x.lab_limit} label={`Lab limit for ${x.username}`} onChange={(v) => set(x.id, v)} />
              <button type="button" className="btn btn-small btn-ghost" onClick={() => set(x.id, null)}
                title={`Back to the default (${siteLimit == null ? "every lab" : labsWord(siteLimit)})`}>Remove</button>
            </li>
          ))}
        </ul>
      ) : <p className="acc-empty">No exceptions. Everyone follows the setting above.</p>}
      <div className="acc-add">
        <input className="adm-search" type="search" placeholder="Add a learner by username" aria-label="Add a learner by username"
          value={typed} onChange={(e) => setTyped(e.target.value)} />
        {found.length > 0 && (
          <ul className="acc-found">
            {found.map((u) => (
              <li key={u.id}>
                <span>{u.username}</span>
                {mine.has(u.id) ? <span className="muted small-text">already listed</span> : (
                  <button type="button" className="btn btn-small" onClick={() => { set(u.id, 5); setTyped(""); }}>Give 5 labs</button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
      {failed && <p className="adm-error" role="alert">{failed}</p>}
    </section>
  );
}

/** One learner's own lab limit on the Learners tab: the default, every lab, or a number. Saves at once. */
function LearnerLimit({ user, siteLimit }: { user: AdminLearner; siteLimit: number | null }) {
  const [value, setValue] = useState<number | null>(user.lab_limit ?? null);
  const [err, setErr] = useState<string | null>(null);
  if (user.is_admin) return <span className="muted small-text">no limit</span>;
  const change = (v: number | null) => {
    const before = value;
    setValue(v);
    setErr(null);
    admin.setLearnerLimit(user.id, v).catch((e) => { setValue(before); setErr(e instanceof ApiError ? e.message : String(e)); });
  };
  return (
    <>
      <LimitSelect value={value} onChange={change} label={`Lab limit for ${user.username}`} siteLimit={siteLimit} />
      {err && <div className="adm-error small-text" role="alert">{err}</div>}
    </>
  );
}

function LearnersTab() {
  const [query, setQuery] = useState("");
  const [typed, setTyped] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setQuery(typed.trim()), 300);
    return () => clearTimeout(t);
  }, [typed]);
  const [rows, error] = useLoad<AdminLearner[]>(() => admin.learners(query), [query]);
  const [access] = useLoad<LabAccessInfo>(() => admin.labAccess(), []);
  return (
    <>
    <Panel
      title="Learners"
      note={query ? `Usernames containing "${query}".` : "The 50 newest accounts."}
      actions={<input className="adm-search" type="search" placeholder="Search username" aria-label="Search username" value={typed} onChange={(e) => setTyped(e.target.value)} />}
    >
      {!rows ? <Loading error={error} /> : rows.length === 0 ? <p className="muted">No one matches.</p> : (
        <table className="adm-table">
          <thead><tr><th>Learner</th><th>Joined</th><th>Labs</th><th>XP</th><th>Checks</th><th>Last active</th><th title="Minutes with LabBox open and in use (Indian time), counted since 2 December">Today</th><th>7 days</th><th>All time</th><th>Lab limit</th><th>Plan</th></tr></thead>
          <tbody>
            {rows.map((u) => (
              <tr key={u.id}>
                <td>{u.username} {u.is_admin && <span className="adm-tag">admin</span>}<div className="muted small-text">id {u.id}</div></td>
                <td>{when(u.joined)}</td>
                <td className="adm-num">{u.labs}</td>
                <td className="adm-num">{u.xp}</td>
                <td className="adm-num">{u.checks}</td>
                <td>{when(u.last_active)}</td>
                <td className="adm-num">{spent(u.active_today)}</td>
                <td className="adm-num">{spent(u.active_week)}</td>
                <td className="adm-num">{spent(u.active_total)}</td>
                <td>{access && <LearnerLimit user={u} siteLimit={access.limit} />}</td>
                <td><LearnerPlan user={u} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
    </>
  );
}

/** Time on LabBox (owner, 2 December): "0 m", "45 m" or "1 h 25 m". */
function spent(seconds?: number): string {
  const m = Math.round((seconds ?? 0) / 60);
  if (!m) return "0 m";
  return m < 60 ? `${m} m` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} m` : ""}`;
}

/** One learner's plan on the Learners tab (owner, 28 November): Pro talks with Jarvis. Saves at once. */
function LearnerPlan({ user }: { user: AdminLearner }) {
  const [plan, setPlan] = useState<"free" | "pro">(user.plan ?? "free");
  const [err, setErr] = useState<string | null>(null);
  if (user.is_admin) return <span className="muted small-text">pro (admin)</span>;
  const change = (v: "free" | "pro") => {
    const before = plan;
    setPlan(v);
    setErr(null);
    jarvisApi.setPlan(user.id, v).catch((e) => { setPlan(before); setErr(e instanceof ApiError ? e.message : String(e)); });
  };
  return (
    <>
      <select className="adm-select" aria-label={`Plan for ${user.username}`} value={plan} onChange={(e) => change(e.target.value as "free" | "pro")}>
        <option value="free">No plan</option>{/* nothing is called free (owner, 1 December) */}
        <option value="pro">Pro</option>
      </select>
      {err && <div className="adm-error small-text" role="alert">{err}</div>}
    </>
  );
}

const JARVIS_FIELDS: [string, string, string][] = [
  ["jarvis_daily_usd", "Daily budget (USD)", "Nobody starts a new conversation once today's spend reaches this."],
  ["jarvis_monthly_usd", "Monthly hard stop (USD)", "Everything stops at this, so the OpenAI credit never runs dry."],
  ["jarvis_pro_minutes", "Pro minutes a day", "Per learner."],
  ["jarvis_trial_minutes", "Free trial minutes", "Once per account."],
  ["jarvis_trials_per_day", "Free trials a day", "Across the whole site."],
  ["jarvis_daily_voice_minutes", "Voice minutes a day (learners)", "Live Jarvis: their speech plus his, per learner."],
  ["jarvis_admin_voice_minutes", "Voice minutes a day (admins)", "The same, for admins."],
];

/** The Jarvis tab (owner, 28 November): what it costs, today and this month, and the limits that keep it in budget. */
function JarvisTab() {
  const [data, error, reload] = useLoad<JarvisAdmin>(() => jarvisApi.admin(), []);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null);
  if (!data) return <Panel title="Jarvis"><Loading error={error} /></Panel>;
  const save = async () => {
    const values: Record<string, number> = {};
    for (const [k, v] of Object.entries(draft)) if (v.trim() !== "" && !Number.isNaN(Number(v))) values[k] = Number(v);
    try {
      await jarvisApi.adminSettings(values);
      setDraft({});
      setMsg("Saved.");
      reload();
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    }
  };
  const usd = (v: number) => `$${v.toFixed(v < 1 ? 3 : 2)}`;
  return (
    <>
      <Panel title="Jarvis" note="Realtime voice conversations, measured from the usage OpenAI reports after every reply." actions={<button className="btn btn-small" onClick={reload}>Refresh</button>}>
        <div className="jv-adm-cards">
          <div><span>Today</span><strong>{usd(data.today_usd)}</strong><small>of {usd(data.settings.jarvis_daily_usd)}</small></div>
          <div><span>This month</span><strong>{usd(data.month_usd)}</strong><small>of {usd(data.settings.jarvis_monthly_usd)}</small></div>
          <div><span>Conversations today</span><strong>{data.today_sessions}</strong><small>{data.today_minutes} min, {data.trials_today} trials</small></div>
          <div><span>Cost per minute</span><strong>{data.cost_per_minute_usd == null ? "n/a" : usd(data.cost_per_minute_usd)}</strong><small>this month, measured</small></div>
          <div><span>Pro learners</span><strong>{data.pro_learners}</strong><small>admins count as Pro too</small></div>
        </div>
      </Panel>
      <Panel title="Limits" note="Changes apply to the next conversation.">
        <div className="jv-adm-fields">
          {JARVIS_FIELDS.map(([k, label, hint]) => (
            <label key={k}>
              <span>{label}</span>
              <input type="number" min={0} step="any" value={draft[k] ?? String(data.settings[k])} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} />
              <small className="muted">{hint}</small>
            </label>
          ))}
        </div>
        <button className="btn btn-small btn-primary" onClick={save} disabled={!Object.keys(draft).length}>Save limits</button>
        {msg && <p className="adm-note" role="status">{msg}</p>}
      </Panel>
      <Panel title="Recent conversations">
        {data.recent.length === 0 ? <p className="muted">Nobody has talked with Jarvis yet.</p> : (
          <table className="adm-table">
            <thead><tr><th>Learner</th><th>Kind</th><th>Lab</th><th>Started</th><th>Length</th><th>Cost</th></tr></thead>
            <tbody>
              {data.recent.map((r) => (
                <tr key={r.id}>
                  <td>{r.username}</td><td>{r.kind}</td><td>{r.lab_id ?? "dashboard"}</td><td>{when(r.started_at)}</td>
                  <td className="adm-num">{secs(r.seconds)}</td><td className="adm-num">{usd(r.cost_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </>
  );
}

function MachinesTab() {
  const [rows, error, reload] = useLoad<AdminMachine[]>(() => admin.machines(), []);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const act = useCallback(async (m: AdminMachine, action: "stop" | "kill") => {
    const what = action === "stop"
      ? `Stop ${m.username}'s ${m.lab_title} machine? Their files are kept, and their lab page says an admin stopped it.`
      : `Kill ${m.username}'s ${m.lab_title} machine? It is removed; their files stay and the next start builds a fresh machine.`;
    if (!window.confirm(what)) return;
    setBusy(m.container);
    try {
      await admin.machineAction(m.container, action);
      setMessage(`${action === "stop" ? "Stopped" : "Killed"} ${m.container}`);
      reload();
    } catch (e) {
      setMessage(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }, [reload]);
  return (
    <Panel title="Machines" note="Lab machines running now, oldest first." actions={<button className="btn btn-small" onClick={reload}>Refresh</button>}>
      {message && <p className="adm-note" role="status">{message}</p>}
      {!rows ? <Loading error={error} /> : rows.length === 0 ? <p className="muted">No machine is running.</p> : (
        <table className="adm-table">
          <thead><tr><th>Learner</th><th>Lab</th><th>Running since</th><th>Learner's files</th><th /></tr></thead>
          <tbody>
            {rows.map((m) => (
              <tr key={m.container}>
                <td>{m.username}<div className="muted small-text">{m.container}</div></td>
                <td>{m.lab_title}</td>
                <td>{when(m.started_at)}</td>
                <td className="adm-num">{m.files_mb} MB</td>
                <td className="adm-actions">
                  <button className="btn btn-small" disabled={busy === m.container} onClick={() => act(m, "stop")}>Stop</button>
                  <button className="btn btn-small btn-danger" disabled={busy === m.container} onClick={() => act(m, "kill")}>Kill</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

/* OpenAI credit and usage (owner, 9 December): what is left, where it goes (feature, day, learner, lab), how many
   learners there are now, and what 100 learners would cost. */
const money = (v: number | null | undefined) => (v == null ? "?" : v === 0 ? "$0" : v < 0.01 ? `$${v.toFixed(4)}` : `$${v.toFixed(2)}`);

function AiUsageTab() {
  const [u, error, reload] = useLoad<AiUsage>(() => admin.aiUsage(), []);
  const [data, setData] = useState<AiUsage | null>(null);
  const r = data ?? u;
  const [usd, setUsd] = useState("");
  const [since, setSince] = useState(() => new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" })); // today, India time
  const [saving, setSaving] = useState(false);
  if (!r) return <Panel title="OpenAI"><Loading error={error} /></Panel>;
  const most = Math.max(...r.days.map((d) => d.total_usd), 0.0001);
  const low = r.credit.left_usd != null && r.credit.added_usd != null && r.credit.left_usd < r.credit.added_usd * 0.2;
  const save = async () => {
    const v = Number(usd);
    if (!(v > 0)) return;
    setSaving(true);
    try { setData(await admin.setAiCredit(v, since)); setUsd(""); } finally { setSaving(false); }
  };
  return (
    <>
      <Panel title="OpenAI credit" note="Enter the balance after each top-up; what is left counts down from it as LabBox spends."
        actions={<button className="btn btn-small" onClick={() => { setData(null); reload(); }}>Refresh</button>}>
        {r.credit.out_of_credit_at && Date.now() - new Date(/Z|\+/.test(r.credit.out_of_credit_at) ? r.credit.out_of_credit_at : `${r.credit.out_of_credit_at}Z`).getTime() < 2 * 86_400_000 && (
          <p className="error">OpenAI refused for want of credit (or its key) at {when(r.credit.out_of_credit_at)}. Learners see
            "The AI is resting". Top up on platform.openai.com, then enter the new balance below.</p>
        )}
        <div className="adm-kpis">
          <div className={low ? "is-low" : ""}><span>Left</span><strong>{money(r.credit.left_usd)}</strong>
            <small>{r.credit.added_usd == null ? "enter a top-up below" : `of ${money(r.credit.added_usd)} since ${r.credit.since}`}</small></div>
          <div><span>Lasts</span><strong>{r.credit.days_left == null ? "?" : `${Math.floor(r.credit.days_left)} days`}</strong><small>at the last 7 days' pace</small></div>
          <div><span>Today</span><strong>{money(r.totals.today_usd)}</strong><small>India time</small></div>
          <div><span>This week</span><strong>{money(r.totals.week_usd)}</strong><small>from Monday</small></div>
          <div><span>This month</span><strong>{money(r.totals.month_usd)}</strong></div>
          <div><span>All time</span><strong>{money(r.totals.total_usd)}</strong></div>
        </div>
        <form className="adm-credit" onSubmit={(e) => { e.preventDefault(); void save(); }}>
          <label>Balance after a top-up (USD) <input type="number" min="1" step="0.01" value={usd} onChange={(e) => setUsd(e.target.value)} placeholder="100" /></label>
          <label>From <input type="date" value={since} onChange={(e) => setSince(e.target.value)} /></label>
          <button className="btn btn-small" type="submit" disabled={saving || !(Number(usd) > 0)}>Save</button>
        </form>
      </Panel>

      <Panel title="Learners now">
        <div className="adm-kpis">
          <div><span>Accounts</span><strong>{r.users.accounts}</strong><small>{r.users.pro} Pro</small></div>
          <div><span>Active today</span><strong>{r.users.active_today}</strong></div>
          <div><span>Active this week</span><strong>{r.users.active_week}</strong></div>
          <div><span>Used AI today</span><strong>{r.users.ai_today}</strong></div>
          <div><span>Used AI this week</span><strong>{r.users.ai_week}</strong></div>
        </div>
      </Panel>

      <Panel title={`For ${r.projection.users} learners`} note="What the same number of active learners would cost, at today's habits and at every limit.">
        <div className="adm-kpis">
          <div><span>A day, as now</span><strong>{money(r.projection.day_usd)}</strong><small>{money(r.projection.per_active_user_day_usd)} per active learner a day</small></div>
          <div><span>A week, as now</span><strong>{money(r.projection.week_usd)}</strong></div>
          <div><span>A day, worst case</span><strong>{money(r.projection.worst_day_usd)}</strong></div>
          <div><span>A week, worst case</span><strong>{money(r.projection.worst_week_usd)}</strong></div>
        </div>
      </Panel>

      <Panel title="By feature" note="Calls and learners are for the last 30 days.">
        <table className="adm-table">
          <thead><tr><th>Feature</th><th>Today</th><th>This week</th><th>This month</th><th>All time</th><th>Calls</th><th>Learners</th></tr></thead>
          <tbody>
            {r.features.map((f) => (
              <tr key={f.feature} className={f.total_usd === 0 ? "muted" : ""}>
                <td>{f.feature}</td>
                <td className="adm-num">{money(f.today_usd)}</td><td className="adm-num">{money(f.week_usd)}</td>
                <td className="adm-num">{money(f.month_usd)}</td><td className="adm-num">{money(f.total_usd)}</td>
                <td className="adm-num">{f.calls_30d}</td><td className="adm-num">{f.users_30d}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {r.fish_audio_30d_usd > 0 && <p className="muted small-text">Jarvis's voice (Fish Audio, billed separately): {money(r.fish_audio_30d_usd)} in 30 days.</p>}
      </Panel>

      <Panel title="Last 30 days">
        <div className="adm-grid">
          <table className="adm-table">
            <thead><tr><th>Day</th><th>Spend</th><th>Learners</th><th>Mostly</th></tr></thead>
            <tbody>
              {[...r.days].reverse().map((d) => {
                const top = Object.entries(d.by_feature).sort((a, b) => b[1] - a[1])[0];
                return (
                  <tr key={d.day}>
                    <td>{d.day}</td>
                    <td><span className="adm-inline"><Bar value={d.total_usd} max={most} /><span className="adm-num">{money(d.total_usd)}</span></span></td>
                    <td className="adm-num">{d.users}</td>
                    <td className="muted">{top && top[1] > 0 ? top[0] : ""}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <div>
            <h3>Top learners</h3>
            <table className="adm-table"><tbody>{r.top_users.map((t) => <tr key={t.name}><td>{t.name}<div className="muted small-text">{t.main_feature}</div></td><td className="adm-num">{money(t.usd_30d)}</td></tr>)}</tbody></table>
            <h3>Top labs</h3>
            <table className="adm-table"><tbody>{r.top_labs.map((t) => <tr key={t.name}><td>{t.name}<div className="muted small-text">{t.main_feature}</div></td><td className="adm-num">{money(t.usd_30d)}</td></tr>)}</tbody></table>
          </div>
        </div>
        <ul className="muted small-text">{r.notes.map((n) => <li key={n}>{n}</li>)}</ul>
      </Panel>
    </>
  );
}

/* Feedback and support messages (owner, 1 December): read them, reply by email, close them. */
function MessagesTab() {
  const [status, setStatus] = useState<"open" | "closed" | "all">("open");
  const [rows, error, reload] = useLoad<ContactMessage[]>(() => contactApi.list(status), [status]);
  const close = (m: ContactMessage) => contactApi.setStatus(m.id, m.status === "open" ? "closed" : "open").then(reload).catch(() => {});
  return (
    <Panel title="Messages" note="Feedback and support requests from learners and visitors. Reply by email, then close the message."
      actions={<>
        <select className="adm-select" aria-label="Which messages" value={status} onChange={(e) => setStatus(e.target.value as typeof status)}>
          <option value="open">Open</option><option value="closed">Closed</option><option value="all">All</option>
        </select>
        <button className="btn btn-small" onClick={reload}>Refresh</button>
      </>}>
      {!rows ? <Loading error={error} /> : rows.length === 0 ? <p className="muted">No {status === "all" ? "" : status} messages.</p> : (
        <table className="adm-table">
          <thead><tr><th>When</th><th>Kind</th><th>From</th><th>Message</th><th /></tr></thead>
          <tbody>
            {rows.map((m) => (
              <tr key={m.id}>
                <td>{when(m.created_at)}</td>
                <td>{m.kind === "support" ? "Support" : "Feedback"}{m.topic && <div className="muted small-text">{m.kind === "feedback" ? `${m.topic} of 5` : m.topic}</div>}</td>
                <td>{m.username ?? <span className="muted">visitor</span>}{m.email && <div className="small-text"><a href={`mailto:${m.email}?subject=${encodeURIComponent(`Re: your LabBox ${m.kind}`)}`}>{m.email}</a></div>}</td>
                <td className="adm-msg">{m.message}{m.page && <div className="muted small-text">from {m.page}</div>}</td>
                <td><button className="btn btn-small" onClick={() => close(m)}>{m.status === "open" ? "Close" : "Reopen"}</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

function ErrorsTab() {
  const [rows, error, reload] = useLoad<AdminError[]>(() => admin.errors(), []);
  return (
    <Panel title="Errors" note="The latest server errors (5xx). Search the logs for the request id to see the whole story."
      actions={<button className="btn btn-small" onClick={reload}>Refresh</button>}>
      {!rows ? <Loading error={error} /> : rows.length === 0 ? <p className="muted">No server errors recorded. Good.</p> : (
        <table className="adm-table">
          <thead><tr><th>When</th><th>Request</th><th>Status</th><th>Error</th><th>Request id</th></tr></thead>
          <tbody>
            {rows.map((e, i) => (
              <tr key={`${e.request_id}-${i}`}>
                <td>{when(e.at)}</td>
                <td><code>{e.method} {e.route}</code><div className="muted small-text">{e.ms} ms</div></td>
                <td className="adm-num">{e.status}</td>
                <td className="adm-err-text">{e.error || <span className="muted">(no message)</span>}</td>
                <td><code>{e.request_id}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

const EMPTY: LibraryItemIn = { kind: "book", title: "", authors: "", year: null, url: "", note: "", topic: "", lab: "", practice: "", level: "", free: false, featured: false };

const readFile = (file: File) => new Promise<string>((resolve, reject) => {
  const reader = new FileReader();
  reader.onload = () => resolve(String(reader.result));
  reader.onerror = () => reject(new Error("The file could not be read"));
  reader.readAsDataURL(file);
});

function LibraryForm({ start, labs, image, onSave, onCancel, onRemoveImage }: {
  start: LibraryItemIn; labs: CatalogLab[]; image?: string;
  onSave: (item: LibraryItemIn, picture: string | null) => Promise<void>; onCancel?: () => void; onRemoveImage?: () => Promise<void>;
}) {
  const [item, setItem] = useState<LibraryItemIn>(start);
  const [picture, setPicture] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = <K extends keyof LibraryItemIn>(key: K, value: LibraryItemIn[K]) => setItem((i) => ({ ...i, [key]: value }));
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await onSave(item, picture);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="lib-form" onSubmit={submit} aria-label={onCancel ? "Edit library item" : "Add a library item"}>
      <label>Section
        <select value={item.kind} onChange={(e) => set("kind", e.target.value as LibraryKind)}>
          {LIBRARY_TABS.map(([k, label]) => <option key={k} value={k}>{label}</option>)}
        </select>
      </label>
      <label>Title<input required maxLength={200} value={item.title} onChange={(e) => set("title", e.target.value)} /></label>
      <label>Authors<input maxLength={200} value={item.authors} onChange={(e) => set("authors", e.target.value)} /></label>
      <label>Year<input type="number" min={1000} max={2100} value={item.year ?? ""} onChange={(e) => set("year", e.target.value ? Number(e.target.value) : null)} /></label>
      <label>Link<input type="url" maxLength={500} placeholder="https://" value={item.url} onChange={(e) => set("url", e.target.value)} /></label>
      <label>Topic<input maxLength={40} placeholder="AI, Databases, Systems..." value={item.topic} onChange={(e) => set("topic", e.target.value)} /></label>
      <label>Level
        <select value={item.level} onChange={(e) => set("level", e.target.value as LibraryLevel)}>
          <option value="">(not shown)</option><option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option><option value="advanced">Advanced</option>
        </select>
      </label>
      <label>Practise it in (lab)
        <select value={item.lab} onChange={(e) => set("lab", e.target.value)}>
          <option value="">(no lab)</option>
          {labs.map((l) => <option key={l.id} value={l.id}>{l.title}</option>)}
        </select>
      </label>
      <label>Where in the lab<input maxLength={80} placeholder="chapter 6, the HNSW index" value={item.practice} onChange={(e) => set("practice", e.target.value)} /></label>
      <label className="lib-check"><input type="checkbox" checked={item.free} onChange={(e) => set("free", e.target.checked)} />Free to read online</label>
      <label className="lib-check"><input type="checkbox" checked={item.featured} onChange={(e) => set("featured", e.target.checked)} />Start here (the big card of its section)</label>
      <div className="lib-form-wide lib-form-picture">
        {(picture || image) && <img src={picture ?? libraryImage(image!)} alt="The picture shown on the Library page" />}
        <label>Picture (a book cover, a paper's first page, a view of the blog: JPEG, PNG or WebP, up to 6 MB)
          <input type="file" accept="image/jpeg,image/png,image/webp" onChange={async (e) => {
            const file = e.target.files?.[0];
            setPicture(file ? await readFile(file) : null);
          }} />
        </label>
        {image && !picture && onRemoveImage && <button className="btn btn-small" type="button" onClick={onRemoveImage}>Remove the picture</button>}
      </div>
      <label className="lib-form-wide">Why read it (shown for research papers only)
        <textarea maxLength={1000} rows={3} value={item.note} onChange={(e) => set("note", e.target.value)} />
      </label>
      {error && <p className="adm-error lib-form-wide" role="alert">{error}</p>}
      <div className="lib-form-wide lib-form-actions">
        <button className="btn btn-small btn-primary" type="submit" disabled={busy}>{onCancel ? "Save changes" : "Add to the library"}</button>
        {onCancel && <button className="btn btn-small" type="button" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  );
}

function LibraryTab() {
  const [kind, setKind] = useState<LibraryKind>("book");
  const [items, error, reload] = useLoad<LibraryItem[]>(() => library.list(), []);
  const [editing, setEditing] = useState<LibraryItem | null>(null);
  const [added, setAdded] = useState(0);
  const [labs] = useLoad<CatalogLab[]>(() => api.catalog(), []);
  const rows = (items ?? []).filter((i) => i.kind === kind);
  const fields = (i: LibraryItem): LibraryItemIn => ({
    kind: i.kind, title: i.title, authors: i.authors, year: i.year, url: i.url, note: i.note, topic: i.topic,
    lab: i.lab, practice: i.practice, level: i.level, free: i.free, featured: i.featured,
  });
  const remove = async (i: LibraryItem) => {
    if (!window.confirm(`Remove "${i.title}" from the library? This cannot be undone.`)) return;
    await library.remove(i.id);
    reload();
  };
  return (
    <>
      <Panel title="Premium Reads" note="Books, research papers and tech blogs everyone sees on the Premium Reads page. Changes show at once."
        actions={
          <div className="adm-seg" role="group" aria-label="Section">
            {LIBRARY_TABS.map(([k, label]) => (
              <button key={k} aria-pressed={k === kind} onClick={() => { setKind(k); setEditing(null); }}>{label}</button>
            ))}
          </div>
        }>
        {!items ? <Loading error={error} /> : rows.length === 0 ? <p className="muted">Nothing in this section yet.</p> : (
          <table className="adm-table">
            <thead><tr><th>Order</th><th>Title</th><th>Topic</th><th>Year</th><th /></tr></thead>
            <tbody>
              {rows.map((i, n) => (
                <tr key={i.id}>
                  <td className="lib-order">
                    <button className="btn btn-small btn-ghost" aria-label={`Move ${i.title} up`} disabled={n === 0}
                      onClick={() => library.move(i.id, "up").then(reload)}>↑</button>
                    <button className="btn btn-small btn-ghost" aria-label={`Move ${i.title} down`} disabled={n === rows.length - 1}
                      onClick={() => library.move(i.id, "down").then(reload)}>↓</button>
                  </td>
                  <td>
                    {i.url ? <a href={i.url} target="_blank" rel="noopener noreferrer">{i.title}</a> : i.title}
                    <div className="muted small-text">{i.authors}{i.featured ? " · Start here" : ""}</div>
                  </td>
                  <td>{i.topic}</td>
                  <td className="adm-num">{i.year ?? ""}</td>
                  <td className="lib-row-actions">
                    <button className="btn btn-small" onClick={() => setEditing(i)}>Edit</button>
                    <button className="btn btn-small" onClick={() => remove(i)}>Remove</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
      {editing ? (
        <Panel title={`Edit: ${editing.title}`}>
          <LibraryForm key={editing.id} labs={labs ?? []} start={fields(editing)} image={editing.image} onCancel={() => setEditing(null)}
            onRemoveImage={async () => { setEditing(await library.removeImage(editing.id)); reload(); }}
            onSave={async (item, picture) => {
              await library.change(editing.id, item);
              if (picture) await library.setImage(editing.id, picture);
              setEditing(null);
              reload();
            }} />
        </Panel>
      ) : (
        <Panel title="Add an item" note="It goes to the end of its section; move it up from the list.">
          <LibraryForm key={`${added}-${kind}`} labs={labs ?? []} start={{ ...EMPTY, kind }}
            onSave={async (item, picture) => {
              const made = await library.add(item);
              if (picture) await library.setImage(made.id, picture);
              setKind(item.kind);
              setAdded((x) => x + 1);
              reload();
            }} />
        </Panel>
      )}
    </>
  );
}

export default function AdminPage() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const tab = (TABS.find(([id]) => id === params.get("tab"))?.[0] ?? "funnel") as Tab;
  if (user && !user.is_admin) return <Navigate to="/labs" replace />;
  return (
    <div className="labs-page adm-page">
      <header className="topbar">
        <Logo to="/" />
        <span className="adm-title">Admin</span>
        <span className="spacer" />
        <ThemeButton />
        <Link className="btn btn-small btn-ghost" to="/labs">Back to labs</Link>
      </header>
      <main className="adm-main">
        <nav className="adm-tabs" aria-label="Admin sections">
          {TABS.map(([id, label]) => (
            <button key={id} aria-current={id === tab ? "page" : undefined} onClick={() => setParams({ tab: id })}>{label}</button>
          ))}
        </nav>
        {tab === "funnel" && <FunnelTab />}
        {tab === "labs" && <LabsTab />}
        {tab === "learners" && <LearnersTab />}
        {tab === "access" && <AccessTab />}
        {tab === "machines" && <MachinesTab />}
        {tab === "ai" && <AiUsageTab />}
        {tab === "jarvis" && <JarvisTab />}
        {tab === "errors" && <ErrorsTab />}
        {tab === "library" && <LibraryTab />}
        {tab === "messages" && <MessagesTab />}
      </main>
    </div>
  );
}
