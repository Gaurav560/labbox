import type { CSSProperties, ReactNode } from "react";

/*
 * What is coming to LabBox (owner, 29 November): shown on the home page, the /coming-soon page and the dashboard.
 * Display only; the owner decides when each one is built. One copy here so the three places never disagree.
 */
/** Shown on the site, or hidden everywhere (owner, 30 November: "remove the coming soon from prod"); the cards stay
 * here for when it comes back. */
export const SHOW_UPCOMING = false;

export type Upcoming = { id: string; title: string; blurb: string; more: string; ink: string; icon: ReactNode };

const svg = (children: ReactNode) => (
  <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
);

export const UPCOMING: Upcoming[] = [
  {
    id: "reels", title: "Interview reels for every lab", ink: "#e5534b",
    blurb: "A collection of short videos for each lab: real interview questions and production scenarios, answered in a minute or two.",
    more: "Each lab gets its own collection: the questions interviewers really ask about that technology, and the production situations behind them (a slow query at month end, a pod that will not start, a model that makes up an answer), each answered in a short video you can watch between tasks.",
    icon: svg(<><rect x="6" y="2.5" width="12" height="19" rx="2.5" /><path d="M10.5 9.5v5l4-2.5z" /></>),
  },
  {
    id: "custom-labs", title: "Labs made for you", ink: "#4493f8",
    blurb: "Tell us your goal, your stack and your level, and get a lab built around your own kind of project.",
    more: "Preparing for a role that uses Kafka and Go? Moving a team to Spring AI? Describe the goal, the tools and how much you already know, and LabBox builds a personal lab for it: chapters, tasks and checks on a real machine, like every other lab.",
    icon: svg(<><path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0" /><circle cx="16" cy="6" r="2" /><circle cx="10" cy="12" r="2" /><circle cx="18" cy="18" r="2" /></>),
  },
  {
    id: "leaderboard", title: "Live leaderboard", ink: "#d29922",
    blurb: "See who is learning most this week: tasks passed, streaks and labs finished. Your name shows only if you choose.",
    more: "A board that updates as people learn: the most active learners this week, by tasks passed, streak days and labs finished. It is opt-in: you decide whether your name appears, and you can leave at any time.",
    icon: svg(<><path d="M3 21h18" /><rect x="9" y="7" width="6" height="14" /><rect x="3" y="12" width="6" height="9" /><rect x="15" y="15" width="6" height="6" /><path d="M12 2.5l.9 1.8 2 .3-1.45 1.4.35 2-1.8-.95-1.8.95.35-2L9.1 4.6l2-.3z" /></>),
  },
  {
    id: "hackathons", title: "AI hackathons", ink: "#a371f7",
    blurb: "Weekend builds on real models: one brief, a lab machine for every team, and prizes for the best builds.",
    more: "A brief goes out on Friday evening: build an agent, a RAG search, an eval for a real problem. Every team gets a lab machine with models through the LabBox gateway, and on Sunday the best builds are shown and win prizes.",
    icon: svg(<><path d="M8 3h8v5a4 4 0 0 1-8 0z" /><path d="M8 5H5a3 3 0 0 0 3 4M16 5h3a3 3 0 0 1-3 4" /><path d="M12 12v4M8.5 21h7M10 16h4l.5 5h-5z" /></>),
  },
  {
    id: "quiz-battles", title: "Live quiz battles", ink: "#3fb950",
    blurb: "Real-time quizzes against other learners: the same question at the same moment, points for right and fast.",
    more: "Join a room, and everyone gets the same question at the same moment: SQL, Python, system design, AI. Right answers score, fast right answers score more, and the board updates after every question.",
    icon: svg(<><circle cx="12" cy="13.5" r="7.5" /><path d="M12 9.5v4l2.5 2M10 2.5h4M12 2.5V6M18.5 6.5l1.5-1.5" /></>),
  },
  {
    id: "open-models", title: "Open models, your own API key", ink: "#39c5cf",
    blurb: "Open-source models running on LabBox's own servers, with an API key you can use in your own projects.",
    more: "Open-source models hosted on LabBox's own servers, reachable with your own API key: use them in your projects after a lab, for your side project or your portfolio, without signing up with a paid model provider.",
    icon: svg(<><circle cx="8" cy="15" r="4.5" /><path d="M11.2 11.8L20 3M16.5 6.5l2.5 2.5M14 9l2 2" /></>),
  },
];

/** The six cards. `detailed` (the /coming-soon page) shows the longer text. */
export function UpcomingCards({ detailed = false }: { detailed?: boolean }) {
  return (
    <ul className={`soon-cards ${detailed ? "is-detailed" : ""}`} aria-label="Coming soon">
      {UPCOMING.map((u) => (
        <li key={u.id} id={detailed ? `soon-${u.id}` : undefined} className="soon-card" style={{ "--ink": u.ink } as CSSProperties}>
          <span className="soon-icon">{u.icon}</span>
          <span className="soon-chip">Coming soon</span>
          <h3>{u.title}</h3>
          <p>{detailed ? u.more : u.blurb}</p>
        </li>
      ))}
    </ul>
  );
}
