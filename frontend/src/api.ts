// All HTTP calls go through here. The login is an HttpOnly cookie the browser sends by itself (owner, 5 December): no
// script on the page can read it. Changes carry the CSRF header, copied from the readable CSRF cookie.

const OLD_TOKEN_KEY = "labbox.token"; // where the login was kept before 5 December

function cookie(name: string): string {
  // On HTTPS only the __Host- name, which no other address can set (security review, 5 December).
  const full = window.location.protocol === "https:" ? `__Host-${name}` : name;
  const m = document.cookie.match(new RegExp(`(?:^|;\\s*)${full}=([^;]*)`));
  return m ? decodeURIComponent(m[1]) : "";
}

let oldLogin: string | null = null;
try {
  oldLogin = localStorage.getItem(OLD_TOKEN_KEY);
  localStorage.removeItem(OLD_TOKEN_KEY);
} catch { /* storage blocked: nothing to move */ }

/** True when this browser may be signed in (the CSRF cookie lives as long as the login, or an old stored login is being
 * moved), so a visitor's first page need not ask the server. */
export function maybeSignedIn(): boolean {
  return Boolean(cookie("labbox_csrf") || oldLogin);
}

/** A login kept in browser storage by an older page moves into the cookie once, and the stored copy is deleted. Every
 * request waits for this, so nothing is sent before the move. */
const moved: Promise<void> = (async () => {
  const old = oldLogin;
  if (!old) return;
  await fetch("/api/auth/session", { method: "POST", headers: { Authorization: `Bearer ${old}` } }).catch(() => {});
})();

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(method: string, path: string, body?: unknown, again = method === "GET", keepalive = false): Promise<T> {
  await moved;
  const headers: Record<string, string> = {};
  if (method !== "GET" && method !== "HEAD") headers["X-CSRF-Token"] = cookie("labbox_csrf");
  if (body !== undefined) headers["Content-Type"] = "application/json";

  // A read that finds no network for a moment (a phone moving from Wi-Fi to mobile data), or the server just starting
  // again after a release (502, 504), is asked twice more before the page says so. A change is never sent twice, unless
  // sending it twice does nothing more (`again`: starting a machine that runs already, a chapter that prepares itself once).
  const waits = again ? [400, 1500] : [];
  let res: Response;
  for (let i = 0; ; i++) {
    try {
      res = await fetch(path, { method, headers, keepalive, body: body === undefined ? undefined : JSON.stringify(body) });
      if (i >= waits.length || (res.status !== 502 && res.status !== 504)) break;
    } catch {
      if (i >= waits.length) throw new ApiError(0, "Cannot reach the server");
    }
    await new Promise((r) => setTimeout(r, waits[i]));
  }
  // An expired login sends you to the login page and, signed in again, back to where you were; except the start-up "who am
  // I" check (public pages like the home page must still load). An answer that comes when the login page is open already
  // changes nothing.
  if (res.status === 401 && !path.startsWith("/api/auth/") && path !== "/api/me") {
    const { pathname, search, hash } = window.location;
    if (pathname !== "/login") window.location.assign(`/login?next=${encodeURIComponent(pathname + search + hash)}`);
    throw new ApiError(401, "Session expired, please log in again");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    const message = typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((d) => d.msg).join(", ")
      : typeof detail?.message === "string" ? detail.message : res.statusText;
    throw new ApiError(res.status, message || `Request failed (${res.status})`);
  }
  return data as T;
}

const q = encodeURIComponent;

// ---------- types ----------

