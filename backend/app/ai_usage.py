"""OpenAI credit and usage, for the admin page (owner, 9 December: "make a dashboard entirely for open ai credit usage on
admin: where it is used, for which feature how much, daily, weekly, entirely, and no of users current").

Everything here is read from what LabBox already records; nothing new is stored per call:
- llm_request: every call through the gateway (AI labs, the tutor, the design grader, editor completion). Only rows whose
  model starts with "openai/" count (fake and Ollama cost nothing).
- jarvis_turn: each turn of a live Jarvis conversation (OpenAI speech recognition and text, plus Fish Audio's voice). The
  Fish Audio part (tts_bytes at FISH_PRICE_PER_MILLION_BYTES) is not OpenAI money and is reported on its own.
- jarvis_session without turns: conversations on the older realtime engine, all OpenAI.

The credit the owner added is a site setting ("openai_credit": {"usd": 100, "since": "2026-12-09"}): what is left is that
minus the OpenAI spend recorded since that day. Spend outside LabBox with the same key (cover pictures made by the
authoring tools, other projects) is not in these tables, so the real balance on platform.openai.com can be a little lower.
Days, weeks (from Monday) and months are India time, like the rest of the site."""
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlmodel import Session, col, func, select

from . import ai_resting, jarvis
from .config import get_settings
from .jarvis_live.usage import GUEST_PREFIX
from .llm_gateway import PRICES
from .models import JarvisSession, JarvisTurn, LearnerActivity, LlmRequest, SiteSetting, User, utcnow

IST = ZoneInfo("Asia/Kolkata")
CREDIT_KEY = "openai_credit"
PLANNING_USERS = 100  # the launch size the owner plans for (9 December)

# Feature names, in the order the page shows them.
FEATURES = [
    "AI labs: chat", "AI labs: embeddings", "Tutor", "Design grader", "Editor completion", "Custom labs",
    "Jarvis: learners", "Jarvis: free trial", "Jarvis: home page visitors",
]


def feature_of_request(endpoint: str, alias: str) -> str:
    if endpoint == "tutor":
        return "Tutor"
    if endpoint == "review":
        return "Design grader"
    if endpoint == "custom_lab":
        return "Custom labs"
    if alias == "lab-code":
        return "Editor completion"
    if endpoint == "embeddings":
        return "AI labs: embeddings"
    return "AI labs: chat"


def feature_of_jarvis(username: str, kind: str) -> str:
    if username.startswith(GUEST_PREFIX):
        return "Jarvis: home page visitors"
    return "Jarvis: free trial" if kind == "trial" else "Jarvis: learners"


def ist_day(at: datetime) -> date:
    """A stored time (UTC, naive or aware) as its day in India."""
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    return at.astimezone(IST).date()


class Credit(BaseModel):
    added_usd: float | None  # None: the owner has not entered a top-up yet
    since: date | None
    spent_since_usd: float
    left_usd: float | None
    days_left: float | None  # at the last 7 days' average; None when nothing was spent
    out_of_credit_at: datetime | None = None  # when OpenAI last refused for want of credit or a key (ai_resting.py)


class FeatureRow(BaseModel):
    feature: str
    today_usd: float
    week_usd: float
    month_usd: float
    total_usd: float
    calls_30d: int  # requests, or Jarvis turns
    users_30d: int


class DayRow(BaseModel):
    day: date
    total_usd: float
    by_feature: dict[str, float]
    users: int  # distinct accounts that used OpenAI that day


class TopRow(BaseModel):
    name: str
    usd_30d: float
    main_feature: str


class Users(BaseModel):
    accounts: int
    pro: int
    active_today: int
    active_week: int
    ai_today: int
    ai_week: int


class Projection(BaseModel):
    per_active_user_day_usd: float | None  # the last 7 days' OpenAI spend per active learner-day
    users: int
    day_usd: float | None
    week_usd: float | None
    worst_day_usd: float  # every one of `users` at every daily limit (Jarvis capped by its site-wide budget)
    worst_week_usd: float


class Totals(BaseModel):
    today_usd: float
    week_usd: float
    month_usd: float
    last_7_days_usd: float
    last_30_days_usd: float
    total_usd: float


class Report(BaseModel):
    now: datetime
    credit: Credit
    totals: Totals
    features: list[FeatureRow]
    days: list[DayRow]
    top_users: list[TopRow]
    top_labs: list[TopRow]
    users: Users
    projection: Projection
    fish_audio_30d_usd: float  # Jarvis's voice, billed by Fish Audio, not OpenAI
    notes: list[str]


