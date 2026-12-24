"""Signing in: chapters 16 and 17, moved into a module of their own. It gives main.py a router and CurrentUser."""
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from pydantic import BaseModel

from settings import settings

ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 30

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("not-a-real-password")

STAFF = {
    "meera": {"username": "meera", "full_name": "Meera Joshi", "role": "clerk",
              "hashed_password": password_hash.hash("riverside-umbrella-42")},
    "arjun": {"username": "arjun", "full_name": "Arjun Rao", "role": "supervisor",
              "hashed_password": password_hash.hash("airport-keys-77")},
}


class Token(BaseModel):
    access_token: str
    token_type: str


def authenticate(username: str, password: str) -> dict | None:
    user = STAFF.get(username)
    if user is None:
        password_hash.verify(password, DUMMY_HASH)
        return None
    if not password_hash.verify(password, user["hashed_password"]):
        return None
    return user


def create_access_token(username: str) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=ACCESS_TOKEN_MINUTES)
    return jwt.encode({"sub": username, "exp": expires}, settings.secret_key, algorithm=ALGORITHM)


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> dict:
    not_signed_in = HTTPException(
        status_code=401, detail="Could not check who you are", headers={"WWW-Authenticate": "Bearer"}
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except InvalidTokenError:
        raise not_signed_in
    user = STAFF.get(payload.get("sub"))
    if user is None:
        raise not_signed_in
    return user


CurrentUser = Annotated[dict, Depends(get_current_user)]

router = APIRouter()


@router.post("/token")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> Token:
    user = authenticate(form.username, form.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Wrong username or password", headers={"WWW-Authenticate": "Bearer"})
    return Token(access_token=create_access_token(user["username"]), token_type="bearer")