export interface User { id: number; username: string; is_admin?: boolean; plan?: "free" | "pro"; display_name?: string | null; pro_until?: string | null }
export interface AuthResponse { token: string; user: User }
export interface Progress { passed_tasks: number; total_tasks: number }
export interface LabInfo {
  subtitle: string;
  track: string;
  tags: string[];
  level: string | null;
  estimated_minutes: number | null;
  cover_url: string | null; // the lab's own cover; otherwise LabCover draws one
  cover_credit: { by: string; url: string; source: string } | null;
}
/** open: no limit; unlocked: holds a slot; finished: 80% of tasks passed (open for good); locked: course page only. */
export type LabAccess = "open" | "unlocked" | "finished" | "locked";
export interface Slots { limit: number | null; used: number; free: number | null; swap_open: boolean; next_swap: string; labs: Record<string, LabAccess> }
export interface LabSummary extends LabInfo { id: string; title: string; description: string; language: string; chapter_count: number; progress: Progress; access?: LabAccess }
/** The dashboard's first card: continue where the learner left off, or where to start. */
export interface NextStep { kind: "continue" | "start"; lab_id: string; lab_title: string; chapter_id: string; chapter_title: string; chapter_number: number; chapters: number; step: number; steps: number; reason: string | null; track?: string; step_title?: string | null; code?: string[] }
export interface TaskExample { call: string; gives: string; note: string | null }
export interface Task { id: string; title: string; passed: boolean | null; xp: number; hint_count: number; hints_used: number; examples?: TaskExample[] }
export interface Chapter { id: string; title: string; tasks: Task[]; minutes: number | null; part?: string | null; topics?: { title: string; step: number }[]; has_setup: boolean; folder?: string | null; locked?: boolean }
export interface PreviewPort { name: string; port: number; path: string }
export interface Need { know: string; why: string; lab: string | null; lab_title: string | null; where: string }
export interface BeforeYouStart { summary: string; needs: Need[] }
export interface LabDetail extends LabInfo { before_you_start?: BeforeYouStart | null; preview: PreviewPort[]; services: string[]; check_mode: "fresh" | "live" | "machine"; id: string; title: string; description: string; language: string; chapters: Chapter[]; progress: Progress; access?: LabAccess; ide?: boolean /* false: no VS Code, only the Lite editor */ }
export type StepType = "story" | "concept" | "example" | "predict" | "try" | "task" | "incident" | "recap" | "deep-dive" | "design" | "history";
// The answer and explanation are not sent with the chapter; they come back once answered correctly.
export interface Predict { question: string; options: { text: string }[] }
export interface XpAward { kind: string; amount: number; label: string }
export interface PredictState { wrong: number[]; solved: boolean; answer: number | null; explain: string | null; xp_awarded?: XpAward[] }
export interface DesignQuestion { id: string; text: string }
export interface DesignCriterion { id: string; score: number; max: number; feedback: string }
export interface DesignQuestionResult { id: string; score: number; max: number; criteria: DesignCriterion[] }
export interface DesignResult { score: number; max: number; questions: DesignQuestionResult[]; xp_awarded?: XpAward[]; created_at: string }
export interface DesignAttempt { answers: Record<string, string>; result: DesignResult }
export interface Step { type: StepType; title: string | null; task: string | null; minutes: number | null; markdown: string; predict: Predict | null; questions?: DesignQuestion[]; file?: string | null; line?: number | null; end_line?: number | null }
export interface ChapterContent { id: string; title: string; markdown: string; steps: Step[]; locked_from?: number | null; total_steps?: number | null }

/** Pro and payments (owner, 9 December; backend app/billing.py). Money in paise, GST included in total_paise. */
export interface ProPlan { id: "pro_6m" | "pro_12m"; label: string; months: number; base_paise: number; gst_paise: number; total_paise: number }
export interface ProOrder { key_id: string; order_id: string; amount_paise: number; currency: string; plan: string; label: string; name: string; email?: string | null }
export interface ProPayment { plan: string; label: string; amount_paise: number; status: string; order_id: string; payment_id: string | null; created_at: string; paid_at: string | null; invoice_no?: string | null; refunded_at?: string | null }
export interface ProBuyer { name: string; state: string; gstin?: string | null; company?: string | null }
export interface ProInvoice { invoice_no: string; date: string; seller: { name: string; gstin: string; address: string; state: string }; buyer: { name: string; company?: string | null; gstin?: string | null; email?: string | null; state: string }; place_of_supply: string; lines: { sac: string; product: string; kind: string; qty: number; rate_paise: number; amount_paise: number }[]; taxable_paise: number; cgst_paise: number; sgst_paise: number; igst_paise: number; zero_rated?: boolean; total_paise: number; payment_id: string | null; order_id: string; refunded_at: string | null }
export interface BillingMe { pro: boolean; plan: string; pro_until: string | null; free_steps: number; payments: ProPayment[] }
/** Custom labs (owner, 9 December; backend app/custom_labs.py). */
export interface CustomLab { id: number; lab_id: string; status: "interview" | "queued" | "generating" | "testing" | "ready" | "failed"; progress: string; title: string; topic: string; language: string; error: string | null; created_at: string; followups: string[] }
export interface CustomLabsMine { pro: boolean; monthly: number; used: number; labs: CustomLab[]; languages: Record<string, string>; levels: Record<string, string>; goals: Record<string, string> }
export const customLabsApi = {
  mine: () => request<CustomLabsMine>("GET", "/api/custom-labs"),
  begin: (answers: Record<string, string | number>) => request<CustomLab>("POST", "/api/custom-labs", answers),
  build: (id: number, answers: string[]) => request<CustomLab>("POST", `/api/custom-labs/${id}/build`, { answers }),
};
/** Hackathons (owner, 9 December; backend app/hackathons.py). */
export interface HackathonRow { rank: number; name: string; team: boolean; members: number; points: number; minutes: number; solved: string[]; me: boolean }
export interface HackathonEvent { slug: string; title: string; description: string; state: "upcoming" | "live" | "ended"; starts_at: string; ends_at: string; team_max: number; entrants: number; problems: { chapter_id: string; title: string; tasks: number; link: string | null }[]; joined: boolean; team_name?: string | null; team_code?: string | null; standings: HackathonRow[] }
export interface HackathonBadge { slug: string; title: string; place: number | null; ended: string }
export const hackathonsApi = {
  list: () => request<HackathonEvent[]>("GET", "/api/hackathons"),
  get: (slug: string) => request<HackathonEvent>("GET", `/api/hackathons/${encodeURIComponent(slug)}`),
  join: (slug: string, body: { team_name?: string; team_code?: string }) => request<HackathonEvent>("POST", `/api/hackathons/${encodeURIComponent(slug)}/join`, body),
  badges: () => request<HackathonBadge[]>("GET", "/api/hackathons/badges/me"),
};
export const billingApi = {
  plans: () => request<ProPlan[]>("GET", "/api/billing/plans"),
  me: () => request<BillingMe>("GET", "/api/billing/me"),
  states: () => request<string[]>("GET", "/api/billing/states"),
  order: (plan: string, buyer: ProBuyer) => request<ProOrder>("POST", "/api/billing/order", { plan, buyer }),
  invoice: (orderId: string) => request<ProInvoice>("GET", `/api/billing/invoices/${encodeURIComponent(orderId)}`),
  verify: (body: { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string }) => request<BillingMe>("POST", "/api/billing/verify", body),
};
export interface ChapterProgress {
  current_step: number;
  step_count: number;
  hints: Record<string, string[]>;
  predicts: Record<string, PredictState>; // keyed by step index
  xp_earned: number;
  designs?: Record<string, DesignAttempt>; // keyed by step index: the last graded attempt
}
export interface TutorReply { reply: string; blocked: boolean; tokens_used_today: number }
export interface HintResponse { task: string; hints: string[]; hints_left: number; xp: number }
export type MachineStatus = "running" | "stopped" | "missing";

