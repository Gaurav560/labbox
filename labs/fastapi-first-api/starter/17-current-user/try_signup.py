"""Sign-up: passengers make an account of their own, and every account is a row in a table.
Run it: fastapi dev try_signup.py --host 0.0.0.0 --port 8000"""
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlmodel import Field, Session, SQLModel, create_engine, select

from main import DUMMY_HASH, Token, create_access_token, password_hash  # chapter 16's work


class AccountCreate(SQLModel):
    """What a passenger sends."""

    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=15, max_length=128)


class Account(SQLModel, table=True):
    """The row: a hash, and never the password."""

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True)
    hashed_password: str
    role: str = "passenger"


class AccountPublic(SQLModel):
    """What the answer shows."""

    id: int
    username: str
    role: str


engine = create_engine("sqlite:///accounts.db", connect_args={"check_same_thread": False})


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)
    yield


app = FastAPI(lifespan=lifespan)


@app.post("/accounts", status_code=status.HTTP_201_CREATED)
def sign_up(new: AccountCreate, session: SessionDep) -> AccountPublic:
    account = Account(username=new.username, hashed_password=password_hash.hash(new.password))
    session.add(account)
    try:
        session.commit()
    except IntegrityError:  # the database already has this username
        raise HTTPException(status_code=409, detail="That username is taken")
    session.refresh(account)
    return account


def authenticate(session: Session, username: str, password: str) -> Account | None:
    account = session.exec(select(Account).where(Account.username == username)).first()  # before: STAFF.get(username)
    if account is None:
        password_hash.verify(password, DUMMY_HASH)
        return None
    if not password_hash.verify(password, account.hashed_password):
        return None
    return account


@app.post("/token")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], session: SessionDep) -> Token:
    account = authenticate(session, form.username, form.password)
    if account is None:
        raise HTTPException(status_code=401, detail="Wrong username or password", headers={"WWW-Authenticate": "Bearer"})
    return Token(access_token=create_access_token(account.username), token_type="bearer")
