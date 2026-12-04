"""Every check runs inside a temporary copy of the chapter's folder, with the learner's modules importable and
Ledgerline's replay server answering from the recorded gpt-4o-mini corpus (no network, no cost)."""
import os
import socket
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


PORT = _free_port()
os.environ.setdefault("LEDGERLINE_REPLAY_SPEED", "1000")  # recorded latencies, a thousand times faster
REPLAY = subprocess.Popen([sys.executable, "/opt/ledgerline/replay.py", "--port", str(PORT)],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(100):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1)
        break
    except OSError:
        time.sleep(0.1)
os.environ["LEDGERLINE_MODEL_URL"] = f"http://127.0.0.1:{PORT}/v1"
os.environ["OPENAI_BASE_URL"] = f"http://127.0.0.1:{PORT}/v1"
os.environ["OPENAI_API_KEY"] = "check-key"
os.environ["LEDGERLINE_DB"] = os.path.join(os.getcwd(), "check.db")


def pytest_sessionfinish(session, exitstatus):
    REPLAY.terminate()