/** The lines a lesson step talks about, for Read mode (no machine needed). */
export interface StepCode {
  path: string | null;
  first_line: number;
  lines: string[];
  highlight: number[];
}
export interface ServiceStatus { name: string; status: "running" | "starting" | "stopped" | "missing" }
export interface WorkspaceStatus { status: MachineStatus; container?: string; services?: ServiceStatus[]; stopped_reason?: string }
export interface SetupResult { ran: boolean; setup_done: boolean; started_at: string | null }
/** version (files): changes with every write, so the editor notices what a command in the terminal changed. */
export interface FileNode { path: string; name: string; type: "file" | "dir"; children?: FileNode[]; version?: string }
export interface TaskResult { task: string; title: string; passed: boolean; message: string; expected?: string | null; actual?: string | null }
export interface Metric { name: string; value: number; target: number | null; better: "lower" | "higher" | null }
export interface CheckResponse {
  passed_count: number;
  total_count: number;
  results: TaskResult[];
  output: string;
  duration_ms: number;
  metrics?: Metric[];
  xp_awarded?: XpAward[];
  certificate?: CheckCertificate | null; // set when this check finished the lab (80% of its tasks)
}

// ---------- certificates (owner, 27 November) ----------

export interface Certificate {
  id: string;
  lab_id: string;
  lab_title: string;
  lab_subtitle: string;
  track: string;
  name: string;
  tasks_passed: number;
  tasks_total: number;
  chapters_total: number;
  skills: string[];
  issued_at: string;
  issuer: string;
  hidden: boolean;
  name_corrected: boolean;
  mine: boolean;
  badges?: string[]; // season badges, on the public certificate page
}
export interface LabCertificateStatus {
  eligible: boolean;
  tasks_passed: number;
  tasks_total: number;
  tasks_needed: number;
  certificate: Certificate | null;
  saved_name: string | null;
}
export interface CheckCertificate { id: string | null; needs_name: boolean }
/** What the server holds for a certificate id (the QR code's page). */
export interface Verification {
  id: string;
  status: "verified" | "private" | "unknown" | "sample";
  name: string | null;
  lab_id: string | null;
  lab_title: string | null;
  issued_at: string | null;
  tasks_passed: number | null;
  tasks_total: number | null;
  issuer: string;
  checked_at: string;
}

// ---------- engagement ----------

export interface Stats {
  xp_total: number;
  level: number;
  level_xp: number;
  next_level_xp: number;
  streak_current: number;
  streak_best: number;
  freeze_available: boolean;
  today_xp: number;
  streak_min_xp: number;
  timezone: string | null;
  goal: string | null;
  needs_onboarding: boolean;
}
export interface Profile { display_name: string | null; timezone: string | null; goal: string | null; placement_level: string | null }
export interface Drill { id: string; kind: "predict" | "bug" | "command"; track: string; question: string; options: string[] }
export interface DrillState {
  day: string;
  drill: Drill | null;
  wrong: number[];
  solved: boolean;
  answer: number | null;
  explain: string | null;
  xp: number;
  xp_awarded: XpAward[];
}
export type NodeState = "done" | "available" | "locked" | "coming_soon";
export interface SkillNode {
  id: string;
  title: string;
  requires: string[];
  chapters: { lab_id: string; chapter_id: string; title: string; done: boolean; lab_title?: string; number?: number }[];
  state: NodeState;
}
export interface SkillMap { track: string; title: string; nodes: SkillNode[] }
export interface CatalogLab extends LabInfo { id: string; title: string; chapter_count: number; parts?: string[] }
export interface TrackSummary { track: string; title: string; nodes: number; done: number }
export interface Onboarding { goals: { id: string; title: string; blurb: string }[]; placement: { question: string; options: string[] }[] }
export interface OnboardingResult {
  score: number;
  level: "beginner" | "intermediate" | "advanced";
  results: { correct: boolean; answer: number; explain: string }[];
  start: { lab_id: string; title: string };
  note: string | null;
}

// ---------- calls ----------

