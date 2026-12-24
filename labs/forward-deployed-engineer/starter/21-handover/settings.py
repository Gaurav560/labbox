"""Claimdesk's settings, read from the environment, so the same code runs on a laptop, in CI and in production."""
from dataclasses import dataclass, field


class ConfigError(Exception):
    """Every setting that is missing or wrong, in one message."""


@dataclass(frozen=True)
class Settings:
    base_url: str
    api_key: str = field(repr=False)  # never printed, never logged
    pilot_limit_rs: int = 50000
    prompt_version: str = "v3"  # a label, written into every line of the log; the prompt itself is in extract.py
    db_path: str = "data/claimdesk.db"


REQUIRED = ["OPENAI_BASE_URL", "OPENAI_API_KEY"]


def settings_from_env(env):
    """Settings from a dict of environment variables (os.environ in real use). Required: OPENAI_BASE_URL, OPENAI_API_KEY.
    Optional: PILOT_LIMIT_RS (a positive whole number, default 50000), PROMPT_VERSION (default "v3"), CLAIMDESK_DB
    (default "data/claimdesk.db"). Raises ConfigError naming every problem, joined by "; ":
    "<NAME> is not set" for each missing (or empty) required variable, in the order of REQUIRED, then
    "PILOT_LIMIT_RS must be a positive whole number of rupees" when it is given but wrong. Never puts a value in a message."""
    # TODO (task settings_from_env): an empty key passes, and every other variable is ignored. Read all five, and refuse to
    # start when something is missing or wrong, with one message that names every problem.
    return Settings(base_url=env.get("OPENAI_BASE_URL", ""), api_key=env.get("OPENAI_API_KEY", ""))
