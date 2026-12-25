"""Live checks for linux-on-call (the Tara Observatory's server). The workspace is mounted read-only at /check/workspace.
Answer files and permissions are read in place; scripts run in a scratch copy, on fresh inputs the learner has never
seen, so only a real solution passes. Only the tasks in LABBOX_TASKS run. Prints one @@RESULT line per task and
never prints a solution."""
import contextlib
import ctypes
import json
import os
import re
import random
import shutil
import signal
import socket
import stat
import subprocess
import tempfile
import threading
import time
import urllib.request
from collections import Counter
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WS = Path("/check/workspace")
LAB = Path("/workspace")
with contextlib.suppress(OSError):  # our own process name, so a learner's "killall python3" (chapter 15) does not stop the check
    ctypes.CDLL(None).prctl(15, b"labcheck", 0, 0, 0)
TMP = Path(tempfile.mkdtemp())
WANTED = {t for t in os.environ.get("LABBOX_TASKS", "").split(",") if t}
SIZES = {"access.log": 6327, "app.log": 2510}  # chapter 9: the logs that must survive the clean-up
STARTED: list[subprocess.Popen] = []  # processes a check started; all stopped at the end
HUGE = 5_000_000  # no file that a task reads or a script needs is nearly as big; a practice disk or a log that ran wild is


def read_text(self, encoding=None, errors=None):
    """Path.read_text for files that learners make: never more than HUGE, and no crash over a byte that is not text. (A file of
    2 GB in the chapter's folder used up the memory of the check, and the learner read "Check could not finish".)"""
    with open(self, encoding=encoding, errors=errors or "replace") as f:
        return f.read(HUGE)


Path.read_text = read_text


def shown(value):
    """expected and actual as the page shows them: a list with one entry per line, as the learner's own terminal prints it."""
    return "\n".join(str(v) for v in value) or "(nothing)" if isinstance(value, (list, tuple)) else value


def few(lines, n):
    """The first n lines of a list, and three dots when there are more."""
    return [*lines[:n], "..."] if len(lines) > n else list(lines)


def report(task, passed, message, expected=None, actual=None):
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"], r["actual"] = shown(expected), shown(actual)
    print("@@RESULT " + json.dumps(r), flush=True)


def answer(folder, name):
    """The stripped text of an answer file, or None when it does not exist."""
    p = WS / folder / name
    return p.read_text(errors="replace").strip() if p.is_file() else None


def run(cmd, cwd, env=None, timeout=10, stdin=None):
    """(exit code, stdout, stderr) of a command; exit code None when it timed out."""
    full = {**os.environ, **(env or {})}
    try:
        p = subprocess.run(cmd, cwd=cwd, env=full, capture_output=True, text=True, timeout=timeout, stdin=stdin or subprocess.DEVNULL)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return None, "", ""
    except OSError as e:  # the command or its folder cannot be used: what a shell would say, with a shell's exit code
        return 126 if isinstance(e, PermissionError) else 127, "", f"{cmd[0]}: {e.strerror}"


def rebuild(n):
    """How to get a chapter's practice files back without resetting the whole lab."""
    return f"To build this chapter's practice files again, run: bash /lab/setup/{n}.sh"


def mode_of(p):
    return stat.S_IMODE(p.stat().st_mode)


def tidy(line):
    """An error line as the learner sees it: without the folders of this check."""
    for old in (f"{TMP}/", "/check/workspace/"):
        line = line.replace(old, "")
    return line.strip()[:200]


def last_line(err):
    lines = [l for l in err.strip().splitlines() if l.strip()]
    return f" The error was: {tidy(lines[-1])}" if lines else ""


def first_line(err):
    """The first thing bash (or a tool) complained about: the later lines often only follow from it."""
    lines = [l for l in err.strip().splitlines() if l.strip()]
    return f" The error was: {tidy(lines[0])}" if lines else ""


def copy_tree(src, dst):
    """Copy a folder with its permissions. What even its owner may not read is copied as an empty file or folder with the
    same permissions, so a script meets the same "Permission denied" here as in the learner's machine. A huge file is copied
    as an empty one too."""
    dst.mkdir(parents=True, exist_ok=True)
    try:
        names = sorted(p.name for p in src.iterdir())
    except PermissionError:
        names = []
    for name in names:
        p, q = src / name, dst / name
        try:
            if p.is_symlink():
                q.symlink_to(os.readlink(p))
            elif p.is_dir():
                copy_tree(p, q)
            elif p.is_file():
                try:
                    q.write_text("") if p.stat().st_size > HUGE else shutil.copyfile(p, q)
                except PermissionError:
                    q.write_text("")
                q.chmod(mode_of(p))
        except PermissionError:  # a folder without x: its names are there, its files are out of reach
            pass
    dst.chmod(mode_of(src))


def place(folder):
    """A fresh copy of a chapter folder at the very path it has in the learner's machine, /workspace/<folder>. (The check
    runs in the lab's own image, where /workspace is empty and belongs to the learner's user.) Scripts run there, so a
    full path in them means here what it means there."""
    dst = LAB / folder
    if dst.exists():
        subprocess.run(["chmod", "-R", "u+rwX", str(dst)], capture_output=True)
        shutil.rmtree(dst, ignore_errors=True)
    copy_tree(WS / folder, dst)
    return dst


def norm(path, base):
    """A path the learner wrote (absolute, ./relative or relative) as a path relative to the chapter folder."""
    path = path.strip().strip("'\"")
    for prefix in (f"/workspace/{base}/", f"/check/workspace/{base}/", "./"):
        if path.startswith(prefix):
            path = path[len(prefix):]
    return path.rstrip("/")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_port(port, seconds):
    end = time.time() + seconds
    while time.time() < end:
        with socket.socket() as s:
            s.settimeout(0.3)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.1)
    return False