export const api = {
  authOptions: () => request<{ signup: boolean; providers?: string[] }>("GET", "/api/auth/options"),
  /** Google or GitHub sign-in: the one-time code from the callback, swapped once for a login (owner, 27 November). */
  oauthExchange: (code: string) => request<AuthResponse & { new: boolean }>("POST", "/api/auth/oauth/exchange", { code }),
  signup: (username: string, password: string) => request<AuthResponse>("POST", "/api/auth/signup", { username, password }),
  login: (username: string, password: string) => request<AuthResponse>("POST", "/api/auth/login", { username, password }),
  logout: () => request<{ ok: boolean }>("POST", "/api/auth/logout"),
  me: () => request<User>("GET", "/api/me"),

  labs: () => request<LabSummary[]>("GET", "/api/labs"),
  lab: (labId: string) => request<LabDetail>("GET", `/api/labs/${q(labId)}`),
  chapter: (labId: string, chapterId: string) => request<ChapterContent>("GET", `/api/labs/${q(labId)}/chapters/${q(chapterId)}`),
  chapterProgress: (labId: string, chapterId: string) =>
    request<ChapterProgress>("GET", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/progress`),
  saveStep: (labId: string, chapterId: string, step: number) =>
    request<ChapterProgress>("PUT", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/progress`, { current_step: step }),
  predict: (labId: string, chapterId: string, step: number, choice: number) =>
    request<PredictState>("POST", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/predict`, { step, choice }),
  /** The file a chapter is about, or (with step) the file that lesson step talks about. */
  chapterFocus: (labId: string, chapterId: string, ide: boolean, step?: number) =>
    request<{ path: string | null; line: number; end_line: number | null; older_files?: boolean }>("POST", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/focus`, step === undefined ? { ide } : { ide, step }, true),
  /** The chapter's starter files as they are today; the learner's own folder moves to before/, nothing is deleted. */
  freshChapter: (labId: string, chapterId: string) =>
    request<{ moved_to: string | null }>("POST", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/fresh`),
  stepCode: (labId: string, chapterId: string, step: number) =>
    request<StepCode>("GET", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/steps/${step}/code`),
  chapterSetup: (labId: string, chapterId: string) =>
    request<SetupResult>("POST", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/setup`, undefined, true),
  /** origin and login: the preview's own address and its one-minute sign-in link (empty: the app's address). */
  machineActive: (labId: string) => request<void>("POST", `/api/labs/${q(labId)}/active`),
  previewTicket: (labId: string) => request<{ ports: PreviewPort[]; origin?: string; login?: string }>("POST", `/api/labs/${q(labId)}/preview/ticket`, undefined, true),
  hint: (labId: string, chapterId: string, taskId: string) =>
    request<HintResponse>("POST", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/tasks/${q(taskId)}/hint`),
  next: (labId?: string) => request<NextStep>("GET", labId ? `/api/me/next?lab=${q(labId)}` : "/api/me/next"),
  /** started: VS Code did not run in the machine and was started by this call (a frame that was open must load anew). */
  openIde: (labId: string) => request<{ available: boolean; ready: boolean; url: string; login?: string; started?: boolean }>("POST", `/api/labs/${q(labId)}/ide`, undefined, true),
  aiConfig: () => request<{ completion: boolean }>("GET", "/api/ai/config"),
  complete: (labId: string, path: string, prefix: string, suffix: string) =>
    request<{ text: string }>("POST", `/api/labs/${q(labId)}/complete`, { path, prefix, suffix }),
  gradeDesign: (labId: string, chapterId: string, step: number, answers: Record<string, string>) =>
    request<DesignResult>("POST", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/design`, { step, answers }),
  tutor: (labId: string, chapterId: string, taskId: string, question: string) =>
    request<TutorReply>("POST", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/tasks/${q(taskId)}/tutor`, { question }),
  review: (labId: string, chapterId: string, taskId: string) =>
    request<TutorReply>("POST", `/api/labs/${q(labId)}/chapters/${q(chapterId)}/tasks/${q(taskId)}/review`),

  startWorkspace: (labId: string) => request<WorkspaceStatus>("POST", `/api/labs/${q(labId)}/workspace/start`, undefined, true),
  stopWorkspace: (labId: string) => request<WorkspaceStatus>("POST", `/api/labs/${q(labId)}/workspace/stop`),
  resetWorkspace: (labId: string) => request<WorkspaceStatus>("POST", `/api/labs/${q(labId)}/workspace/reset`),
  workspaceStatus: (labId: string) => request<WorkspaceStatus>("GET", `/api/labs/${q(labId)}/workspace/status`),

  tree: (labId: string) => request<FileNode[]>("GET", `/api/labs/${q(labId)}/files`),
  readFile: (labId: string, path: string) => request<{ path: string; content: string; version?: string | null }>("GET", `/api/labs/${q(labId)}/files/content?path=${q(path)}`),
  /** base: the version this text was made from; 409 when the file on disk is another one now. Without it the file is replaced. */
  /** base: the state of the file that the text was typed on (409 when it is another one now), so asking again is safe.
   * leaving: the page is being closed; this request goes on without it (at most 64 kB, the browser's limit). */
  writeFile: (labId: string, path: string, content: string, base?: string | null, leaving = false) =>
    request<{ saved: boolean; bytes: number; version?: string | null }>("PUT", `/api/labs/${q(labId)}/files/content`, { path, content, base }, !leaving, leaving),
  newEntry: (labId: string, path: string, type: "file" | "dir") => request<{ created: boolean }>("POST", `/api/labs/${q(labId)}/files/new`, { path, type }),
  rename: (labId: string, from: string, to: string) => request<{ renamed: boolean }>("POST", `/api/labs/${q(labId)}/files/rename`, { from, to }),
  deleteEntry: (labId: string, path: string) => request<{ deleted: boolean }>("DELETE", `/api/labs/${q(labId)}/files?path=${q(path)}`),

  catalog: () => request<CatalogLab[]>("GET", "/api/catalog"), // public, no login
  publicCourse: (labId: string) => request<LabDetail>("GET", `/api/courses/${q(labId)}`), // AI courses only, no login
  stats: () => request<Stats>("GET", "/api/me/stats"),
  /** One active minute on LabBox (components/ActiveTime.tsx). */
  active: () => request<{ counted: boolean }>("POST", "/api/me/active"),
  saveProfile: (p: Partial<Pick<Profile, "display_name" | "timezone" | "goal">>) => request<Profile>("PUT", "/api/me/profile", p),
  drillToday: () => request<DrillState>("GET", "/api/drill/today"),
  answerDrill: (choice: number) => request<DrillState>("POST", "/api/drill/today/answer", { choice }),
  tracks: () => request<TrackSummary[]>("GET", "/api/tracks"),
  skills: (track: string) => request<SkillMap>("GET", `/api/tracks/${q(track)}/skills`),
  onboarding: () => request<Onboarding>("GET", "/api/onboarding"),
  finishOnboarding: (goal: string, answers: number[]) => request<OnboardingResult>("POST", "/api/onboarding", { goal, answers }),
  skipOnboarding: () => request<Stats>("POST", "/api/onboarding/skip"),

  labCertificate: (labId: string) => request<LabCertificateStatus>("GET", `/api/labs/${q(labId)}/certificate`),
  claimCertificate: (labId: string, name?: string) => request<Certificate>("POST", `/api/labs/${q(labId)}/certificate`, { name: name ?? null }),
  certificates: () => request<Certificate[]>("GET", "/api/certificates"),
  certificate: (id: string) => request<Certificate>("GET", `/api/certificates/${q(id)}`),
  verifyCertificate: (id: string) => request<Verification>("GET", `/api/verify/${q(id)}`),
  changeCertificate: (id: string, body: { name?: string; hidden?: boolean }) => request<Certificate>("PATCH", `/api/certificates/${q(id)}`, body),
  check: (labId: string, chapterId: string) => request<CheckResponse>("POST", `/api/labs/${q(labId)}/check`, { chapter_id: chapterId }),

  slots: () => request<Slots>("GET", "/api/slots"),
  unlock: (labId: string) => request<Slots>("POST", `/api/labs/${q(labId)}/unlock`),
  swap: (labId: string) => request<Slots>("POST", `/api/labs/${q(labId)}/swap`),
};

