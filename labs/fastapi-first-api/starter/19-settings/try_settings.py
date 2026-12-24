"""The sign on the door of a desk. What it says comes from the environment."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class DoorSign(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DESK_")

    station: str = "Riverside"
    opens_at: int = 8


sign = DoorSign()
print(f"{sign.station} desk: open from {sign.opens_at}:00 to {sign.opens_at + 10}:00")