class _Use(BaseModel):
    day: date
    feature: str
    user_id: int
    lab_id: str | None
    usd: float


def _uses(session: Session) -> tuple[list[_Use], float]:
    """Every OpenAI cost LabBox recorded, oldest first, and Fish Audio's share of the last 30 days."""
    s = get_settings()
    uses: list[_Use] = []
    rows = session.exec(select(LlmRequest.created_at, LlmRequest.endpoint, LlmRequest.alias, LlmRequest.user_id,
                               LlmRequest.lab_id, LlmRequest.cost_usd)
                        .where(col(LlmRequest.model).startswith("openai/"))).all()
    for at, endpoint, alias, user_id, lab_id, usd in rows:
        uses.append(_Use(day=ist_day(at), feature=feature_of_request(endpoint, alias), user_id=user_id, lab_id=lab_id, usd=usd or 0.0))

    sessions = {js.id: js for js in session.exec(select(JarvisSession)).all()}
    names = dict(session.exec(select(User.id, User.username).where(
        col(User.id).in_({js.user_id for js in sessions.values()} or {0}))).all())
    fish_30d, since_30 = 0.0, ist_day(utcnow()) - timedelta(days=29)
    with_turns: set[int] = set()
    for t in session.exec(select(JarvisTurn)).all():
        with_turns.add(t.session_id)
        fish = t.tts_bytes / 1_000_000 * s.FISH_PRICE_PER_MILLION_BYTES
        js = sessions.get(t.session_id)
        day = ist_day(t.created_at)
        if day >= since_30:
            fish_30d += fish
        uses.append(_Use(day=day, feature=feature_of_jarvis(names.get(t.user_id, ""), js.kind if js else "pro"),
                         user_id=t.user_id, lab_id=js.lab_id if js else None, usd=max(0.0, (t.cost_usd or 0.0) - fish)))
    for js in sessions.values():
        if js.id not in with_turns and js.cost_usd:
            uses.append(_Use(day=ist_day(js.started_at), feature=feature_of_jarvis(names.get(js.user_id, ""), js.kind),
                             user_id=js.user_id, lab_id=js.lab_id, usd=js.cost_usd))
    uses.sort(key=lambda u: u.day)
    return uses, fish_30d


def get_credit(session: Session) -> tuple[float | None, date | None]:
    row = session.get(SiteSetting, CREDIT_KEY)
    if row is None:
        return None, None
    try:
        v = json.loads(row.value)
        return float(v["usd"]), date.fromisoformat(v["since"])
    except (ValueError, KeyError, TypeError):
        return None, None


def set_credit(session: Session, usd: float, since: date) -> None:
    row = session.get(SiteSetting, CREDIT_KEY) or SiteSetting(key=CREDIT_KEY)
    row.value = json.dumps({"usd": round(usd, 2), "since": since.isoformat()})
    row.updated_at = utcnow()
    session.add(row)
    session.commit()


def _worst_day(session: Session, users: int) -> float:
    """Every learner at every daily limit: the gateway's tokens (lab-chat's model, most of it prompt) and embeddings, plus
    Jarvis at his site-wide daily budget (one budget for everyone, so it does not grow with users)."""
    s = get_settings()
    price_in, price_out = PRICES.get("/".join(s.llm_models.get("lab-chat", ("", ""))), (0.0, 0.0))
    chat = s.LLM_DAILY_TOKENS * (0.8 * price_in + 0.2 * price_out) / 1_000_000
    embed = s.LLM_EMBED_DAILY_TOKENS * 0.02 / 1_000_000  # text-embedding-3-small
    return round(users * (chat + embed) + jarvis.setting(session, "jarvis_daily_usd"), 2)