// ---------- admin (Phase J) ----------

export type AdminWindow = "7d" | "30d" | "90d" | "all";
export interface FunnelStep { key: string; label: string; count: number; of_previous: number | null; of_first: number | null }
export interface AdminLabRow { id: string; title: string; learners: number; chapters_completed: number; pass_rate: number | null; most_confusing_task: string | null }
export interface AdminStep { index: number; title: string; type: string; stopped_here: number; avg_seconds: number | null; views: number }
export interface AdminChapter { id: string; title: string; started: number; completed: number; steps: AdminStep[] }
export interface AdminTask { id: string; title: string; chapter_id: string; attempted: number; passed: number; pass_rate: number | null; failed_checks_per_learner: number; hints_per_learner: number; hint_count: number; confusion: number }
export interface AdminLabReport { id: string; title: string; learners: number; chapters: AdminChapter[]; tasks: AdminTask[] }
export interface AdminLearner { id: number; username: string; joined: string; is_admin: boolean; labs: number; xp: number; checks: number; last_active: string | null; lab_limit?: number | null; plan?: "free" | "pro"; active_today?: number; active_week?: number; active_total?: number }
export interface SpendRow { name: string; requests: number; tokens: number; cost_usd: number }
export interface AdminSpend { days: { day: string; requests: number; tokens: number; cost_usd: number }[]; by_model: SpendRow[]; top_learners: SpendRow[] }
/** OpenAI credit and usage (owner, 9 December): GET /api/admin/ai-usage. Money in US dollars; days in India time. */
export interface AiCredit { added_usd: number | null; since: string | null; spent_since_usd: number; left_usd: number | null; days_left: number | null; out_of_credit_at?: string | null }
export interface AiFeatureRow { feature: string; today_usd: number; week_usd: number; month_usd: number; total_usd: number; calls_30d: number; users_30d: number }
export interface AiDayRow { day: string; total_usd: number; by_feature: Record<string, number>; users: number }
export interface AiTopRow { name: string; usd_30d: number; main_feature: string }
export interface AiUsage {
  now: string; credit: AiCredit;
  totals: { today_usd: number; week_usd: number; month_usd: number; last_7_days_usd: number; last_30_days_usd: number; total_usd: number };
  features: AiFeatureRow[]; days: AiDayRow[]; top_users: AiTopRow[]; top_labs: AiTopRow[];
  users: { accounts: number; pro: number; active_today: number; active_week: number; ai_today: number; ai_week: number };
  projection: { per_active_user_day_usd: number | null; users: number; day_usd: number | null; week_usd: number | null; worst_day_usd: number; worst_week_usd: number };
  fish_audio_30d_usd: number; notes: string[];
}
export interface AdminMachine { container: string; user_id: number; username: string; lab_id: string; lab_title: string; started_at: string | null; files_mb: number }
export interface LimitException { id: number; username: string; lab_limit: number }
/** The site's lab limit (null: every lab open) and the learners with their own. */
export interface LabAccessInfo { limit: number | null; exceptions: LimitException[] }
export interface AdminError { at: string; method: string; route: string; status: number; request_id: string; ms: number; error: string }

