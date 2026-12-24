"""The backend as it runs on a server with FAKE_CPUS processors (see README.md)."""
import os

os.cpu_count = lambda: int(os.environ.get("FAKE_CPUS", "4"))

from app.main import app  # noqa: E402,F401
