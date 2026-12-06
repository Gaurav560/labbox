/* The dashboard's league card and activity ticker (owner, 6 December; leaderboard release 2). Same file on both
   designs. The card: your league, your place this week and your rival; the ticker: recent milestones of learners who
   chose to show their name, moving slowly (still for those who ask for less motion); hidden when there is nothing. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { boards, type FeedItem, type MyLeague } from "../api";
import { timeLeft } from "../pages/LeaderboardPage";

export function LeagueCard() {
  const [league, setLeague] = useState<MyLeague | null>(null);
  useEffect(() => { boards.myLeague().then(setLeague).catch(() => setLeague(null)); }, []);
  if (!league) return null;
  const rival = league.rival;
  return (
    <Link className="lg-card" to="/leaderboard?tab=league" aria-label={`${league.tier_name} league: open your league`}>
      <span className="lg-card-tier">{league.tier_name}</span>
      <span className="lg-card-text">
        {league.in_group
          ? <>#{league.rank} of {league.group.length} this week{rival ? <> · {rival.gap > 0 ? `${rival.gap} XP behind` : rival.gap < 0 ? `${-rival.gap} XP ahead of` : "level with"} your rival{rival.name !== "A learner" ? ` ${rival.name}` : ""}</> : null}</>
          : "Earn XP this week to join your league's group"}
      </span>
      <span className="lg-card-time muted small-text">ends in {timeLeft(league.ends_at)} →</span>
    </Link>
  );
}

export function Ticker() {
  const [items, setItems] = useState<FeedItem[]>([]);
  useEffect(() => {
    const load = () => boards.feed().then(setItems).catch(() => {});
    load();
    const t = window.setInterval(() => { if (document.visibilityState === "visible") load(); }, 60_000);
    return () => window.clearInterval(t);
  }, []);
  if (items.length === 0) return null;
  const line = items.map((i) => <span key={i.at + i.text} className={`tk-item tk-${i.kind}`}>{i.text}</span>);
  return (
    <div className="tk" aria-label="What learners just did" role="region">
      <div className="tk-track" style={{ animationDuration: `${Math.max(20, items.length * 6)}s` }}>
        {line}
        <span aria-hidden="true" className="tk-copy">{line}</span>
      </div>
    </div>
  );
}