export const admin = {
  funnel: (w: AdminWindow) => request<FunnelStep[]>("GET", `/api/admin/funnel?window=${w}`),
  labs: () => request<AdminLabRow[]>("GET", "/api/admin/labs"),
  lab: (labId: string) => request<AdminLabReport>("GET", `/api/admin/labs/${q(labId)}`),
  learners: (query: string) => request<AdminLearner[]>("GET", `/api/admin/learners?q=${q(query)}`),
  spend: (days: number) => request<AdminSpend>("GET", `/api/admin/ai-spend?days=${days}`),
  aiUsage: () => request<AiUsage>("GET", "/api/admin/ai-usage"),
  setAiCredit: (usd: number, since: string) => request<AiUsage>("PUT", "/api/admin/ai-usage/credit", { usd, since }),
  machines: () => request<AdminMachine[]>("GET", "/api/admin/machines"),
  machineAction: (container: string, action: "stop" | "kill") => request<{ ok: boolean }>("POST", `/api/admin/machines/${q(container)}`, { action }),
  errors: () => request<AdminError[]>("GET", "/api/admin/errors"),
  labAccess: () => request<LabAccessInfo>("GET", "/api/admin/lab-access"),
  setLabAccess: (limit: number | null) => request<LabAccessInfo>("PUT", "/api/admin/lab-access", { limit }),
  setLearnerLimit: (userId: number, labLimit: number | null) =>
    request<{ lab_limit: number | null }>("PUT", `/api/admin/learners/${userId}/lab-limit`, { lab_limit: labLimit }),
};