def http_get(url, timeout=3):
    """(status, body) or (None, error text)."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:  # noqa: BLE001
        return None, str(e)


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:  # a zombie has finished; it only waits for its parent to collect it
        return Path(f"/proc/{pid}/stat").read_text().split(")")[-1].split()[0] != "Z"
    except OSError:
        return False


def kill_tree_by_cwd(folder):
    """Stop every process whose working folder is inside a scratch folder (servers a learner script started)."""
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                if os.readlink(p / "cwd").startswith(str(folder)):
                    os.kill(int(p.name), signal.SIGKILL)
            except OSError:
                pass


# ---------------------------------------------------------------- chapter 1: why Linux

def hidden_file():
    got = answer("01-why-linux", "answer-hidden.txt")
    if got is None:
        return report("hidden_file", False, "There is no answer-hidden.txt in 01-why-linux yet. Write the secret word into it "
                      "with echo and >.")
    if got.lower() == "pulsar":
        return report("hidden_file", True, "Right: pulsar. Hidden files only need ls -a; nothing on Linux is truly hidden.")
    if re.search(r"\bpulsar\b", got.lower()):
        return report("hidden_file", False, "Close: you found it. The file should hold only the word itself: no sentence, no quotes, "
                      "no full stop.", "one word", got[:80])
    report("hidden_file", False, "That is not the word in the hidden file. ls -a in the tara folder shows files that "
           "start with a dot; cat the one you find.", "the secret word", got[:80])


def deep_file():
    got = answer("01-why-linux", "answer-target.txt")
    if got is None:
        return report("deep_file", False, "There is no answer-target.txt in 01-why-linux yet.")
    if " ".join(got.lower().split()) in ("crab nebula", "the crab nebula"):
        return report("deep_file", True, "The Crab Nebula it is. Four cd's deep, or one cd with the whole path: both work.")
    if "crab nebula" in got.lower():
        return report("deep_file", False, "Close: you found it. The file should hold only the target's name: no other words, no quotes.",
                      "Crab Nebula", got[:80])
    report("deep_file", False, "That is not tonight's first target. The plan is in observations/2026/november/23.", "a target in the sky", got[:80])


# ---------------------------------------------------------------- chapter 2: files and folders

PDFS = {f"invoice-2026-11-{d}.pdf" for d in ("03", "07", "12", "18", "21")} | {"star chart.pdf"}
JPGS = {f"sky-{n}.jpg" for n in range(1, 5)}


def wrong_files(want, got):
    """In words: which files a folder still lacks, and which do not belong in it."""
    lacks, extra = sorted(want - got), sorted(got - want)
    return ((f" Not in it yet: {', '.join(lacks)}." if lacks else "") + (f" Does not belong there: {', '.join(extra)}." if extra else "")
            + (" Names with spaces need quotes, or a * pattern." if any(" " in n for n in lacks) else ""))


def tidy_folder():
    d = WS / "02-files/downloads"
    if not d.is_dir():
        return report("tidy_folder", False, "The downloads folder is gone. " + rebuild("02"))
    tmps = sorted(p.name for p in d.rglob("*.tmp"))
    inv = {p.name for p in (d / "invoices").glob("*")} if (d / "invoices").is_dir() else None
    pho = {p.name for p in (d / "photos").glob("*")} if (d / "photos").is_dir() else None
    if inv is None or pho is None:
        return report("tidy_folder", False, "downloads needs two new folders, invoices and photos. mkdir makes them.")
    if inv != PDFS:
        return report("tidy_folder", False, "invoices should hold every .pdf file, and nothing else." + wrong_files(PDFS, inv), sorted(PDFS), sorted(inv))
    if pho != JPGS:
        return report("tidy_folder", False, "photos should hold every .jpg file, and nothing else." + wrong_files(JPGS, pho), sorted(JPGS), sorted(pho))
    twice = sorted(p.name for p in d.iterdir() if p.is_file() and p.suffix in (".pdf", ".jpg"))
    if twice:
        return report("tidy_folder", False, "The two folders are right, and the same files still lie in downloads as well: cp makes a second copy, mv moves the file itself. "
                      "Remove the ones that are left over.", "only notes.txt beside the two folders", twice)
    if tmps:
        return report("tidy_folder", False, "The .tmp files are still there. rm *.tmp removes them all at once.", "no .tmp files", tmps)
    if not (d / "notes.txt").is_file():
        return report("tidy_folder", False, "notes.txt is gone from downloads: it should stay where it was. " + rebuild("02"))
    report("tidy_folder", True, "Tidy: invoices, photos, notes.txt, and no junk. A few commands with * handled thirteen files.")


def tree_of(root):
    """Every file below a folder: its size, and what is in it (of a huge file only the beginning)."""
    tree = {}
    for p in root.rglob("*"):
        if p.is_file():
            with open(p, "rb") as f:
                tree[str(p.relative_to(root))] = (p.stat().st_size, f.read(HUGE))
    return tree


def backup_copy():
    src, dst = WS / "02-files/targets", WS / "02-files/targets-backup"
    if not src.is_dir():
        return report("backup_copy", False, "The targets folder is gone: a backup is a copy, the original stays. " + rebuild("02"))
    if not dst.is_dir():
        return report("backup_copy", False, "There is no folder called targets-backup in 02-files yet.")
    a, b = tree_of(src), tree_of(dst)
    if "targets" in {p.name for p in dst.iterdir()} and not b.keys() & a.keys():
        return report("backup_copy", False, "The copy went inside targets-backup as targets-backup/targets. Remove targets-backup and copy again "
                      "while targets-backup does not exist yet.")
    if a != b and (dst / "targets").is_dir() and set(a) <= set(b):
        return report("backup_copy", False, "targets-backup holds the copy and, inside it, a second copy called targets: cp -r ran twice. "
                      "Remove the extra one (rm -r targets-backup/targets), or remove targets-backup and copy once.")
    if a != b:
        lacks, extra, changed = sorted(set(a) - set(b)), sorted(set(b) - set(a)), sorted(n for n in set(a) & set(b) if a[n] != b[n])
        said = ((f" Not in the copy: {', '.join(lacks)}." if lacks else "") + (f" Only in the copy: {', '.join(extra)}." if extra else "")
                + (f" Not the same inside: {', '.join(changed)}." if changed else "")
                + (" Folders inside folders need cp -r." if any("/" in m for m in lacks) else ""))
        return report("backup_copy", False, "targets-backup is not an exact copy of targets." + said, sorted(a), sorted(b))
    report("backup_copy", True, "An exact copy, folders inside folders included. (cp -r copies the contents, cp -a keeps the dates as well.)")


# ---------------------------------------------------------------- chapter 3: reading files

def count_observations():
    got = answer("03-reading-files", "answer-observations.txt")
    if got is None:
        return report("count_observations", False, "There is no answer-observations.txt in 03-reading-files yet.")
    if not got:
        return report("count_observations", False, "answer-observations.txt is there, but nothing is in it.", "a number", "(nothing)")
    if got == "1248":
        return report("count_observations", True, "1,248 observations: wc -l counts 1,249 lines, minus the header. You did not miss it.")
    if re.sub(r"[^0-9]", "", got) == "1248":
        return report("count_observations", False, "You found the right number. The file should hold only its digits: no comma, no words.",
                      "only digits", got[:80])
    if got.split()[:1] in (["1249"], ["1,249"]):
        return report("count_observations", False, "So close: wc -l counts every line, and the first line of observations.csv is the "
                      "header, not an observation.", "the number of observations", got)
    if got.split()[-1:] == ["observations.csv"]:
        return report("count_observations", False, "The file should hold just the number, without the file name. wc -l < observations.csv "
                      "prints only the number.", "a number", got)
    report("count_observations", False, "That is not the number of observations. wc -l counts lines.", "a number", got[:80])


def last_lines():
    f = WS / "03-reading-files/recent.log"
    if not f.is_file():
        return report("last_lines", False, "There is no recent.log in 03-reading-files yet.")
    log = WS / "03-reading-files/app.log"
    if not log.is_file():
        return report("last_lines", False, "app.log is gone from 03-reading-files. " + rebuild("03"))
    want = "".join(log.read_text().splitlines(True)[-20:])
    if len(want.splitlines()) < 20:
        return report("last_lines", False, "app.log itself has lost its lines. A > empties the file behind it before the command starts to read, so never send a command's "
                      "output into the file it reads. " + rebuild("03") + " (It clears your two answer files as well: write them once more afterwards.)", "600 lines", f"{len(want.splitlines())} lines")
    got = f.read_text()
    if got == want:
        return report("last_lines", True, "The last 20 lines, exactly. tail picked them, and > saved them in a file.")
    n = len(got.splitlines())
    if got.splitlines() == want.splitlines():
        return report("last_lines", False, "The right 20 lines, but the last one has no end, so wc -l counts only 19. Let tail and > write the file: they bring the end of every line along.", "20 lines", "19 lines")
    if n != 20:
        return report("last_lines", False, f"recent.log has {n} lines; it should have the last 20 of app.log.", "20 lines", f"{n} lines")
    report("last_lines", False, "recent.log has 20 lines, but not the last 20 of app.log. tail takes lines from the end.")


# ---------------------------------------------------------------- chapter 4: pipes and redirection

BUILD_ERR = ("warning: photo crab-nebula.jpg is larger than 1 MB\nerror: tonight.html links to a missing chart orion.png\n"
             "error: about.html has no title\n")
BUILD_OUT = ("Building target pages...", "Building sky pages...", "Packing photos...", "Build finished with 2 errors.")


def errors_only():
    f = WS / "04-pipes/errors.txt"
    if not f.is_file():
        return report("errors_only", False, "There is no errors.txt in 04-pipes yet.")
    got = f.read_text()
    if got and got.replace(BUILD_ERR, "") == "" and got != BUILD_ERR:
        return report("errors_only", False, "The right three lines, but more than once: >> adds to the end of a file each time you run it. "
                      "A single > starts the file afresh.", "3 lines", f"{len(got.splitlines())} lines")
    if got == BUILD_ERR:
        return report("errors_only", True, "Only the problems, none of the progress lines. That is 2>.")
    want, have = BUILD_ERR.splitlines(), got.splitlines()
    lacks, progress = [line for line in want if line not in have], [line for line in have if line in BUILD_OUT]
    if progress and not lacks:
        return report("errors_only", False, "errors.txt has the progress lines too. 2> sends only standard error into a file; "
                      "2>&1 joins both streams.")
    if progress and len(lacks) == 3:
        return report("errors_only", False, "errors.txt has progress lines (standard output). The problems go to standard "
                      "error, stream 2, and a plain > or | takes only stream 1.", want, few(have, 5))
    if not got.strip():
        return report("errors_only", False, "errors.txt is empty. The problems go to standard error, stream 2, and a plain > or | takes only stream 1.")
    if set(have) <= {*want, *progress}:  # some of the three problems, perhaps with a progress line: somebody picked by a word
        return report("errors_only", False, "These are not the lines of standard error." + f" Not in it: {'; '.join(lacks)}."
                      + (f" A progress line got in: {'; '.join(progress)}" if progress else "") + " grep picks lines by a word, wherever they come from. 2> takes "
                      "one whole stream, whatever its lines say.", want, few(have, 5))
    report("errors_only", False, "errors.txt should hold exactly what build.sh writes to standard error.", want, few(have, 5))


def target_list():
    f = WS / "04-pipes/tonight-targets.txt"
    if not f.is_file():
        return report("target_list", False, "There is no tonight-targets.txt in 04-pipes yet.")
    src = WS / "04-pipes/targets.txt"
    if not src.is_file():
        return report("target_list", False, "targets.txt is gone from 04-pipes. " + rebuild("04"))
    targets = src.read_text().splitlines()
    if len(targets) != 64:
        return report("target_list", False, "targets.txt itself has changed: it had 64 lines. A > empties the file behind it before the command starts to read, so never send "
                      "a command's output into the file it reads. " + rebuild("04"), "64 lines", f"{len(targets)} lines")
    want = sorted(set(targets))
    got = f.read_text().splitlines()
    if got == want:
        return report("target_list", True, f"{len(want)} targets, each once, in order. sort -u (or sort | uniq) did 64 lines.")
    if sorted(got) == sorted(targets):
        return report("target_list", False, "Every target is there, but repeats too. uniq, or sort -u, keeps one of each.")
    if set(got) == set(want) and len(got) > len(want):
        return report("target_list", False, "Some targets appear twice. uniq only merges repeats that sit next to each other, so "
                      "sort first.")
    if set(got) == set(want):
        first, then = next((x, y) for x, y in zip(got, got[1:]) if x > y)
        return report("target_list", False, f"The right targets, each once, but not in alphabetical order: {first} stands before {then}.", want, got)
    names = [re.sub(r"^\s*\d+\s+", "", line) for line in got]
    if names != got and set(names) <= set(want):
        return report("target_list", False, "The counts are still in front of the names: that is uniq -c. This list needs only the names, and uniq without -c "
                      "leaves the numbers out.", few(want, 3), few(got, 3))
    lacks, extra = [t for t in want if t not in got], [line for line in got if line not in want]
    said = (f" Not in it: {', '.join(few(lacks, 3))}." if lacks else "") + (f" Not a line of targets.txt: {', '.join(few(extra, 3))}." if extra else "")
    report("target_list", False, "tonight-targets.txt should list each target from targets.txt once, sorted." + said, want, few(got, 12))


# ---------------------------------------------------------------- chapter 5: reading logs (the old chapter 1)

def make_log(seed):
    """A log where the top IPs and the slowest requests are never tied."""
    rnd = random.Random(seed)
    ips = [f"192.168.{rnd.randint(0, 9)}.{n}" for n in rnd.sample(range(2, 250), 7)]
    counts = [rnd.randint(1, 4) for _ in ips]
    counts[:4] = [60, 41, 27, 13]  # clear winners
    rows, used_ms = [], set()
    for ip, n in zip(ips, counts):
        for _ in range(n):
            status = rnd.choice([200, 200, 200, 201, 404, 500, 501, 502, 503, 599])
            ms = rnd.randint(5, 5000)
            while ms in used_ms:
                ms = rnd.randint(5, 5000)
            used_ms.add(ms)
            path = rnd.choice(["/sky", "/targets", "/images", "/status", "/login"])
            rows.append((ip, status, ms, path))
    rnd.shuffle(rows)
    lines = [f"2026-12-0{seed % 9 + 1}T10:{i // 60 % 60:02d}:{i % 60:02d} {ip} GET {p} {s} {ms}ms" for i, (ip, s, ms, p) in enumerate(rows)]
    path = TMP / f"hidden-{seed}.log"
    path.write_text("\n".join(lines) + "\n")
    want = {
        "count_5xx": str(sum(1 for _, s, _, _ in rows if 500 <= s <= 599)),
        "top_ips": "\n".join(ip for ip, _ in Counter(ip for ip, _, _, _ in rows).most_common(3)),
        "slowest": "\n".join(sorted(lines, key=lambda l: -int(l.split()[5][:-2]))[:3]),
    }
    return path, want


def log_tool(task):
    home = place("05-logs")  # a copy that can be written: a script may keep a step in a small file of its own
    script = home / f"{task}.sh"
    if not script.is_file():
        return report(task, False, f"05-logs/{task}.sh is missing.")
    before = {p.name for p in home.iterdir()}
    for seed in (3, 11):
        log, want = make_log(seed)
        code, got, err = run(["bash", script.name, str(log)], cwd=home)
        if code is None:
            return report(task, False, f"{task}.sh did not finish in 10 seconds. Does it read the file given as $1?")
        got = got.strip()
        got = "\n".join(l.strip() for l in got.splitlines()) if task == "top_ips" else got
        if got != want[task]:
            msg = f"On a log you have not seen, {task}.sh printed something else." + first_line(err)
            lines, right = got.splitlines(), want[task].splitlines()
            by_time = sorted(log.read_text().splitlines(), key=lambda l: int(l.split()[5][:-2]))
            if "awk" in err and re.search(r'awk\s+(-\S+\s+)*"[^"]*\$\d', script.read_text(errors="replace")):
                msg = ("awk did not understand its program. In double quotes, the shell replaces $5 (and $2, and so on) before awk sees it. Put the part for awk in single quotes."
                       + first_line(err))
            elif not got:
                made = sorted(p.name for p in home.iterdir() if p.name not in before and p.is_file() and p.stat().st_size)
                msg = f"{task}.sh printed nothing." + (first_line(err) or (f" Its answer went into the file {made[0]}. It should come to the screen." if made else ""))
            elif task == "count_5xx" and got.split()[0] == want[task]:
                msg = "The number is right, but there is more on the line. The script should print just the number."
            elif task == "top_ips" and [l.split()[-1] for l in lines if l] == right:
                msg = "The right three addresses in the right order, but each line holds more than the address: the count is still in front of it."
            elif task == "top_ips" and len(set(lines)) < len(lines):
                msg = "One address is there twice: uniq -c counts only repeats that stand next to each other. Sort the addresses before you count them."
            elif len(right) == 3 and sorted(lines) == sorted(right):
                msg = "The right three lines, in another order. " + ("The busiest comes first." if task == "top_ips" else "The slowest comes first.")
            elif task == "slowest" and lines == by_time[:3]:
                msg = "Those are the three fastest requests. Turn the order around."
            elif task == "slowest" and lines == sorted(by_time, key=lambda l: l.split()[5], reverse=True)[:3]:
                msg = "The durations were compared as text, so 999ms counts as more than 4992ms. Make sort compare them as numbers."
            elif not err.strip() and (home / "access.log").is_file():
                _, own, _ = run(["bash", script.name, str(home / "access.log")], cwd=home)
                _, other, _ = run(["bash", script.name, str(TMP / "no-such.log")], cwd=home)
                if own.strip() and own.strip() == other.strip() == got:
                    msg = (f"{task}.sh gives the same answer whatever file it is given: it reads access.log by name. "
                           "Use \"$1\", the file the script is given.")
            return report(task, False, msg, want[task], got)
    report(task, True, "Right on two logs it had never seen.")


def count_5xx():
    log_tool("count_5xx")


def top_ips():
    log_tool("top_ips")


def slowest():
    log_tool("slowest")


# ---------------------------------------------------------------- chapter 6: finding things

BIG = {"server/backups/db-2026-11-22.sql.gz", "server/logs/archive/app-2026-10.log", "server/static/images/milky-way.jpg"}


def find_big():
    f = WS / "06-finding/big-files.txt"
    if not f.is_file():
        return report("find_big", False, "There is no big-files.txt in 06-finding yet. find can write its list there with >.")
    got = {norm(l, "06-finding") for l in f.read_text().splitlines() if l.strip()}
    if got == BIG:
        return report("find_big", True, "Three big files, 6.5 MB between them, found without opening a single folder by hand.")
    if "server/data/cache.bin" in got:
        return report("find_big", False, "cache.bin is 900 KB: under 1 MB. find -size +1M means bigger than 1 MB.", sorted(BIG), sorted(got))
    if {f"server/{p}" for p in got} == BIG:
        return report("find_big", False, "The right three files, but their paths begin inside the folder server. Run find from 06-finding, one level higher: "
                      "then every path begins with server/.", sorted(BIG), sorted(got))
    report("find_big", False, "big-files.txt should list every file bigger than 1 MB under server/, one path per line.", sorted(BIG), sorted(got))


def find_secret():
    got = answer("06-finding", "answer-secret.txt")
    if got is None:
        return report("find_secret", False, "There is no answer-secret.txt in 06-finding yet.")
    if not got:
        return report("find_secret", False, "answer-secret.txt is there, but nothing is in it. (Did grep find a line? Run it once without the >.)", "a path under server/", "(nothing)")
    full = got
    files = list(dict.fromkeys(norm(l.split(":")[0], "06-finding") for l in got.splitlines() if l.strip()))
    got = files[0] if files else ""
    if "server/app/legacy/settings.old.conf" in files and len(files) > 1:
        return report("find_secret", False, f"Your answer names {len(files)} files, and only one of them holds a real password. Search for the exact text DB_PASSWORD=, with the "
                      "equals sign.", "one path", full[:160])
    if got == "server/app/legacy/settings.old.conf" and ":" in full:
        return report("find_secret", False, "You found the file. The answer should hold only its path: leave out the colon and everything behind it (grep -l prints "
                      "the path alone).", "the path alone", full[:120])
    if got == "server/app/legacy/settings.old.conf":
        return report("find_secret", True, "Found it: an old settings file with a real password in plain text. On a real server, "
                      "you would now change that password and delete the file.")
    if "server" not in full and "DB_PASSWORD" in full:
        return report("find_secret", False, "That is what the file says, not where it is. The answer should be the path of the file: grep -l prints the path alone.",
                      "a path under server/", full[:120])
    if "server/app/legacy/settings.old.conf".endswith("/" + got):
        return report("find_secret", False, "You found the right file. Now write its whole path, as it looks from 06-finding: it begins with server/.",
                      "a path under server/", full[:120])
    if got.endswith("database.env"):
        return report("find_secret", False, "database.env has DB_PASSWORD_FILE, which only says where the password is kept. Search "
                      "for the exact text DB_PASSWORD= instead.")
    report("find_secret", False, "That file does not contain a line with DB_PASSWORD=. grep -r searches every file in a folder.",
           "a path under server/", got[:120])


# ---------------------------------------------------------------- chapter 7: permissions

def make_executable():
    f = WS / "07-permissions/hello.sh"
    if not f.is_file():
        return report("make_executable", False, "hello.sh is gone from 07-permissions. " + rebuild("07"))
    m = mode_of(f)
    if m & 0o022:
        who = "everyone (the last w)" if m & 0o002 else "your whole group (the w in the middle)"
        return report("make_executable", False, f"hello.sh can now be changed by {who}. Only you should be able to change it; the "
                      "others may only run it.", "-rwxr-xr-x", stat.filemode(f.stat().st_mode))
    if not m & stat.S_IXUSR:
        return report("make_executable", False, "hello.sh is not executable yet: ./hello.sh still says Permission denied.",
                      "-rwxr-xr-x", stat.filemode(f.stat().st_mode))
    if m & 0o555 != 0o555:
        return report("make_executable", False, "You can run hello.sh now. The others on the server cannot yet, and they should: the group and the others need "
                      "an r and an x too (bash has to read a script to run it).", "-rwxr-xr-x", stat.filemode(f.stat().st_mode))
    if not m & stat.S_IWUSR:
        return report("make_executable", False, "Everyone can run hello.sh now, but nobody can change it any more, not even you: your own w is gone. You need r, w and x, "
                      "the others r and x.", "-rwxr-xr-x", stat.filemode(f.stat().st_mode))
    code, out, err = run(["bash", "-c", "./hello.sh"], cwd=place("07-permissions"))
    if "Hello from the Tara Observatory server" not in out:
        return report("make_executable", False, "hello.sh may be run now, but it no longer prints its greeting." + (last_line(err) or " " + rebuild("07")),
                      "Hello from the Tara Observatory server, learner!", out.strip()[:120] or "(nothing)")
    report("make_executable", True, "./hello.sh runs now. One letter, x, made a text file a program.")


def private_key():
    key, d = WS / "07-permissions/keys/deploy-key.pem", WS / "07-permissions/keys"
    if not d.is_dir():
        return report("private_key", False, "The keys folder is gone from 07-permissions. " + rebuild("07"))
    if not mode_of(d) & stat.S_IXUSR:
        return report("private_key", False, "The keys folder has no x for you, so even you cannot reach the files inside it (try cat "
                      "keys/deploy-key.pem). A folder you use needs r and x: 700 for a private one.",
                      "drwx------ (700)", f"{stat.filemode(d.stat().st_mode)} ({mode_of(d):o})")
    if not key.is_file():
        return report("private_key", False, "keys/deploy-key.pem is gone. " + rebuild("07"))
    km, dm = mode_of(key), mode_of(d)
    if km != 0o600:
        hint = "Now even you cannot read it." if not km & stat.S_IRUSR else "Others can still read it." if km & 0o077 else "Close."
        return report("private_key", False, f"deploy-key.pem should be read and write for you, nothing for anyone else. {hint}",
                      "-rw------- (600)", f"{stat.filemode(key.stat().st_mode)} ({km:o})")
    if dm != 0o700:
        return report("private_key", False, "The key is right; now the keys folder: only you may list it or enter it.",
                      "drwx------ (700)", f"{stat.filemode(d.stat().st_mode)} ({dm:o})")
    report("private_key", True, "600 on the key, 700 on the folder: ssh itself refuses keys that others can read.")


# ---------------------------------------------------------------- chapter 8: processes

# A test process. It writes down what happens to it: "TERM" when the signal arrives, "saved" when it had the second that it
# needs to put its work away. quick goes at once, slow needs that second, stubborn stays.
HOG = """#!/bin/bash
note() { echo "$1" >> "$NOTES"; }
case "$1" in
  quick) trap 'note TERM; exit 0' TERM ;;
  slow) trap 'trap "" TERM; note TERM; sleep 1; note saved; exit 0' TERM ;;
  stubborn) trap 'note TERM' TERM ;;
