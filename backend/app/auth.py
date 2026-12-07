import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from jwt import PyJWTError as JWTError
from passlib.context import CryptContext
from sqlmodel import Session, select

from .config import get_settings
from .db import get_session
from .models import User

ALGORITHM = "HS256"
_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return _pwd.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _pwd.verify(password, password_hash)


def create_token(user: User) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user.id), "exp": expire}, settings.JWT_SECRET, algorithm=ALGORITHM)


def create_scoped_token(user: User, scope: str, minutes: int) -> str:
    """A short-lived token for one purpose only (e.g. the preview cookie). Never valid as a login."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({"sub": str(user.id), "scope": scope, "exp": expire}, get_settings().JWT_SECRET, algorithm=ALGORITHM)


def user_from_token(token: str, session: Session, scope: str | None = None) -> User | None:
    """Return the user for a valid token, else None. Used by HTTP and WebSocket auth.

    A login token has no scope; a scoped token is only accepted where that exact scope is asked for.
    """
    try:
        payload = jwt.decode(token, get_settings().JWT_SECRET, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError, TypeError):
        return None
    if payload.get("scope") != scope:
        return None
    return session.get(User, user_id)


# The login lives in an HttpOnly cookie (owner, 5 December), so no script on the page can read it. On HTTPS the cookies
# carry the __Host- prefix: the browser then accepts them only from this exact address (never a subdomain such as the
# IDE's) and never for a wider domain. The Authorization header keeps working for tests, scripts and old pages.
SESSION_COOKIE = "labbox_session"
CSRF_COOKIE = "labbox_csrf"
CSRF_HEADER = "x-csrf-token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def is_https(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    return proto.split(",")[0].strip() == "https"


def cookie_name(base: str, request: Request) -> str:
    return f"__Host-{base}" if is_https(request) else base


def csrf_for(token: str) -> str:
    """The CSRF value for one login: signed by the server, so a cookie planted by another address cannot match it."""
    key = get_settings().JWT_SECRET.encode()
    return hmac.new(key, f"csrf:{token}".encode(), hashlib.sha256).hexdigest()[:40]


def set_login(response: Response, request: Request, token: str) -> None:
    """Sign this browser in: the HttpOnly login cookie, and the readable CSRF cookie the page copies into a header."""
    secure, age = is_https(request), get_settings().JWT_EXPIRE_MINUTES * 60
    response.set_cookie(cookie_name(SESSION_COOKIE, request), token, max_age=age, httponly=True, secure=secure,
                        samesite="lax", path="/")
    response.set_cookie(cookie_name(CSRF_COOKIE, request), csrf_for(token), max_age=age, httponly=False,
                        secure=secure, samesite="lax", path="/")


def clear_login(response: Response, request: Request) -> None:
    """Both cookies go; on HTTPS the plain names too, in case another address planted them."""
    secure = is_https(request)
    for base in (SESSION_COOKIE, CSRF_COOKIE):
        names = {cookie_name(base, request), base}
        for name in names:
            response.delete_cookie(name, path="/", secure=secure, httponly=base == SESSION_COOKIE, samesite="lax")


def cookie_token(request: Request) -> str | None:
    """The login cookie under this scheme's name only: on HTTPS just __Host-labbox_session, which no other address can
    set (a plain labbox_session there could have been planted by a subdomain; security review, 5 December)."""
    return request.cookies.get(cookie_name(SESSION_COOKIE, request))


def site_origins(request: Request) -> set[str]:
    """The addresses our own pages are served from: the one this request came to, PUBLIC_URL and CORS_ORIGINS."""
    s = get_settings()
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc).split(",")[0].strip()
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme).split(",")[0].strip()
    proto = {"ws": "http", "wss": "https"}.get(proto, proto)  # a WebSocket's own scheme; its page's Origin is http(s)
    out = {f"{proto}://{host}", *s.cors_origins}
    if s.PUBLIC_URL:
        out.add(s.PUBLIC_URL.rstrip("/"))
    return out


def check_same_site(request: Request) -> None:
    """A request that signs in by cookie must come from our own pages: the Origin header (sent by browsers on every
    change and every WebSocket) must be one of ours."""
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in site_origins(request):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This request did not come from a LabBox page")


def request_token(request: Request) -> str | None:
    """The login token of this request: the Authorization header, else the login cookie. A cookie login that changes
    something must come from our own pages and carry the CSRF header (403 otherwise)."""
    header = request.headers.get("authorization", "")
    if header[:7].lower() == "bearer " and header[7:].strip():
        return header[7:].strip()
    token = cookie_token(request)
    if token and request.method not in SAFE_METHODS:
        check_same_site(request)
        sent = request.headers.get(CSRF_HEADER, "")
        if not hmac.compare_digest(sent.encode(), csrf_for(token).encode()):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Missing or wrong CSRF token: reload the page and try again")
    return token


def optional_user(request: Request, session: Session = Depends(get_session)) -> User | None:
    """The signed-in user, or None for a visitor (public pages that show more to their owner)."""
    token = request_token(request)
    return user_from_token(token, session) if token else None


def get_current_user(request: Request, session: Session = Depends(get_session)) -> User:
    token = request_token(request)
    user = user_from_token(token, session) if token else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Not authenticated", headers={"WWW-Authenticate": "Bearer"}
        )
    return user


def create_user(session: Session, username: str, password: str) -> User:
    if session.exec(select(User).where(User.username == username)).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken")
    from .plans import new_account_plan

    user = User(username=username, password_hash=hash_password(password), plan=new_account_plan(session))
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def authenticate(session: Session, username: str, password: str) -> User:
    user = session.exec(select(User).where(User.username == username)).first()
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password")
    return user
