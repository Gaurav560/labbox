"""The login form, on a small app of its own: a door with a bell. Run it: python3 try_form.py"""
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.testclient import TestClient

app = FastAPI()
VISITORS = ["divya", "arjun"]


@app.post("/bell")
def ring(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    """This door knows names only. It does not even look at form.password."""
    if form.username not in VISITORS:
        raise HTTPException(status_code=401, detail="We do not expect you", headers={"WWW-Authenticate": "Bearer"})
    return {"door": "open", "for": form.username}


client = TestClient(app)
for name in ("divya", "somebody"):
    response = client.post("/bell", data={"username": name, "password": "not looked at"})
    print(response.status_code, response.json(), "| WWW-Authenticate:", response.headers.get("WWW-Authenticate"))