esac
while :; do sleep 0.2; done
"""


def stop_hog():
    script = WS / "08-processes/stop.sh"
    if not script.is_file():
        return report("stop_hog", False, "08-processes/stop.sh is missing.")
    d = TMP / "procs"
    d.mkdir(exist_ok=True)
    name = f"hog{random.randint(100, 999)}"
    near = f"{name}-monitor"  # its name contains the other one: pkill and pgrep without -x would match it too
    for n in (name, near):
        (d / n).write_text(HOG)
        (d / n).chmod(0o755)

    def begin(n, how):
        notes = d / f"notes-{how}-{len(STARTED)}"
        notes.write_text("")
        p = subprocess.Popen([str(d / n), how], env={**os.environ, "NOTES": str(notes)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        STARTED.append(p)
        # Collect it the moment it ends, as a shell or systemd does: pgrep still finds a zombie, and stop.sh would wait for it.
        threading.Thread(target=p.wait, daemon=True).start()
        return p, notes

    def stop(n, seconds):
        start = time.time()
        code, _, err = run(["bash", str(script), n], cwd=d, timeout=seconds)
        return code, time.time() - start, err

    (slow, diary), (stubborn, _), (other, _) = begin(name, "slow"), begin(name, "stubborn"), begin(near, "quick")
    time.sleep(0.5)
    code, took, err = stop(name, 15)
    if code is None:
        return report("stop_hog", False, "stop.sh did not finish in 15 seconds. Wait a few seconds, not forever.")
    for p in (slow, stubborn):
        with contextlib.suppress(subprocess.TimeoutExpired):
            p.wait(timeout=2)
    alive = [p for p in (slow, stubborn) if p.poll() is None]
    if code in (-15, -9) or (code in (143, 137) and alive):
        return report("stop_hog", False, "stop.sh stopped itself: its own command line contains the name too. pgrep -f and pkill -f "
                      "match whole command lines; pgrep -x matches the exact process name.")
    if other.poll() is not None:
        return report("stop_hog", False, f"Asked to stop {name}, stop.sh also stopped {near}, a process with another name. Without -x, pkill and pgrep match "
                      "every name that contains the word.", f"{near} still runs", f"{near} was stopped")
    if len(alive) == 2:
        return report("stop_hog", False, "Both test processes are still running." + last_line(err))
    if stubborn in alive:
        return report("stop_hog", False, "The polite process stopped, but one that ignores TERM is still running. After the "
                      "waiting time, send KILL to whatever is left.")
    if slow in alive:
        return report("stop_hog", False, "A process that would have stopped politely is still running.")
    if "TERM" not in diary.read_text():
        return report("stop_hog", False, "Both processes stopped, but nobody asked them first: no TERM signal arrived, so they had no chance to clean up. "
                      "Send TERM first, wait, then KILL what is left.")
    if "saved" not in diary.read_text() or took < 2:
        return report("stop_hog", False, "TERM came first, but KILL followed too soon. A process may need a moment to save its work, so give them up to "
                      "3 seconds before you send KILL.", "up to 3 seconds of waiting", f"about {took:.1f} seconds")
    if took > 6:
        return report("stop_hog", False, "Both processes stopped, but stop.sh waits too long before it sends KILL.", "at most 3 seconds of waiting",
                      f"{took:.0f} seconds")
    # Twice more, where there is little or nothing to wait for.
    quick, _ = begin(name, "quick")
    time.sleep(0.4)
    code, soon, _ = stop(name, 8)
    if code is None or soon > 2.6:
        loose = re.search(r"^[^#\n]*\bpgrep\b(?![^\n;|&]*\s-\w*x)", script.read_text(errors="replace"), re.M)
        return report("stop_hog", False, "stop.sh stops everything, but it waits longer than needed. In the second test the only process went at once after "
                      "TERM, and stop.sh was still waiting. " + (f"Your pgrep has no -x, so it also finds {near}, which is still running." if loose else
                      "Ask again and again whether any are left, as wait_for.sh asks for its file, and stop as soon as none is."),
                      "back in about a second", f"{soon:.1f} seconds")
    code, none, _ = stop(f"none{random.randint(100, 999)}", 8)
    if code is None or none > 2.6:
        return report("stop_hog", False, "When no process has the name, there is nothing to stop and nothing to wait for, and stop.sh still waited.",
                      "back at once", f"{none:.1f} seconds")
    if quick.poll() is None or other.poll() is not None:
        return report("stop_hog", False, f"In the second test, {name} should have stopped and {near} should still run.")
    report("stop_hog", True, f"TERM first, a moment to save their work, and KILL only for the stubborn one. {near}, a name that only looks alike, was left alone.")


def run_background():
    script = WS / "08-processes/start-report.sh"
    if not script.is_file():
        return report("run_background", False, "08-processes/start-report.sh is missing.")
    d = place("08-processes")
    for f in ("report.log", "report.pid", "nohup.out"):
        (d / f).unlink(missing_ok=True)
    # The check's own report: the same as the learner's, and it surely writes to both streams.
    (d / "slow-report.sh").write_text('#!/usr/bin/env bash\necho "Report started"\necho "warning: one dish did not answer" >&2\n'
                                      'sleep 3\necho "Report done"\n')
    (d / "slow-report.sh").chmod(0o755)
    start, code, said = time.time(), None, TMP / "start-report-said.txt"
    with open(said, "w") as f:  # a file, not a pipe: what the report still holds open must not look like waiting
        p = subprocess.Popen(["bash", "start-report.sh"], cwd=d, stdin=subprocess.DEVNULL, stdout=f, stderr=f)
        with contextlib.suppress(subprocess.TimeoutExpired):
            code = p.wait(timeout=8)
    if code is None:
        p.kill()
        p.wait()
    took, err = time.time() - start, said.read_text(errors="replace")
    if code is None or took > 2.5:
        kill_tree_by_cwd(d)
        return report("run_background", False, "start-report.sh waited for the report to finish. An & at the end of a command "
                      "runs it in the background and comes back at once.")
    pidf = d / "report.pid"
    if not pidf.is_file():
        kill_tree_by_cwd(d)
        return report("run_background", False, "There is no report.pid. $! holds the process id of the last background command." + first_line(err))
    try:
        pid = int(pidf.read_text().strip())
    except ValueError:
        kill_tree_by_cwd(d)
        return report("run_background", False, "report.pid should hold just a number, the process id.", "a number", pidf.read_text()[:40])
    if not pid_alive(pid):
        kill_tree_by_cwd(d)
        return report("run_background", False, "The process id in report.pid is not running. Is it the id of slow-report.sh, taken "
                      "with $! right after starting it?")
    cmd, end = "", time.time() + 1.5  # right after the fork, the child still shows its parent's command line
    while time.time() < end and "slow-report" not in cmd:
        try:
            cmd = Path(f"/proc/{pid}/cmdline").read_text().replace("\0", " ")
        except OSError:
            break
        time.sleep(0.1)
    if "slow-report" not in cmd:
        kill_tree_by_cwd(d)
        return report("run_background", False, "The process in report.pid is not slow-report.sh.", "slow-report.sh", cmd[:80])
    ign = int(next((l.split()[1] for l in Path(f"/proc/{pid}/status").read_text().splitlines() if l.startswith("SigIgn:")), "0"), 16)
    if not ign & (1 << (signal.SIGHUP - 1)) and os.getsid(pid) == os.getsid(0):
        kill_tree_by_cwd(d)
        return report("run_background", False, "It runs in the background, but nothing protects it from a hang-up: the process does not ignore "
                      "the HUP signal. Start it with nohup.")
    end = time.time() + 6
    while time.time() < end and "Report done" not in ((d / "report.log").read_text() if (d / "report.log").is_file() else ""):
        time.sleep(0.2)
    log = (d / "report.log").read_text() if (d / "report.log").is_file() else ""
    kill_tree_by_cwd(d)
    if "Report done" not in log:
        return report("run_background", False, "report.log does not have the report's output. Send it there with > report.log 2>&1.",
                      "Report done", log[-80:] or "(empty)")
    if "did not answer" not in log:
        return report("run_background", False, "report.log has the results, but not the problems: the warning went to standard error (stream 2), and that is not "
                      "in the file. In your own terminal it may look right, because there nohup sends stream 2 along by itself. Without a terminal, as "
                      "here, under cron or in a service, it does not. Write 2>&1 after the file name.",
                      "warning: one dish did not answer", log.strip())
    report("run_background", True, "Started in the background, safe from a closed terminal, output in report.log, id in report.pid.")


# ---------------------------------------------------------------- chapter 9: disk full and permissions (the old chapter 2)

def free_disk():
    logs = WS / "09-disk-full/server/var/log/app"
    debug = logs / "debug.log"
    if not logs.is_dir():
        return report("free_disk", False, "The folder server/var/log/app is gone from 09-disk-full. " + rebuild("09"))
    if not debug.exists():
        return report("free_disk", False, "debug.log is gone. On the real server the app still has it open, so deleting it would not free the "
                      "space until a restart; empty it instead. Make an empty one with: touch /workspace/09-disk-full/server/var/log/app/debug.log")
    size = debug.stat().st_size
    if size > 0:
        return report("free_disk", False, "The biggest log is still full.", "debug.log: 0 bytes", f"debug.log: {size} bytes")
    for name, want in SIZES.items():
        f = logs / name
        if not f.is_file() or f.stat().st_size != want:
            return report("free_disk", False, f"{name} was changed too, and only the runaway log should be emptied. " + rebuild("09"),
                          f"{name}: {want} bytes", f"{name}: {f.stat().st_size} bytes" if f.is_file() else f"{name} is gone")
    report("free_disk", True, "debug.log is empty, and the other logs are as they were. On the real server only truncate or > does this: they keep the very file "
           "that the app has open.")


def fix_perms():
    script = WS / "09-disk-full/fix_perms.sh"
    if not script.is_file():
        return report("fix_perms", False, "09-disk-full/fix_perms.sh is missing.")
    text = script.read_text(errors="replace")
    # Fresh server folders with the wrong permissions, plus a script name the learner has not seen. The second folder has a
    # space in its name, which only a quoted "$1" survives.
    for folder in ("srv", "tara server"):
        target = TMP / folder
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree("/lab/files/09-disk-full/server", target, ignore=shutil.ignore_patterns("*.log"))
        (target / "bin/backup.sh").write_text("#!/usr/bin/env bash\necho backup\n")
        for f in target.rglob("*"):
            f.chmod(0o755 if f.is_dir() else 0o644)
        code, _, err = run(["bash", str(script), str(target)], cwd=place("09-disk-full"))
        if code is None:
            return report("fix_perms", False, "fix_perms.sh did not finish in 10 seconds.")
        problem = perms_problem(target, err)
        if problem and not re.search(r"\$(\{?1|\{?@|\*)", re.sub(r"(?m)^\s*#.*", "", text)):
            return report("fix_perms", False, "fix_perms.sh has no commands yet, only comments." if not re.sub(r"(?m)^\s*#.*", "", text).strip() else
                          "fix_perms.sh does not use \"$1\", the server folder that it is given. The check gives it folders of its own, not your practice server." + first_line(err))
        if problem and folder == "tara server":
            return report("fix_perms", False, 'It works for a folder called srv, but not for one called "tara server", with a space in its name: the '
                          'shell splits the name in two. Put quotes around "$1" wherever you use it.' + first_line(err))
        if problem:
            return report("fix_perms", False, *problem)
    report("fix_perms", True, "Scripts run, only their owner can change them, and secrets stay secret. Works on any server folder.")


def perms_problem(target, err):
    """What is still wrong in a server folder after fix_perms.sh: (message, expected, actual), or None."""
    for sh in sorted((target / "bin").glob("*.sh"), key=lambda p: (p.name == "backup.sh", p.name)):  # the scripts the learner knows come first
        mode = sh.stat().st_mode
        if not mode & stat.S_IXUSR:
            why = (" It is a script you have not seen (the check added it): name them with a pattern, not one by one." if sh.name == "backup.sh" else
                   " The * stood inside the quotes, and there it is an ordinary character. Close the quotes before the pattern." if "*.sh': No such file" in err else "")
            return f"bin/{sh.name} is still not executable." + why + first_line(err), "-rwxr-xr-x", stat.filemode(mode)
        if mode & 0o022:
            return (f"bin/{sh.name} runs now, but others may change it too: anyone could put their own commands inside. Add the x, not the w.",
                    "-rwxr-xr-x", stat.filemode(mode))
    mode = (target / "config/secrets.env").stat().st_mode
    if mode & 0o077:
        return "Other users can still get at config/secrets.env." + first_line(err), "-rw-------", stat.filemode(mode)
    if not mode & stat.S_IRUSR or not mode & stat.S_IWUSR:
        return "Now even the owner cannot read and write config/secrets.env.", "-rw-------", stat.filemode(mode)
    if mode & stat.S_IXUSR:
        return "Almost: config/secrets.env is a settings file, not a program, so it needs no x.", "-rw-------", stat.filemode(mode)
    return None


# ---------------------------------------------------------------- chapter 10: scripts

def bash_says(err):
    """The first line in which bash itself complains ("x.sh: line 7: ..."): it names the line and the mistake."""
    line = next((l for l in err.splitlines() if re.search(r": line \d+: |syntax error", l)), "")
    return f' Bash says: "{tidy(line)}".' if line else ""


def bash_slip(text, err):
    """In plain words, what the commonest slips of a first script mean. Empty when it is none of them."""
    if re.search(r": \[\S+: command not found", err):
        return " [ is a command of its own: it needs a space after it, and ] needs one in front of it."
    if "missing `]'" in err:
        return " ] needs a space in front of it."
    if "too many arguments" in err or "binary operator expected" in err or "ambiguous redirect" in err:
        return " The name was split at its spaces: put it in double quotes everywhere."
    spaced = re.search(r"^[ \t]*([A-Za-z_]\w*)([ \t]+=[ \t]*|=[ \t]+)[\"'$\w]", text, re.M)
    if spaced:
        return f" There is a space beside the = after {spaced[1]}: a variable is NAME=value, without spaces."
    return ""


def check_file():
    script = WS / "10-scripts/check_file.sh"
    if not script.is_file():
        return report("check_file", False, "10-scripts/check_file.sh is missing.")
    text = script.read_text(errors="replace")
    d = TMP / "cf"
    d.mkdir(exist_ok=True)
    (d / "star list.txt").write_text("Vega\n")
    (d / "empty captures.csv").write_text("")
    cases = [("star list.txt", "has something in it", 0, "OK: star list.txt", "standard output"),
             ("no such file.txt", "does not exist", 1, "MISSING: no such file.txt", "standard error"),
             ("empty captures.csv", "is empty", 2, "EMPTY: empty captures.csv", "standard error")]
    for name, what, want_code, want_text, stream in cases:
        code, out, err = run(["bash", str(script), name], cwd=d)
        if code is None:
            return report("check_file", False, "check_file.sh did not finish in 10 seconds. Does it wait for input?")
        right, wrong = (out, err) if want_code == 0 else (err, out)
        printed = tidy(" / ".join((out + err).strip().splitlines())) or "(nothing)"
        about = f'"{name}" {what}'
        if want_text not in [l.strip() for l in right.splitlines()]:
            if want_text in [l.strip() for l in wrong.splitlines()]:
                fix = "Results belong on standard output: a plain echo." if want_code == 0 else "Problems belong on standard error: echo ... >&2."
                return report("check_file", False, f"{about}: the message is right, but it went to the wrong stream. {fix}", stream, "the other stream")
            slip = bash_slip(text, err)
            if not slip and want_code == 1 and "EMPTY:" in out + err:
                slip = " -s is false for a missing file too, so ask first whether the file exists."
            return report("check_file", False, f"{about}, and check_file.sh printed something else.{bash_says(err)}{slip}", want_text, printed)
        if want_code and "OK:" in out:
            return report("check_file", False, f"{about}: the right message came, and then the script went on and printed OK as well. exit ends a script "
                          "at once.", want_text, printed)
        if code != want_code:
            return report("check_file", False, f"{about}: the message is right, but the script ended with exit code {code}. The task asks for {want_code}.",
                          f"exit code {want_code}", f"exit code {code}")
    report("check_file", True, "Three cases, three exit codes, errors on standard error, and names with spaces handled.")


def safe_deploy():
    if not (WS / "10-scripts/deploy.sh").is_file():
        return report("safe_deploy", False, "10-scripts/deploy.sh is missing.")
    d = place("10-scripts")
    run(["bash", "/lab/setup/10.sh"], cwd=d)  # a fresh build.sh, site and live, whatever the learner did with theirs
    env = {k: v for k, v in os.environ.items() if k not in ("TARGET", "BUILD_FAILS")}

    def deploy(**settings):
        try:
            p = subprocess.run(["bash", "deploy.sh"], cwd=d, env={**env, **settings}, capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return None, "", ""
        return p.returncode, p.stdout, p.stderr

    code, out, err = deploy(TARGET="live", BUILD_FAILS="1")
    if code is None:
        return report("safe_deploy", False, "deploy.sh did not finish in 10 seconds.")
    if (d / "live/site").exists():
        return report("safe_deploy", False, "The build failed, and deploy.sh still copied the site. It has to stop at the first command that fails." + bash_says(err),
                      "nothing copied", tidy(" / ".join((out + err).strip().splitlines())))
    if "Deployed" in out:
        return report("safe_deploy", False, "The build failed and nothing was copied, but deploy.sh still said Deployed.", "no Deployed", out.strip()[:120])
    if code == 0:
        return report("safe_deploy", False, "When the build fails, deploy.sh stops, but with exit code 0: whoever ran it believes that all went well.",
                      "an exit code that is not 0", "exit code 0")
    # A recording rm first on the PATH: it only notes what it was asked to delete, so we can see whether the script
    # reached the rm line with an empty TARGET (rm -rf /site, the Steam accident).
    spy = TMP / "spy"
    spy.mkdir(exist_ok=True)
    (spy / "rm").write_text(f'#!/bin/sh\necho "$@" >> {spy}/rm.log\n')
    (spy / "rm").chmod(0o755)
    for start, settings, cure in (
            ("Without TARGET", {}, "It has to stop before a line uses TARGET."),
            ("With an empty TARGET (TARGET= bash deploy.sh)", {"TARGET": ""},
             "A variable that exists but holds nothing is no error for set -u: it needs a guard of its own.")):
        (spy / "rm.log").unlink(missing_ok=True)
        code, out, err = deploy(**settings, PATH=f"{spy}:{env.get('PATH', '')}")
        asked = (spy / "rm.log").read_text() if (spy / "rm.log").is_file() else ""
        if any(re.fullmatch(r"/+(site)?/*", word) for word in asked.split()):
            return report("safe_deploy", False, f"{start}, deploy.sh still ran rm {asked.split(chr(10))[0]} at the very top of the disk. (Check only wrote it down, "
                          f"nothing was deleted.) {cure}", "no rm at all", "rm " + asked.split("\n")[0])
        if code == 0 and "Deployed" not in out:
            return report("safe_deploy", False, f"{start}, deploy.sh stops, but with exit code 0: whoever ran it believes that all went well.",
                          "an exit code that is not 0", "exit code 0")
        if code == 0 or "Deployed" in out:
            return report("safe_deploy", False, f"{start}, deploy.sh did not refuse to run. When nobody says where to deploy, it should stop with a message.",
                          "an exit code that is not 0", f"exit code {code}, {out.strip().splitlines()[-1][:80] if out.strip() else 'no message'}")
    (d / "live/site").mkdir(parents=True, exist_ok=True)
    (d / "live/site/old-page.html").write_text("last week\n")
    code, out, err = deploy(TARGET="live")
    if code != 0 or not (d / "live/site/index.html").is_file():
        return report("safe_deploy", False, "Now a normal deploy fails too: TARGET=live bash deploy.sh should copy the site." + (bash_says(err) or last_line(err)),
                      "exit code 0, and live/site/index.html", f"exit code {code}")
    if (d / "live/site/old-page.html").exists():
        return report("safe_deploy", False, "A normal deploy copies the new site, but a page of the old one is still there. Keep the line that removes the old site first.",
                      "only the new pages", "old-page.html is still in live/site")
    report("safe_deploy", True, "It stops at the first failure, refuses to run without a TARGET, and still deploys when all is well.")


# ---------------------------------------------------------------- chapter 11: loops

def rename_photos():
    d = WS / "11-loops/photos"
    if not d.is_dir():
        return report("rename_photos", False, "The photos folder is gone from 11-loops. " + rebuild("11"))
    want = {f"sky-{n:04d}.jpg": f"photo {n:04d}\n" for n in range(1, 13)}
    got = {p.name: p.read_text(errors="replace") for p in d.iterdir() if p.is_file()}
    if got == want:
        return report("rename_photos", True, "Twelve photos renamed by one loop. A thousand would take the same loop.")
    names, first = sorted(got), sorted(want)[:3] + ["..."]
    left = [n for n in names if n.startswith("IMG_")]
    outside = sorted(p.name for p in (WS / "11-loops").iterdir() if p.is_file() and re.match(r"(sky-|IMG_)", p.name))
    if outside and len(got) + len(outside) <= 12:
        return report("rename_photos", False, f"{len(outside)} photos left the photos folder and are in 11-loops now: mv puts a file where its new name says, so the "
                      f"new name needs the folder in front too. Bring them back with: mv {outside[0][:4]}* photos/", "photos/sky-0001.jpg ...", outside[:3])
    if len(got) < 12:
        return report("rename_photos", False, "Some photos are gone: when two get the same new name, the second mv writes over the first. " + rebuild("11"),
                      "12 photos", f"{len(got)}: {', '.join(names[:3])}")
    if left and set(want) <= set(got):
        return report("rename_photos", False, f"The twelve new names are there, and {len(left)} old ones beside them: cp makes a second file, mv renames the first. Remove the "
                      "old ones with: rm photos/IMG_*", first, left[:3])
    if len(left) == 12:
        return report("rename_photos", False, "The photos still have their camera names. One loop over the names that begin with IMG_ can change them all.",
                      first, left[:3])
    if left:
        return report("rename_photos", False, f"{len(left)} photos still have their camera names.", first, left[:3])
    if set(got) == set(want):
        return report("rename_photos", False, "The names are right, but some photos ended up with another photo's contents. " + rebuild("11"))
    slip = ("The number is right, but the ending is still the camera's: .JPG should become .jpg." if {n.lower() for n in names} == set(want) and not any(".JPG.jpg" in n for n in names) else
            "The old ending is still in the name: cut .JPG off the end before you add .jpg." if any(n.count(".") > 1 for n in names) else
            "The camera's IMG_ is still in the names: cut it off the front." if any("IMG_" in n for n in names) else
            "photos should hold sky-0001.jpg to sky-0012.jpg, and nothing else: the number kept, .jpg in small letters.")
    report("rename_photos", False, slip, first, names[:3])


def daily_report():
    if not (WS / "11-loops/report.sh").is_file():
        return report("daily_report", False, "11-loops/report.sh is missing.")
    home = place("11-loops")
    d = TMP / "captures-hidden"
    d.mkdir(exist_ok=True)
    rnd = random.Random(7)
    want = []
    for day in (3, 5, 9, 11):
        n = rnd.randint(50, 400)
        (d / f"captures-2026-12-{day:02d}.csv").write_text("capture_id,dish,target\n" + "".join(f"{i},dish-1,Jupiter\n" for i in range(n)))
        want.append(f"2026-12-{day:02d} {n}")
    (d / "notes.txt").write_text("not a captures file\n")
    (d / "dishes.csv").write_text("dish,diameter_m\ndish-1,12\ndish-2,12\ndish-3,9\n")
    code, out, err = run(["bash", "report.sh", str(d)], cwd=home)
    if code is None:
        return report("daily_report", False, "report.sh did not finish in 10 seconds.")
    got = [" ".join(l.split()) for l in out.strip().splitlines()]
    if got == want:
        return report("daily_report", True, "Right for a folder it had never seen: one line per day, headers not counted.")
    if not got:
        return report("daily_report", False, "report.sh printed nothing." + (bash_says(err) or last_line(err)))
    shown = [tidy(g) for g in got[:6]]
    first, last = [g.split()[0] for g in got], [g.split()[-1] for g in got]
    numbers = [w.split()[1] for w in want]
    _, own, _ = run(["bash", "report.sh", "captures"], cwd=home)
    if any("*" in g for g in got):
        slip = ("The * was taken as a plain star. Inside quotes the shell does not expand it: put only \"$1\" in quotes, and the pattern after them."
                if re.search(r"""["'][^"'\n]*\*[^"'\n]*["']""", (home / "report.sh").read_text(errors="replace")) else "The pattern matched no file in the folder it was given.")
    elif own.strip() and [" ".join(l.split()) for l in own.strip().splitlines()] == got:
        slip = "report.sh prints the same whatever folder it is given: it reads your captures folder by name. Use \"$1\", the folder the script is given."
    elif first == [w.split()[0] for w in want] and last == [str(int(n) + 1) for n in numbers]:
        slip = "Each count is one too high: the header line is not a capture."
    elif last == numbers and len(got[0].split()) == 2:
        slip = "The counts are right. The first word on each line should be only the date: cut off what is before and after it."
    elif sorted(got) == sorted(want):
        slip = "The right lines, but not oldest first."
    elif any("notes" in g or "dishes" in g for g in got) or len(got) > len(want):
        slip = "There is a line too many: only files called captures-DATE.csv count, and this folder holds a dishes.csv and a notes.txt too."
    else:
        slip = "On a folder you have not seen, report.sh printed something else."
    report("daily_report", False, slip + bash_says(err), want, shown)