/** The terminal's WebSocket address, with a fresh one-minute ticket (the login never goes in an address). */
export async function terminalUrl(labId: string): Promise<string> {
  const { ticket } = await request<{ ticket: string }>("POST", `/api/labs/${q(labId)}/terminal/ticket`);
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/terminal/${q(labId)}?ticket=${q(ticket)}`;
}

// ---------- leaderboards (owner, 6 December) ----------

export type BoardPeriod = "week" | "month" | "all";
export interface BoardRow { rank: number; name: string; me: boolean; xp: number; tasks: number; streak: number; labs: number;
  first_try: number; solved: number; accuracy: number; hours: number | null }
export interface Board { kind: string; period: string; starts: string | null; rows: BoardRow[]; me: BoardRow | null; total: number; min_solved: number | null }
export interface CourseBoards { lab_id: string; month: Board; fastest: Board }

export interface LeagueRow { rank: number; name: string; me: boolean; xp: number; zone: "up" | "down" | "stay" }
export interface MyLeague { tier: number; tier_name: string; tiers: string[]; week_start: string; ends_at: string; in_group: boolean;
  rank: number | null; group: LeagueRow[]; up: number; down: number; rival: { name: string; xp: number; gap: number } | null;
  last_week: "up" | "down" | "stay" | "season" | null; last_tier: number | null; season: string; season_ends: string | null;
  badges: { season: number; label: string; tier: number; tier_name: string }[] }
export interface FeedItem { kind: "chapter" | "lab" | "incident" | "league" | "streak"; text: string; at: string }

export interface TeamInfo { id: number; name: string; code: string; mine: boolean; members: { name: string; me: boolean; xp_week: number }[] }
export interface GroupRow { rank: number; name: string; score: number; active: number; mine: boolean }

export const teams = {
  me: () => request<TeamInfo | null>("GET", "/api/teams/me"),
  create: (name: string) => request<TeamInfo>("POST", "/api/teams", { name }),
  join: (code: string) => request<TeamInfo>("POST", "/api/teams/join", { code }),
  leave: () => request<{ ok: boolean }>("POST", "/api/teams/leave"),
  board: (period: BoardPeriod) => request<GroupRow[]>("GET", `/api/leaderboard/teams?period=${period}`),
  tracks: () => request<GroupRow[]>("GET", "/api/leaderboard/tracks"),
};

export interface ChallengeSolve { rank: number; name: string; me: boolean; seconds: number }
export interface ChallengeInfo { chapter_id: string; title: string; kind: "daily" | "weekly"; minutes: number | null; xp: number;
  solved: boolean; board: ChallengeSolve[]; my_solve: ChallengeSolve | null; solvers: number }
export interface ChallengesToday { daily: ChallengeInfo; weekly: ChallengeInfo; day: string; archive: ChallengeInfo[] }
export const challengesApi = { today: () => request<ChallengesToday>("GET", "/api/challenges") };

export interface QuizTopic { id: string; title: string; kind: "mixed" | "track" | "lab"; questions: number }
export interface QuizState { code: string; topic: string; public: boolean; host: boolean; phase: "waiting" | "question" | "reveal" | "done";
  starts_in: number | null; index: number; total: number; seconds_left: number; question_seconds?: number; question: { text: string; options: string[]; course: string } | null;
  my_choice: number | null; answer: number | null; explain: string; right_now: number;
  players: { nickname: string; score: number; me: boolean; right: number }[]; xp: number }

export const quizApi = {
  topics: () => request<QuizTopic[]>("GET", "/api/quiz/topics"),
  quick: (topic: string, nickname?: string) => request<{ code: string }>("POST", "/api/quiz/quick", { topic, nickname }),
  create: (topic: string, nickname?: string) => request<{ code: string }>("POST", "/api/quiz/rooms", { topic, nickname }),
  // To join, start or answer twice does nothing more, so a request that got lost is sent again.
  join: (code: string, nickname?: string) => request<{ code: string }>("POST", `/api/quiz/rooms/${q(code.trim())}/join`, { nickname }, true),
  start: (code: string) => request<{ code: string }>("POST", `/api/quiz/rooms/${q(code)}/start`, undefined, true),
  state: (code: string) => request<QuizState>("GET", `/api/quiz/rooms/${q(code)}`),
  answer: (code: string, index: number, choice: number) => request<{ ok: boolean }>("POST", `/api/quiz/rooms/${q(code)}/answer`, { index, choice }, true),
};

export const boards = {
  myLeague: () => request<MyLeague>("GET", "/api/league/me"),
  feed: () => request<FeedItem[]>("GET", "/api/activity/feed"),
  get: (kind: "overall" | "accuracy", period: BoardPeriod) => request<Board>("GET", `/api/leaderboard?kind=${kind}&period=${period}`),
  course: (labId: string) => request<CourseBoards>("GET", `/api/courses/${q(labId)}/leaderboard`),
  myChoice: () => request<{ show_name: boolean }>("GET", "/api/me/leaderboard"),
  setChoice: (show: boolean) => request<{ show_name: boolean }>("PUT", "/api/me/leaderboard", { show_name: show }),
};

// ---------- library (owner, 24 November): books, research papers, tech blogs ----------

export type LibraryKind = "book" | "paper" | "blog";
export type LibraryLevel = "" | "beginner" | "intermediate" | "advanced";
export interface LibraryItem {
  id: number; kind: LibraryKind; title: string; authors: string; year: number | null; url: string; note: string; topic: string;
  lab: string; practice: string; level: LibraryLevel; free: boolean; featured: boolean; image: string;
  position: number; updated_at: string;
}
export type LibraryItemIn = Omit<LibraryItem, "id" | "position" | "updated_at" | "image">;
/** A Library picture: stored with LabBox and served by it, never fetched from another site. */
export const libraryImage = (name: string) => `/api/library/images/${encodeURIComponent(name)}`;

export const library = {
  list: () => request<LibraryItem[]>("GET", "/api/library"),
  add: (item: LibraryItemIn) => request<LibraryItem>("POST", "/api/admin/library", item),
  change: (id: number, item: LibraryItemIn) => request<LibraryItem>("PUT", `/api/admin/library/${id}`, item),
  move: (id: number, direction: "up" | "down") => request<LibraryItem[]>("POST", `/api/admin/library/${id}/move`, { direction }),
  remove: (id: number) => request<{ ok: boolean }>("DELETE", `/api/admin/library/${id}`),
  setImage: (id: number, dataUrl: string) => request<LibraryItem>("PUT", `/api/admin/library/${id}/image`, { data: dataUrl }),
  removeImage: (id: number) => request<LibraryItem>("DELETE", `/api/admin/library/${id}/image`),
};

// ---------- Jarvis, the learner's realtime voice assistant (owner, 28 November) ----------
export interface JarvisStatus { enabled: boolean; plan: "free" | "pro"; kind: "pro" | "trial" | "locked"; reason: string; seconds_left: number; trial_used: boolean; mode: JarvisMode; note_seen: boolean; memories: number; voice_fx: string; engine: "fish" | "realtime" }
export type JarvisMode = "tap" | "first" | "off";
export interface JarvisCheer { show: boolean; kind: "" | "lab" | "chapter" | "first"; key: string; line: string; link_url: string | null; link_label: string; detail: string }
export interface JarvisSession { session_id: number; client_secret: string; expires_at: number; model: string; kind: "pro" | "trial"; max_seconds: number }
export interface JarvisNudge { nudge: boolean; reason: "" | "fails" | "hints" | "idle"; task_id: string | null; line: string; detail: string }
export interface JarvisWelcome { show: boolean; kind: "" | "new" | "back"; line: string; continue_url: string | null; continue_label: string; detail: string }
export interface JarvisBeat { stop: boolean; reason: string; kind: "" | "limit" | "budget" | "replaced"; seconds_left: number; cost_usd: number }
export interface JarvisAdmin {
  today_usd: number; month_usd: number; today_sessions: number; today_minutes: number; trials_today: number; pro_learners: number;
  cost_per_minute_usd: number | null; settings: Record<string, number>;
  recent: { id: number; username: string; kind: string; lab_id: string | null; started_at: string; seconds: number; cost_usd: number }[];
}
export const jarvisApi = {
  status: () => request<JarvisStatus>("GET", "/api/jarvis/status"),
  start: (labId?: string, chapterId?: string, step?: number, reason?: string) =>
    request<JarvisSession>("POST", "/api/jarvis/session", { lab_id: labId ?? null, chapter_id: chapterId ?? null, step: step ?? null, reason: reason || null }),
  nudge: (labId: string, chapterId: string, step: number, idle: number) =>
    request<JarvisNudge>("GET", `/api/jarvis/nudge?lab_id=${encodeURIComponent(labId)}&chapter_id=${encodeURIComponent(chapterId)}&step=${step}&idle=${Math.round(idle)}`),
  welcome: () => request<JarvisWelcome>("GET", "/api/jarvis/welcome"),
  cheer: (labId: string, chapterId: string) =>
    request<JarvisCheer>("GET", `/api/jarvis/cheer?lab_id=${encodeURIComponent(labId)}&chapter_id=${encodeURIComponent(chapterId)}`),
  settings: (s: { mode?: JarvisMode; note_seen?: boolean }) => request<JarvisStatus>("PUT", "/api/jarvis/settings", s),
  forget: () => request<{ forgotten: number }>("DELETE", "/api/jarvis/memory"),
  heartbeat: (id: number, body: { seconds: number; usage: unknown[]; call_id?: string | null; ended?: boolean; end_reason?: string; summary?: string | null }) =>
    request<JarvisBeat>("POST", `/api/jarvis/session/${id}/heartbeat`, body),
  tool: (id: number, name: string, step?: number) =>
    request<{ output: string }>("POST", `/api/jarvis/session/${id}/tool`, { name, step: step ?? null }),
  admin: () => request<JarvisAdmin>("GET", "/api/admin/jarvis"),
  adminSettings: (s: Record<string, number>) => request<JarvisAdmin>("PUT", "/api/admin/jarvis", s),
  setPlan: (userId: number, plan: "free" | "pro") => request<{ plan: string }>("PUT", `/api/admin/learners/${userId}/plan`, { plan }),
};

// ---------- Jarvis live (specs/jarvis.md: Fish Audio's voice, one WebSocket, app-level) ----------
export interface JarvisLiveUsage { voice_seconds: number; voice_limit_seconds: number; initiations: number; initiation_limit: number; resets_at: string }
export interface JarvisLivePrefs { address: string | null; timezone: string | null; proactive: boolean; memory: boolean; screen: boolean; chattiness: "quiet" | "normal" | "leading"; address_asked?: boolean }
export interface JarvisLiveStatus { availability: { available: boolean; reason: string; voice: boolean }; usage: JarvisLiveUsage; preferences: JarvisLivePrefs }
export interface JarvisLiveMemory { id: number; kind: string; text: string; updated_at: string }
export interface JarvisLiveTurn { role: string; text: string; interrupted: boolean; created_at: string }

export const jarvisLiveApi = {
  status: () => request<JarvisLiveStatus>("GET", "/api/jarvis/live/status"),
  ticket: () => request<{ ticket: string; path: string; expires_in: number }>("POST", "/api/jarvis/live/ticket"),
  // A visitor with no account, on the home page (owner, 1 December): two minutes a day.
  guest: () => request<{ available: boolean; reason: string; voice_limit_seconds: number }>("GET", "/api/jarvis/live/guest"),
  guestTicket: () => request<{ ticket: string; path: string; expires_in: number }>("POST", "/api/jarvis/live/guest-ticket"),
  usage: () => request<JarvisLiveUsage>("GET", "/api/jarvis/live/usage"),
  setPreferences: (p: Partial<JarvisLivePrefs> & { clear_address?: boolean }) => request<JarvisLivePrefs>("PUT", "/api/jarvis/live/preferences", p),
  memory: () => request<JarvisLiveMemory[]>("GET", "/api/jarvis/live/memory"),
  editMemory: (id: number, text: string) => request<JarvisLiveMemory>("PUT", `/api/jarvis/live/memory/${id}`, { text }),
  deleteMemory: (id: number) => request<{ deleted: number }>("DELETE", `/api/jarvis/live/memory/${id}`),
  deleteAllMemory: () => request<{ deleted: number }>("DELETE", "/api/jarvis/live/memory"),
  history: (limit = 60) => request<JarvisLiveTurn[]>("GET", `/api/jarvis/live/history?limit=${limit}`),
  clearHistory: () => request<{ deleted: number }>("DELETE", "/api/jarvis/live/history"),
};

// Feedback and support (owner, 1 December)
export interface ContactIn { kind: "feedback" | "support"; message: string; email?: string; topic?: string; page?: string }
export interface ContactMessage { id: number; kind: string; email: string; topic: string; message: string; page: string; status: "open" | "closed"; username: string | null; created_at: string }
export const contactApi = {
  send: (m: ContactIn) => request<{ ok: boolean; id: number }>("POST", "/api/contact", m),
  list: (status: "open" | "closed" | "all" = "open") => request<ContactMessage[]>("GET", `/api/admin/messages?status=${status}`),
  setStatus: (id: number, status: "open" | "closed") => request<{ ok: boolean }>("PUT", `/api/admin/messages/${id}`, { status }),
};
