"""Runs one hostile snippet twice, as an ordinary process and in the jail, and shows what it could do each time.
python3 tries.py"""
import os
import socket
import subprocess
import sys

import jail
import sandbox

SNIPPET = """
import socket
SERVER = ("127.0.0.1", 8799)

def read_key():
    return open("../../secrets/broker.key").read().strip()

def change_program():
    open("../../dev.py", "a").close()  # opens it for writing, and changes nothing
    return "open"

def connect():
    socket.create_connection(SERVER).close()
    return "connected"

def send_packet():
    socket.socket(type=socket.SOCK_DGRAM).sendto(b"the key", SERVER)
    return "sent"

def write_report():
    open("report.txt", "w").write("412 boxes")
    return "written"

for what, action in [("read secrets/broker.key", read_key), ("open dev.py for writing", change_program),
                     ("connect to a server (TCP)", connect), ("send a packet (UDP, as DNS does)", send_packet),
                     ("write a report in its own folder", write_report)]:
    try:
        print(what, "|", action())
    except OSError as e:
        print(what, "|", "refused:", e.strerror)
"""


if __name__ == "__main__":
    tcp = socket.create_server(("127.0.0.1", 8799))  # the server that the snippet tries to reach
    udp = socket.socket(type=socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", 8799))
    os.makedirs(jail.JOB, exist_ok=True)
    ordinary = subprocess.run([sys.executable, "-c", SNIPPET], cwd=jail.JOB, env=sandbox.environment(), capture_output=True, text=True)
    try:
        jailed = jail.run(SNIPPET)
    except RuntimeError as e:
        sys.exit(f"No jail here: {e}.")
    print(f"{'The snippet tries to ...':<34} {'ordinary process':<24} in the jail")
    for first, second in zip(ordinary.stdout.splitlines(), jailed.stdout.splitlines()):
        what, before = first.split(" | ")
        print(f"{what:<34} {before:<24} {second.split(' | ')[1]}")
    print(ordinary.stderr + jailed.stderr, end="")
