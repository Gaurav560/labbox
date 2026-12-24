"""Ask for Redis from inside a pod (chapter 18): first by its name, then straight at its address."""
import os
import socket
import time


def attempt(what, function):
    start = time.time()
    try:
        answer = function()
    except OSError as error:
        answer = error
    print(f"{what}: {answer} (after {time.time() - start:.1f} s)")


def connect(address, port):
    socket.create_connection((address, port), timeout=5).close()
    return "connected"


address = os.environ["CACHE_SERVICE_HOST"]   # a pod also finds the addresses of its Services in variables like this one
attempt("look up the name cache", lambda: socket.gethostbyname("cache"))
attempt(f"connect to {address}, port 6379", lambda: connect(address, 6379))
