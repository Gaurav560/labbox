"""A small sandbox that needs neither Docker nor root: Landlock, a part of the Linux kernel since version 5.13 (2021).

A process tells the kernel which folders it still needs. From then on every other file is closed to it, and to every
program that it starts. There is no call that opens the door again.

    python3 jail.py "print(1 + 1)"        runs a Python snippet in the jail, in the folder out/job"""
import ctypes
import os
import subprocess
import sys

import sandbox

JOB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "job")  # the one folder where the code may write

# Python has no functions for Landlock, so this file calls the kernel by number. All numbers are from linux/landlock.h.
LIBC = ctypes.CDLL(None, use_errno=True)
CREATE_RULESET, ADD_RULE, RESTRICT_SELF = 444, 445, 446
RUN, READ_FILE, READ_FOLDER = 1, 4, 8


class Closed(ctypes.Structure):  # what is forbidden from now on, everywhere
    _fields_ = [("files", ctypes.c_uint64), ("network", ctypes.c_uint64), ("processes", ctypes.c_uint64)]


class Open(ctypes.Structure):  # an exception: these rights, in this folder
    _pack_ = 1
    _fields_ = [("rights", ctypes.c_uint64), ("folder", ctypes.c_int32)]


def _kernel(number, *args):
    result = LIBC.syscall(number, *args)
    if result < 0:
        raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))
    return result


def version():
    """Which version of Landlock this kernel has; 0 means none."""
    return max(LIBC.syscall(CREATE_RULESET, None, ctypes.c_size_t(0), 1), 0)


def _lock():
    """Runs in the new process, just before the snippet starts."""
    v = version()
    everything = 2 ** {1: 13, 2: 14, 3: 15, 4: 15}.get(v, 16) - 1  # every right over files that this version knows
    closed = Closed(files=everything, network=3 if v >= 4 else 0, processes=3 if v >= 6 else 0)  # network: TCP only
    rules = _kernel(CREATE_RULESET, ctypes.byref(closed), ctypes.c_size_t(ctypes.sizeof(closed)), 0)
    for folder, rights in [("/usr", RUN | READ_FILE | READ_FOLDER), (JOB, everything)]:  # /usr holds Python itself
        _kernel(ADD_RULE, rules, 1, ctypes.byref(Open(rights, os.open(folder, os.O_PATH))), 0)
    LIBC.prctl(38, 1, 0, 0, 0)  # "no new privileges", as in docker_args
    _kernel(RESTRICT_SELF, rules, 0)  # from here on there is no way back


def run(code):
    """Runs a Python snippet in the jail and returns what subprocess.run returns."""
    if version() == 0:  # a sandbox that is missing must stop the job, not let the code run without it
        raise RuntimeError("this machine's kernel has no Landlock, so there is no jail, and the code was not started")
    os.makedirs(JOB, exist_ok=True)
    return subprocess.run([sys.executable, "-c", code], cwd=JOB, env=sandbox.environment(), preexec_fn=_lock,
                          capture_output=True, text=True, timeout=20)


if __name__ == "__main__":
    result = run(sys.argv[1])
    print((result.stdout + result.stderr).strip())