# ---------------------------------------------------------------- chapter 12: the environment

def env_defaults():
    script = WS / "12-environment/start.sh"
    if not script.is_file():
        return report("env_defaults", False, "12-environment/start.sh is missing.")
    base = {k: v for k, v in os.environ.items() if k not in ("PORT", "APP_ENV")}
    cases = [({}, "8080", "development"), ({"PORT": "9000"}, "9000", "development"),
             ({"PORT": "8443", "APP_ENV": "production"}, "8443", "production"), ({"APP_ENV": "staging"}, "8080", "staging")]
    for extra, port, mode in cases:
        try:
            p = subprocess.run(["bash", str(script)], env={**base, **extra}, capture_output=True, text=True, timeout=5, cwd=TMP, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return report("env_defaults", False, "start.sh did not finish in 5 seconds.")
        want, got = f"Starting Tara on port {port} in {mode} mode", p.stdout.strip()
        if got != want:
            setting = " and ".join(f"{k}={v}" for k, v in extra.items()) + " set" if extra else "neither variable set"
            slip = ("It printed the $ signs themselves: single quotes keep a text as it is, double quotes fill the values in." if "$" in got else
                    "It printed nothing yet." if not got else
                    "It printed a default although the real value was set. Does the script give the variable a value of its own?"
                    if extra and got == "Starting Tara on port 8080 in development mode" else
                    "A value is missing where a default should stand." + (" Between the name and its default stand two signs, a colon and a minus."
                        if re.search(r"\$\{\w+:[^-=?+]", script.read_text(errors="replace")) else "")
                    if not extra and re.search(r"port\s+in|in\s+mode", got) else
                    "It printed something else.")
            return report("env_defaults", False, f"With {setting}: {slip}{bash_says(p.stderr)}", want, got[:120] or "(nothing)")
    report("env_defaults", True, "Right with and without each variable: defaults when unset, the real value when set.")


def path_tool():
    tool = WS / "12-environment/bin/tara-status"
    if not tool.is_file():
        return report("path_tool", False, "bin/tara-status is gone from 12-environment. " + rebuild("12"))
    if not mode_of(tool) & stat.S_IXUSR:
        return report("path_tool", False, "bin/tara-status is not executable yet, so it cannot run as a command (chapter 7).", "-rwxr-xr-x",
                      stat.filemode(tool.stat().st_mode))
    if not (WS / "12-environment/env.sh").is_file():
        return report("path_tool", False, "12-environment/env.sh is missing.")
    # Exactly what the task says: source env.sh in the chapter's folder, cd /, tara-status. PATH before it: a learner's own.
    home, old, bin_dir = place("12-environment"), "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "/workspace/12-environment/bin"
    probe = 'source env.sh; /usr/bin/printf "@@PATH %s\\n" "$PATH"; cd /; tara-status; ls / > /dev/null && echo LS-WORKS'
    p = subprocess.run(["bash", "--noprofile", "--norc", "-c", probe], capture_output=True, text=True, timeout=5, cwd=home, stdin=subprocess.DEVNULL,
                       env={"HOME": "/home/learner", "LANG": "C.UTF-8", "PATH": old})
    path = next((l[7:] for l in p.stdout.splitlines() if l.startswith("@@PATH ")), "")
    folders = [f.rstrip("/") for f in path.split(":")]
    said = bash_says("\n".join(l for l in p.stderr.splitlines() if l.startswith("env.sh")))
    if "LS-WORKS" not in p.stdout:
        return report("path_tool", False, "After source env.sh, ordinary commands like ls stopped working: " + (
                      "the list holds the word $PATH itself, because single quotes keep it as it is. Use double quotes." if "$PATH" in path else
                      "the old PATH was replaced. Add your folder in front of $PATH, keeping the rest."), "your folder, then the old PATH", f"PATH={path}"[:120])
    if "Crab Nebula" not in p.stdout:
        slip = ("The PATH has only the relative name bin, which means another folder as soon as you cd away. It needs the full path, starting with /."
                if any(f in ("bin", "./bin") for f in folders) else
                "~ is not your workspace: write the folder's full path, starting with /workspace." if any("12-environment" in f and not f.startswith("/workspace") for f in folders) else
                "PATH has the file tara-status itself. It lists folders: name the bin folder." if any(f.endswith("tara-status") for f in folders) else
                "PATH needs the full path of the bin folder, starting with /.")
        return report("path_tool", False, "After source env.sh, tara-status is still not found from another folder. " + slip + said,
                      f"PATH={bin_dir}:...", f"PATH={path}"[:120])
    lost = [f for f in old.split(":") if f not in folders]
    if lost:
        return report("path_tool", False, f"tara-status works, but some of the old list is gone: {', '.join(lost)}. Put your folder in front of $PATH, so that all the rest stays.",
                      "your folder, then the old PATH", f"PATH={path}"[:120])
    if folders[0] != bin_dir:
        return report("path_tool", False, "tara-status works, but its folder is not the first in the list. The task asks for the front: there, your own version of a command wins.",
                      f"PATH={bin_dir}:...", f"PATH={path}"[:120])
    report("path_tool", True, "tara-status runs from any folder, and every other command still works.")


# ---------------------------------------------------------------- chapter 13: networking

SLOW = 8  # seconds the check's slow service takes to answer


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(SLOW)
        code = 200 if self.path in ("/health", "/slow") else 500 if self.path == "/broken" else 404
        try:
            self.send_response(code)
            self.end_headers()
            self.wfile.write(b"ok\n" if code == 200 else b"no\n")
        except OSError:  # the client gave up waiting, which is right
            pass

    def log_message(self, *args):
        pass


def health_check():
    if not (WS / "13-networking/health.sh").is_file():
        return report("health_check", False, "13-networking/health.sh is missing.")
    d = place("13-networking")
    text = (d / "health.sh").read_text(errors="replace")
    port = free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    closed = free_port()
    cases = [(f"http://127.0.0.1:{port}/health", 0, "UP", "a healthy service"),
             (f"http://127.0.0.1:{port}/broken", 1, "DOWN", "a service that answers 500"),
             (f"http://127.0.0.1:{closed}/health", 1, "DOWN", "a port where nothing listens"),
             (f"http://127.0.0.1:{port}/slow", 1, "DOWN", f"a service that takes {SLOW} seconds")]
    try:
        for url, want_code, want_text, what in cases:
            start = time.time()
            code, out, err = run(["bash", "health.sh", url], cwd=d, timeout=SLOW + 7)
            took, out = time.time() - start, out.strip()
            if code is None:
                return report("health_check", False, f"For {what}, health.sh did not finish in {SLOW + 7} seconds. Does it use \"$1\", and does curl have a time limit?")
            want, got = f"{want_text}, exit code {want_code}", f"{tidy(' / '.join(out.splitlines()))[:60] or '(nothing)'}, exit code {code}"
            if out == want_text and code == want_code:
                if took > 5:
                    return report("health_check", False, f"For {what}, health.sh says DOWN, but only after {took:.0f} seconds. The task gives an answer 3 seconds.",
                                  "at most 3 seconds of waiting", f"{took:.0f} seconds")
                continue
            if out == want_text:
                slip = f"the word is right, {want_text}, but the script ended with exit code {code}. The task asks for {want_code}."
            elif not out and code == 7 and re.search(r"set\s+-\w*e|errexit", text):
                slip = ("it printed nothing and ended with 7. That is strict mode: curl fails (exit code 7), and set -e ends the script right there, before your if. "
                        "Put || true behind the line with curl, and it goes on.")
            elif not out:
                slip = "it printed nothing." + (bash_says(err) or last_line(err))
            elif want_text == "UP" and out == "DOWN" and "curl" in text and not re.search(r"-\w*o\b|--output|-\w*f|--fail|-I|--head", text):
                slip = "it said DOWN. Is the body of the answer in your variable too? -o /dev/null throws it away, so that only the status code is left."
            elif out == "UP" and "500" in what:
                slip = "it said UP. curl itself is content with any answer, so its exit code does not help here: look at the status code."
            elif out == "UP" and "seconds" in what:
                slip = "it said UP" + (". --connect-timeout only limits how long curl may take to connect; the wait for the answer needs --max-time." if "--connect-timeout" in text and
                                       "--max-time" not in text else ". A slow answer is a kind of DOWN: give curl a time limit.")
            else:
                slip = "it gave something else." + bash_says(err)
            return report("health_check", False, f"For {what}: {slip}", want, got)
    finally:
        srv.shutdown()
        kill_tree_by_cwd(d)
    report("health_check", True, "UP for a healthy service; DOWN for an error, a closed port and a slow answer.")


def fetch_tonight():
    f, source = WS / "13-networking/tonight-fetched.json", WS / "13-networking/tonight.json"
    if not f.is_file():
        return report("fetch_tonight", False, "There is no tonight-fetched.json in 13-networking yet.")
    if not source.is_file():
        return report("fetch_tonight", False, "tonight.json, the file the app reads, is gone from 13-networking. " + rebuild("13"))
    text, disk = f.read_text(errors="replace"), source.read_text(errors="replace")
    if text == disk:
        return report("fetch_tonight", False, "This is a copy of tonight.json, the file that the app reads. The task asks for what the running app answers at /tonight, "
                      "which is written a little differently.", "the answer to curl", "the same bytes as tonight.json")
    want = json.loads(disk)
    try:
        got = json.loads(text)
    except ValueError:
        slip = ("It is empty: curl got no answer. Is the app running? ss -ltnp shows it. Start it, then fetch again." if not text.strip() else
                "It has the HTTP headers too: curl -i shows them, plain curl does not." if text.startswith("HTTP/") else
                "It holds the app's error page: look at the address, it should end in /tonight." if "Error response" in text else
                "It holds the answer to /health. The plan is at /tonight." if text.strip() == "ok" else
                "curl's progress table is in it too: send only its standard output into the file, with >." if "% Total" in text else
                "It should hold exactly what the app sends.")
        return report("fetch_tonight", False, "tonight-fetched.json is not the JSON the app sends. " + slip, "{ ... }", text[:80] or "(an empty file)")
    if got != want:
        return report("fetch_tonight", False, "tonight-fetched.json is JSON, but not the plan from /tonight.", json.dumps(want, ensure_ascii=False)[:120], json.dumps(got, ensure_ascii=False)[:120])
    exact = text == json.dumps(want, indent=2) + "\n"
    report("fetch_tonight", True, "Fetched from the running app over HTTP" + (", on port 8080, byte for byte." if exact else ": tonight's plan, complete."))


# ---------------------------------------------------------------- chapter 14: services and cron

def read_unit(text):
    """{section: [(key, value), ...]} the way systemd reads it: # and ; start a comment line, a \\ at the end joins lines."""
    sections, name = {}, None
    for line in re.sub(r"\\\n", " ", text).splitlines():
        line = line.strip()
        if not line or line[0] in "#;":
            continue
        if re.fullmatch(r"\[[^\]]+\]", line):
            name = line[1:-1]
            sections.setdefault(name, [])
        elif "=" not in line:
            raise ValueError(f"this line is neither a [Section] nor Key=value: {line[:80]}")
        elif name is None:
            raise ValueError(f"this line stands before the first [Section]: {line[:80]}")
        else:
            key, value = line.split("=", 1)
            sections[name].append((key.strip(), value.strip()))
    return sections


UNIT = [  # section, key, is this value right?, what the task asks for
    ("Unit", "Description", lambda v: v != "", "a Description of your choice"),
    ("Unit", "After", lambda v: "network.target" in v.split(), "the app starts after network.target"),
    ("Service", "User", lambda v: v == "tara", "it runs as the user tara, never as root"),
    ("Service", "WorkingDirectory", lambda v: v.rstrip("/") == "/srv/tara", "it runs in the folder /srv/tara"),
    ("Service", "Environment", lambda v: "APP_ENV=production" in re.sub("[\"']", "", v).split(), "APP_ENV is set to production"),
    ("Service", "ExecStart", lambda v: v.split() == ["/usr/bin/python3", "/srv/tara/server.py", "8080"], "the command, with full paths and the port"),
    ("Service", "Restart", lambda v: v in ("on-failure", "always"), "it is started again when it fails"),
    ("Install", "WantedBy", lambda v: "multi-user.target" in v.split(), "multi-user.target wants it, so it starts at boot"),
]


def unit_file():
    f = WS / "14-services/tara.service"
    if not f.is_file():
        return report("unit_file", False, "14-services/tara.service is missing.")
    try:
        unit = read_unit(f.read_text(errors="replace"))
    except ValueError as e:
        return report("unit_file", False, f"tara.service cannot be read as a unit file: {e}")
    if not unit:
        return report("unit_file", False, "tara.service has no settings yet, only comments.")
    for section in ("Unit", "Service", "Install"):
        if section not in unit:
            near = next((s for s in unit if s.lower() == section.lower()), None)
            return report("unit_file", False, f"tara.service has no [{section}] section." + (f" systemd is strict about capital letters: you wrote [{near}]." if near else ""))
    for section, key, right, what in UNIT:
        values = [v for k, v in unit[section] if k == key]
        if any(right(v) for v in values):
            if key == "ExecStart" and len(values) > 1:
                return report("unit_file", False, "There is more than one ExecStart line. A service like this has exactly one.", "1 line", f"{len(values)} lines")
            continue
        elsewhere = next((s for s, pairs in unit.items() if s != section and any(k == key for k, _ in pairs)), None)
        near = next((k for k, _ in unit[section] if k.lower() == key.lower() and k != key), None)
        if not values and elsewhere:
            return report("unit_file", False, f"{key}= stands in [{elsewhere}], where systemd ignores it. It belongs in [{section}].", f"[{section}]", f"[{elsewhere}]")
        if not values and near:
            return report("unit_file", False, f"systemd is strict about capital letters: it does not know {near}=, only {key}=.", f"{key}=", f"{near}=")
        if not values:
            return report("unit_file", False, f"[{section}] has no {key}= line yet. The task: {what}.", f"{key}=...", "(no such line)")
        slip = ""
        if "#" in values[0]:
            slip = " A comment needs a line of its own: here it became part of the value."
        elif key == "ExecStart" and re.search(r"[|<>]|&&|\s&$", values[0]):
            slip = " No shell reads this line, so signs like >> and | and & do nothing here: they would only be handed to the program as words. Leave them out. What the app prints goes into the journal."
        elif key == "ExecStart" and "8080" not in values[0]:
            slip = " The port is missing at the end."
        elif key == "ExecStart":
            slip = " Give both the program and the script with their full paths, as in the task's table."
        return report("unit_file", False, f"{key}= is there, but not with the value the task asks for: {what}.{slip}", "see the task's table", f"{key}={values[0]}"[:120])
    report("unit_file", True, "A unit systemd would accept: who, where, how, restart on failure, and start at boot.")


NAMES = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6, "jan": 1, "feb": 2, "mar": 3, "apr": 4,
         "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}


def cron_field(text, lo, hi):
    out = set()
    for part in text.lower().split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/", 1)
            step = int(s)
        if part == "*":
            a, b = lo, hi
        elif "-" in part:
            a, b = (NAMES[x] if x in NAMES else int(x) for x in part.split("-", 1))
        else:
            a = b = NAMES[part] if part in NAMES else int(part)
        if step < 1 or not lo <= a <= b <= hi:
            raise ValueError(part)
        out |= set(range(a, b + 1, step))
    return {0 if (hi == 7 and v == 7) else v for v in out}


def cron_times(fields):
    """(minutes, hours, days) of a crontab line; days are the dates of two years on which it runs. As cron does it: when both
    day fields are restricted, one match is enough."""
    minutes, hours, days, months = (cron_field(f, *r) for f, r in zip(fields, ((0, 59), (0, 23), (1, 31), (1, 12))))
    weekdays, either = cron_field(fields[4], 0, 7), not fields[2].startswith("*") and not fields[4].startswith("*")
    runs = set()
    for n in range(731):
        d = date(2027, 1, 1) + timedelta(days=n)
        by_date, by_weekday = d.day in days, (d.weekday() + 1) % 7 in weekdays
        if d.month in months and ((by_date or by_weekday) if either else (by_date and by_weekday)):
            runs.add(d)
    return minutes, hours, runs


def cron_lines():
    f = WS / "14-services/crontab.txt"
    if not f.is_file():
        return report("cron_lines", False, "14-services/crontab.txt is missing.")
    always = {date(2027, 1, 1) + timedelta(days=n) for n in range(731)}
    want = {
        "/srv/tara/backup.sh": (({30}, {2}, always), "every day at 02:30"),
        "/srv/tara/report.sh": (({0}, {9}, {d for d in always if d.weekday() == 0}), "every Monday at 09:00, and at no other time"),
        "/srv/tara/health.sh": ((set(range(0, 60, 5)), set(range(24)), always), "every 5 minutes"),
    }
    jobs = {}
    for line in f.read_text(errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or re.match(r"[A-Za-z_]\w*\s*=", line):  # a comment, or a setting like PATH=...
            continue
        parts = line.split(None, 5)
        if len(parts) < 6 or not re.match(r"[\d*]", parts[0]):
            return report("cron_lines", False, "A job needs five time fields and then the command, and this line has something else.", "minute hour day month weekday command", line[:80])
        try:
            when = cron_times(parts[:5])
        except (ValueError, KeyError):
            return report("cron_lines", False, "One of the five time fields of this line is not something cron understands.", "numbers in the field's range, *, */N, a-b or a,b", line[:80])
        words = parts[5].split()
        named = [w for w in words if w in want]
        if not named:
            short = next((w for w in words if any(w.endswith(cmd.rsplit("/", 1)[1]) for cmd in want)), None)
            if short:
                return report("cron_lines", False, f"cron does not start in the script's folder, so {short} is not found. Write its full path, starting with /srv/tara/.", "/srv/tara/...", line[:80])
            return report("cron_lines", False, "This line runs none of the three scripts of the task.", ", ".join(want), line[:80])
        if not words[0].startswith("/") and words[0] not in ("bash", "sh", "cd", "nice", "timeout", "flock", "env", "exec"):  # like the user's name in /etc/crontab
            return report("cron_lines", False, f"After the five time fields comes the command. cron would try to run a program called {words[0]} here.", named[0], line[:80])
        jobs.setdefault(named[0], []).append((when, line))
    if not jobs:
        return report("cron_lines", False, "crontab.txt has no jobs yet, only comments.")
    for cmd, (when, schedule) in want.items():
        if cmd not in jobs:
            return report("cron_lines", False, f"There is no line that runs {cmd} yet.", schedule, "(no such line)")
        if len(jobs[cmd]) > 1:
            return report("cron_lines", False, f"There are {len(jobs[cmd])} lines for {cmd}: cron would run it on every one of these schedules. Keep only the right one.", "1 line", f"{len(jobs[cmd])} lines")
        got, line = jobs[cmd][0]
        if got != when:
            slip = ""
            if (got[0], got[1]) == (when[1], when[0]):
                slip = " Minute comes first, then hour."
            elif cmd.endswith("health.sh") and got[0] == {5}:
                slip = " A plain 5 in the minute field means at minute 5 of every hour."
            elif cmd.endswith("report.sh") and got[2] == always and line.split()[2] != "*":
                slip = " When both day fields are filled in, cron runs the job if either of them matches. Leave the day of the month as a star."
            elif cmd.endswith("report.sh") and got[2] != when[2]:
                slip = " Look at the last time field, the day of the week: Sunday is 0."
            return report("cron_lines", False, f"{cmd} would run at the wrong times. The task: {schedule}.{slip}", schedule, line[:80])
    if not f.read_text(errors="replace").endswith("\n"):
        return report("cron_lines", False, "Your three schedules are right. One thing is missing: the last line of the file does not end with Enter, and cron refuses such a "
                      "file. Put the cursor at the very end, press Enter and save.", "Enter at the end of the last line", "nothing after the last word")
    report("cron_lines", True, "Three schedules cron will understand: daily, weekly and every five minutes.")


# ---------------------------------------------------------------- chapter 15: capstone

APP_PORT = 8090
CRON_ENV = {"HOME": "/home/learner", "PATH": "/usr/bin:/bin", "SHELL": "/bin/sh", "LANG": "C.UTF-8"}
LOG_LINE = r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} restarted the app"


def app_pids():
    """The running copies of the app (python3 server.py) that work in this check's copy of the folder."""
    pids = []
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                if "server.py" in (p / "cmdline").read_text() and os.readlink(p / "cwd").startswith(str(LAB)) and pid_alive(int(p.name)):
                    pids.append(int(p.name))
            except OSError:
                pass
    return sorted(pids)


def longest_request():
    """For how many seconds has the oldest curl (or wget) been waiting for its answer?"""
    now, tick, longest = float(Path("/proc/uptime").read_text().split()[0]), os.sysconf("SC_CLK_TCK"), 0
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                name, rest = (p / "stat").read_text().split("(", 1)[1].rsplit(")", 1)
                if name in ("curl", "wget"):
                    longest = max(longest, now - int(rest.split()[19]) / tick)
            except (OSError, IndexError, ValueError):
                pass
    return longest


def stop_app():
    for pid in app_pids():
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    end = time.time() + 3
    while app_pids() and time.time() < end:
        time.sleep(0.05)


def answers(seconds):
    """Does /health answer ok within so many seconds?"""
    end = time.time() + seconds
    while True:
        if http_get(f"http://127.0.0.1:{APP_PORT}/health", timeout=2) == (200, "ok\n"):
            return True
        if time.time() > end:
            return False
        time.sleep(0.2)


def start_app(d):
    """Run the learner's app/start.sh in the copy, as an operator would: ./start.sh. Returns what is still wrong, or None."""
    log = d / "app/logs/app.log"
    if log.is_file():
        log.unlink()
    code, out, err = run(["bash", "-c", "./start.sh"], cwd=d / "app", timeout=8)
    if code is None:
        return "start.sh did not come back. The app should start in the background."
    if code == 126 or re.search(r"start\.sh: Permission denied", err):
        return ("./start.sh says Permission denied: start.sh cannot be run as a program yet. Does ls -l show an x for it? (bash start.sh does not need the x, "
                "but the deploy runs ./start.sh.)")
    if "logs/app.log: No such file or directory" in err:
        return f"start.sh runs now, good. But it says: {tidy(err.strip().splitlines()[0])}. Read it slowly: what is missing?"
    if not answers(5):
        tail = [l for l in log.read_text(errors="replace").splitlines() if l.strip()][-1:] if log.is_file() else []
        if tail:
            return f"start.sh runs, and logs/app.log is written, good. But the app stops right after its start. The last line of its log: {tidy(tail[0])}"
        return "start.sh ran, but nothing answers on port 8090." + (bash_says(err) or last_line(err))
    return None


def capstone_fix():
    app = WS / "15-capstone/app"
    for name in ("start.sh", "server.py", "app.env", "tonight.json"):
        if not (app / name).is_file():
            return report("capstone_fix", False, f"app/{name} is gone. " + rebuild("15") + " (After that, start again with the first problem.)")
    run(["bash", "/lab/setup/15.sh"], cwd=LAB)
    original = (LAB / "15-capstone/app/server.py").read_text()
    d = place("15-capstone")
    try:
        problem = start_app(d)
        if problem:
            return report("capstone_fix", False, problem)
        status, body = http_get(f"http://127.0.0.1:{APP_PORT}/tonight")
        if status != 200 or "Crab Nebula" not in body:
            return report("capstone_fix", False, "The app answers, but /tonight does not give tonight's plan, with the Crab Nebula in it.", "200, and the plan", f"{status}, {body.strip()[:80] or '(nothing)'}")
    finally:
        stop_app()
        kill_tree_by_cwd(LAB)
    if (app / "server.py").read_text(errors="replace") != original:
        return report("capstone_fix", False, "The app answers, but server.py was changed. The code was fine all the time: the server around it was broken. " + rebuild("15"),
                      "server.py as it was", "a changed server.py")
    for p in [app, *sorted(app.rglob("*"))]:
        if not p.is_symlink() and mode_of(p) & 0o002:
            return report("capstone_fix", False, f"The app is back, but now everyone on the server may change {p.relative_to(WS / '15-capstone')}: the last w (chapter 7). "
                          "Give only what is needed: an x for the script, an r for the file.", "no w for others", stat.filemode(p.stat().st_mode))
    report("capstone_fix", True, "The observatory is back on the air: ./start.sh works and /tonight answers.")


def capstone_watch():
    script = WS / "15-capstone/watchdog.sh"
    if not script.is_file():
        return report("capstone_watch", False, "15-capstone/watchdog.sh is missing.")
    text = script.read_text(errors="replace")
    if not [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]:
        return report("capstone_watch", False, "watchdog.sh has no commands yet, only comments.")
    d = place("15-capstone")
    old = "2026-11-22 03:10:00 restarted the app\n"
    log = d / "watchdog.log"

    def fail(message, expected=None, actual=None):
        report("capstone_watch", False, message, expected, actual)

    def watchdog(seconds):
        """Run it as cron would: another folder, almost no environment. (exit code or None, its errors; after a timeout: does a request in it wait without a limit?)"""
        errors = TMP / "watchdog-errors.txt"
        with open(errors, "w") as f:
            p = subprocess.Popen(["bash", str(d / "watchdog.sh")], cwd="/", env=CRON_ENV, stdout=subprocess.DEVNULL, stderr=f, stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            code = p.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            endless = longest_request() > 7
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
            p.wait()
            return None, endless
        return code, errors.read_text(errors="replace")

    def new_lines():
        """What watchdog.log holds beyond the line that was there before; None when that line is gone."""
        now = log.read_text(errors="replace") if log.is_file() else ""
        return now[len(old):].strip().splitlines() if now.startswith(old) else None

    def seen(lines):
        """new_lines() for the learner's eyes."""
        return "last night's line is gone" if lines is None else [line[:80] for line in lines[:3]] or "no new line"

    early = (" Did the script ask /health too early? The app needs a moment to start: ask a few times, a second apart." if "health" in text.split("start.sh")[-1] else "")

    try:
        if start_app(d) is not None:
            return fail("Fix the app first (the task before this one): the watchdog brings it back with start.sh.")
        # 1. The app has stopped, and the log already holds a line of last night.
        stop_app()
        log.write_text(old)
        code, err = watchdog(25)
        if code is None:
            return fail("With the app stopped, watchdog.sh did not finish in 25 seconds.")
        if not answers(5):
            return fail("With the app stopped, watchdog.sh did not bring it back. (Check ran it from another folder, as cron does.)" + (bash_says(err) or last_line(err)))
        added = new_lines()
        if added is None:
            return fail("The line of last night is gone from watchdog.log: > empties a file before it writes. >> adds at the end.", "the old line, then the new one",
                        (log.read_text(errors="replace").strip()[:120] if log.is_file() else "") or "(empty)")
        if not added:
            slip = " It went into app/watchdog.log instead." if (d / "app/watchdog.log").is_file() else last_line(err) if "watchdog.log" in err else early
            return fail("The app is back, but there is no new line in 15-capstone/watchdog.log." + slip, "1 new line", "no new line")
        if len(added) > 1:
            return fail("One restart, one line: watchdog.sh added more than that.", "1 new line", added[:3])
        if not re.fullmatch(LOG_LINE, added[0].strip()):
            return fail("The new line should be the date, the time, and the words: date '+%Y-%m-%d %H:%M:%S' prints the first two.", "YYYY-MM-DD HH:MM:SS restarted the app", added[0][:80])
        # 2. The app is healthy: nothing at all may happen.
        before = app_pids()
        log.write_text(old)
        code, err = watchdog(15)
        if app_pids() != before:
            return fail("The app was healthy, and watchdog.sh started it again anyway. When /health answers, it should do nothing at all.", "the same process as before", "another one")
        if new_lines() != []:
            return fail("The app was healthy, and watchdog.sh wrote to watchdog.log all the same. When /health answers, it should do nothing at all.", "no new line", seen(new_lines()))
        # 3. The app is frozen: it runs, it holds the port, and it never answers.
        for pid in before:
            os.kill(pid, signal.SIGSTOP)
        code, err = watchdog(20)
        if code is None and err:
            return fail("With a frozen app (it runs, it holds the port, and it never answers), watchdog.sh hangs too: it still waited after 20 seconds. Give curl a time limit.",
                        "an end after 3 seconds of waiting", "no end")
        if code is None and not set(before) & set(app_pids()):
            return fail("With a frozen app, watchdog.sh did not finish in 20 seconds.", "an end", "no end after 20 seconds")
        err = err or ""
        back, added = answers(3), new_lines()
        if not back and added:
            return fail("With a frozen app, watchdog.sh wrote \"restarted the app\", and the app still does not answer. The old copy is there, and it holds the port: a frozen program "
                        "does not act on TERM, only on KILL. And write the line only after /health has answered again.", "/health answers", "no answer")
        if not back:
            return fail("With a frozen app (it runs, it holds the port, and it never answers), watchdog.sh did not bring it back. A frozen program does not act on TERM, only on KILL; "
                        "after that the port is free for a new copy." + (bash_says(err) or ""), "/health answers", "no answer")
        if added is None or len(added) != 1:
            return fail("The frozen app is back, but watchdog.log should have exactly one new line." + (early if added == [] else ""), "1 new line", seen(added))
        # 4. The app cannot come back: no line may say that it did.
        stop_app()
        log.write_text(old)
        (d / "app/tonight.json").chmod(0)
        code, err = watchdog(25)
        if new_lines():
            return fail("The app could not start again (for this test, Check took its plan away), and watchdog.sh wrote \"restarted the app\" all the same. Ask /health again after the "
                        "start, and write the line only when it answers.", "no new line", new_lines()[0][:80])
        if code is None:
            return fail("When the app cannot start again, watchdog.sh waits for ever. Ask a few times, then give up: in a minute cron runs it again.", "an end", "no end after 25 seconds")
    finally:
        stop_app()
        kill_tree_by_cwd(LAB)
    if not mode_of(script) & stat.S_IXUSR:
        return fail("The script does everything right, and one thing is left: cron runs /workspace/15-capstone/watchdog.sh by its name, and it has no x yet (chapter 7).",
                    "-rwxr-xr-x", stat.filemode(script.stat().st_mode))
    report("capstone_watch", True, "Stopped or frozen: brought back, and logged once it answered. Healthy: left alone. Run every minute from cron, this is how small "
           "teams sleep at night.")


CHECKS = [hidden_file, deep_file, tidy_folder, backup_copy, count_observations, last_lines, errors_only, target_list, count_5xx, top_ips,
          slowest, find_big, find_secret, make_executable, private_key, stop_hog, run_background, free_disk, fix_perms,
          check_file, safe_deploy, rename_photos, daily_report, env_defaults, path_tool, health_check, fetch_tonight, unit_file,
          cron_lines, capstone_fix, capstone_watch]

try:
    for check in CHECKS:
        if not WANTED or check.__name__ in WANTED:
            try:
                check()
            except Exception as e:  # noqa: BLE001
                report(check.__name__, False, f"The check could not finish: {type(e).__name__}: {str(e)[:160]}")
finally:
    for p in STARTED:
        if p.poll() is None:
            p.kill()
    kill_tree_by_cwd(TMP)
    kill_tree_by_cwd(LAB)
    shutil.rmtree(TMP, ignore_errors=True)