def report(session: Session, now: datetime | None = None) -> Report:
    now = now or utcnow()
    today = ist_day(now)
    week = today - timedelta(days=today.weekday())
    month = today.replace(day=1)
    uses, fish_30d = _uses(session)

    def total(since: date | None = None) -> float:
        return round(sum(u.usd for u in uses if since is None or u.day >= since), 4)

    added, credit_since = get_credit(session)
    spent_since = total(credit_since) if credit_since else 0.0
    last7 = total(today - timedelta(days=6))
    per_day = last7 / 7
    left = round(added - spent_since, 2) if added is not None else None
    credit = Credit(added_usd=added, since=credit_since, spent_since_usd=round(spent_since, 4), left_usd=left,
                    days_left=round(left / per_day, 1) if left is not None and per_day > 0 else None,
                    out_of_credit_at=ai_resting.last(session))

    d30 = today - timedelta(days=29)
    features = []
    for f in FEATURES:
        mine = [u for u in uses if u.feature == f]
        recent = [u for u in mine if u.day >= d30]
        features.append(FeatureRow(
            feature=f, today_usd=round(sum(u.usd for u in mine if u.day == today), 4),
            week_usd=round(sum(u.usd for u in mine if u.day >= week), 4),
            month_usd=round(sum(u.usd for u in mine if u.day >= month), 4),
            total_usd=round(sum(u.usd for u in mine), 4), calls_30d=len(recent), users_30d=len({u.user_id for u in recent})))

    days = []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        mine = [u for u in uses if u.day == d]
        by: defaultdict[str, float] = defaultdict(float)
        for u in mine:
            by[u.feature] += u.usd
        days.append(DayRow(day=d, total_usd=round(sum(by.values()), 4), by_feature={k: round(v, 4) for k, v in by.items()},
                           users=len({u.user_id for u in mine})))

    def top(key, label) -> list[TopRow]:
        cost: defaultdict[object, float] = defaultdict(float)
        feat: defaultdict[object, defaultdict[str, float]] = defaultdict(lambda: defaultdict(float))
        for u in uses:
            k = key(u)
            if u.day >= d30 and k is not None:
                cost[k] += u.usd
                feat[k][u.feature] += u.usd
        best = sorted(cost.items(), key=lambda kv: -kv[1])[:10]
        return [TopRow(name=label(k), usd_30d=round(v, 4), main_feature=max(feat[k].items(), key=lambda kv: kv[1])[0])
                for k, v in best if v > 0]

    user_names = dict(session.exec(select(User.id, User.username).where(
        col(User.id).in_({u.user_id for u in uses if u.day >= d30} or {0}))).all())
    top_users = top(lambda u: u.user_id, lambda k: user_names.get(k, f"#{k}"))
    top_labs = top(lambda u: u.lab_id or None, lambda k: str(k))

    def active(since: date) -> int:
        return int(session.exec(select(func.count(func.distinct(LearnerActivity.user_id))).where(LearnerActivity.day >= since)).one())

    users = Users(
        accounts=int(session.exec(select(func.count()).select_from(User).where(~col(User.username).startswith(GUEST_PREFIX))).one()),
        pro=int(session.exec(select(func.count()).select_from(User).where(User.plan == "pro")).one()),
        active_today=active(today), active_week=active(week),
        ai_today=len({u.user_id for u in uses if u.day == today}), ai_week=len({u.user_id for u in uses if u.day >= week}))

    learner_days = int(session.exec(select(func.count()).select_from(LearnerActivity)
                                    .where(LearnerActivity.day >= today - timedelta(days=6))).one())
    per_user = round(last7 / learner_days, 5) if learner_days else None
    projection = Projection(per_active_user_day_usd=per_user, users=PLANNING_USERS,
                            day_usd=round(per_user * PLANNING_USERS, 2) if per_user is not None else None,
                            week_usd=round(per_user * PLANNING_USERS * 7, 2) if per_user is not None else None,
                            worst_day_usd=_worst_day(session, PLANNING_USERS),
                            worst_week_usd=round(_worst_day(session, PLANNING_USERS) * 7, 2))

    return Report(
        now=now, credit=credit,
        totals=Totals(today_usd=total(today), week_usd=total(week), month_usd=total(month), last_7_days_usd=last7,
                      last_30_days_usd=total(d30), total_usd=total()),
        features=features, days=days, top_users=top_users, top_labs=top_labs, users=users, projection=projection,
        fish_audio_30d_usd=round(fish_30d, 4),
        notes=[
            "Counted: every OpenAI call LabBox makes (labs, tutor, design grader, editor completion, Jarvis). "
            "Not counted: pictures made by the authoring tools, and anything else using the same key.",
            "Active means the learner had LabBox open and moved, typed or scrolled that day (India time).",
            f"Worst case: {PLANNING_USERS} learners each at every daily limit; Jarvis stops at its site-wide daily budget "
            f"(${jarvis.setting(session, 'jarvis_daily_usd'):.2f}).",
        ])
