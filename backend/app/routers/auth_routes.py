from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlmodel import Session

from .. import auth, billing, limits, metrics, shared
from ..config import get_settings
from ..db import get_session
from ..models import User, UserProfile

router = APIRouter(prefix="/api", tags=["auth"])


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=72)


class UserOut(BaseModel):
    id: int
    username: str
    is_admin: bool = False  # Phase J: shows the Admin link
    plan: str = "free"  # "free" or "pro" (owner, 28 November: Jarvis's voice is for Pro); an ended paid term reads "free"
    pro_until: datetime | None = None  # the end of a paid Pro term (app/billing.py); none for Pro with no end
    display_name: str | None = None  # shown in the profile panel instead of the username when set (owner, 30 November)


class TokenOut(BaseModel):
    token: str
    user: UserOut


def _token_out(user: User, request: Request | None = None, response: Response | None = None) -> TokenOut:
    """A new login. With the request and response, the browser also gets the HttpOnly login cookie (the page uses that;
    the token in the body stays for tests and scripts)."""
    assert user.id is not None
    out = TokenOut(token=auth.create_token(user), user=UserOut(id=user.id, username=user.username, is_admin=user.is_admin, plan="pro" if billing.is_pro(user) else "free", pro_until=user.pro_until))
    if request is not None and response is not None:
        auth.set_login(response, request, out.token)
    return out


class AuthOptions(BaseModel):
    signup: bool  # False on an invite-only site (ALLOW_SIGNUP=false): the login page says so
    providers: list[str] = []  # "google", "github": the sign-in buttons to show (only those whose keys are set)
    password: bool = False  # username and password sign-in (PASSWORD_LOGIN; only for automatic tests)


@router.get("/auth/options", response_model=AuthOptions)
def auth_options() -> AuthOptions:
    from .. import oauth

    s = get_settings()
    return AuthOptions(signup=s.ALLOW_SIGNUP, providers=list(oauth.configured()), password=s.PASSWORD_LOGIN)


PASSWORD_OFF = "Sign in with Google or GitHub."


@router.post("/auth/signup", response_model=TokenOut)
def signup(body: Credentials, request: Request, response: Response, session: Session = Depends(get_session)) -> TokenOut:
    auth.check_same_site(request)  # another site must not sign this browser in or up
    s = get_settings()
    if not s.PASSWORD_LOGIN:
        raise HTTPException(403, PASSWORD_OFF)
    if not s.ALLOW_SIGNUP:
        raise HTTPException(403, "Sign up is disabled")
    key = f"signup:ip:{limits.client_ip(request)}"
    limits.too_many(key, s.SIGNUPS_PER_IP_HOUR, 3600, "Too many new accounts from your network. Try again in an hour.")
    out = _token_out(auth.create_user(session, body.username, body.password), request, response)
    shared.hit(key, 3600)  # only accounts that were really made count
    metrics.count("labbox_signups_total")
    return out


@router.post("/auth/login", response_model=TokenOut)
def login(body: Credentials, request: Request, response: Response, session: Session = Depends(get_session)) -> TokenOut:
    auth.check_same_site(request)  # another site must not sign this browser in or up
    s = get_settings()
    if not s.PASSWORD_LOGIN:
        raise HTTPException(403, PASSWORD_OFF)
    by_ip, by_name = f"loginfail:ip:{limits.client_ip(request)}", f"loginfail:user:{body.username.lower()}"
    wait = "Too many wrong passwords. Wait a minute and try again."
    limits.too_many(by_ip, s.LOGIN_FAILS_PER_IP_MINUTE, 60, wait)
    limits.too_many(by_name, s.LOGIN_FAILS_PER_USER_MINUTE, 60, wait)
    try:
        user = auth.authenticate(session, body.username, body.password)
    except HTTPException:
        shared.hit(by_ip)  # only failed attempts count: a learner logging in often is never slowed down
        shared.hit(by_name)
        metrics.count("labbox_logins_total", result="wrong")
        raise
    metrics.count("labbox_logins_total", result="ok")
    return _token_out(user, request, response)


@router.post("/auth/session", response_model=dict)
def session_cookie(request: Request, response: Response, user: User = Depends(auth.get_current_user)) -> dict:
    """Move a login the page kept in browser storage (before 5 December) into the HttpOnly cookie, once. Only the
    Authorization header is taken here: the page then forgets its copy."""
    header = request.headers.get("authorization", "")
    if header[:7].lower() != "bearer ":
        raise HTTPException(400, "Send the old login in the Authorization header")
    auth.set_login(response, request, header[7:].strip())
    return {"ok": True}


@router.post("/auth/logout", response_model=dict)
def logout(request: Request, response: Response) -> dict:
    """Sign this browser out: both cookies go. Needs no valid login (an expired one must still be clearable), and
    it only ever removes cookies, so it needs no CSRF token; other sites still may not sign anyone out."""
    auth.check_same_site(request)
    auth.clear_login(response, request)
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(auth.get_current_user), session: Session = Depends(get_session)) -> UserOut:
    assert user.id is not None
    profile = session.get(UserProfile, user.id)
    return UserOut(id=user.id, username=user.username, is_admin=user.is_admin, plan="pro" if billing.is_pro(user) else "free", pro_until=user.pro_until,
                   display_name=(profile.display_name or None) if profile else None)
