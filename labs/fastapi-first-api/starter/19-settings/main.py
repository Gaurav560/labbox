"""Lostdesk, chapter 19: middleware, CORS and settings from the environment."""
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic_settings import BaseSettings, SettingsConfigDict

# TODO (task settings_env): these three values should come from the environment, from LOSTDESK_APP_NAME, LOSTDESK_MAX_PHOTO_MB
# and LOSTDESK_ALLOWED_ORIGIN, with today's values as defaults. Write a class Settings for them, make one object of it called
# settings, and use that object below instead of the three constants.
APP_NAME = "Lostdesk"
MAX_PHOTO_MB = 2
ALLOWED_ORIGIN = "https://screens.metro.example"

app = FastAPI(title=APP_NAME)


# TODO (task timing_header): an HTTP middleware that measures how long each request takes and adds the header
# X-Process-Time to every response, like "0.42 ms".


app.add_middleware(
    CORSMiddleware,
    allow_origins=[ALLOWED_ORIGIN],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/info")
def info():
    return {"app_name": APP_NAME, "max_photo_mb": MAX_PHOTO_MB}


@app.get("/items")
def list_items():
    return {"items": [{"id": 1, "title": "black umbrella"}]}
