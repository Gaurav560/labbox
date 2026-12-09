"""Busboard's feed worker, first version: every 2 seconds it starts a fetch of the buses' positions.

Each fetch is a small separate program (fetch.py), started in the background through a shell, the way the old cron
scripts at Varunpur City Bus did it: the shell starts it and returns at once, so the worker never waits.
On SIGTERM (docker stop) it finishes the current batch and stops cleanly.
"""
import signal
import subprocess
import time

running = True


def stop(signum, frame):
    global running
    print(f"got signal {signum}: finishing this batch, then stopping", flush=True)
    running = False


signal.signal(signal.SIGTERM, stop)

batch = 0
while running:
    batch += 1
    subprocess.run(["sh", "-c", "python fetch.py >> /tmp/pings.log 2>&1 &"])  # start a fetch, do not wait for it
    print(f"batch {batch}: fetch started", flush=True)
    time.sleep(2)
print("feed stopped cleanly", flush=True)
