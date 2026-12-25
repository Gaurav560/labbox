"""Live checks for git-without-fear (Trails, a trekking website): read the learner's real repositories (mounted
read-only) with plain, read-only git commands. Never runs learner code. Only the tasks in LABBOX_TASKS run.

The checks look for the work and not for its labels: a finished branch may be merged and deleted, and work may wait in
the stash. A line counts if it says the same, with or without a capital letter, a space or the full stop."""
import difflib
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

WS = Path("/check/workspace")
WANTED = {t for t in os.environ.get("LABBOX_TASKS", "").split(",") if t}
FOLDERS = ["", "01-why-version-control", "02-commits", "03-history", "04-branches", "05-merge-conflicts", "06-undo-local",
           "07-undo-shared", "08-stash", "09-remotes", "10-pull-request", "11-rebase", "12-inside-git", "13-good-habits",
           "14-capstone"]
MAIN = "refs/heads/main"

RULES = "# Safety rules\n\n1. Tell someone where you are going.\n2. Carry two litres of water.\n3. Start back before 3 pm.\n"
NOTES = "Ideas for later:\n- a map page\n"
MONSOON = "Monsoon treks: carry a raincoat and check the forecast"
CREDITS = ("Maps by Asha.", "Photos by Meera.")
SEASON = "- Best season: October to February"
TIPS = "Start early. Carry water."
MAPS = "Rajmachi: from Lonavala station"
MARKER = re.compile(r"(<<<<<<<|\|\|\|\|\|\|\||=======|>>>>>>>)( .*)?$")
VAGUE = set("a the my some more again new it this that file files and of to in add added "
            "update updates updated change changes changed stuff fix fixes fixed wip work misc edit edits commit commits save done test "
            "squash squashed combine combined merge merged rebase rebased into one single all together clean cleaned up "
            "two three clear message".split())
# Commits that the setups make. Their authors and dates are fixed, so everyone has the same hashes.
RAVI_GPS, MEERA_PHOTOS = "55e4a84", "9bb5bf0"  # chapter 5: the tips of ravi/rajmachi and meera/readme
TWO_TRAILS = "ad08525"  # chapter 4: "Add Rajmachi and Kalsubai", where main stands at the start
FIRST_NOTES = "c38489a"  # chapter 6: "Add the README, trails and notes", the commit before the one with the key
EASY, VISAPUR_LOST = "bd200d6", "4f03f4b"  # chapter 7: "Make Kalsubai easy", and the lost "Add Visapur"
TORNA_START = "a90c4c7"  # chapter 10: "Add the README and two trails"
RAVI_TREK = "312f52a"  # chapter 9: "Add Harishchandragad"
LATEST_MAIN = "181b8a1"  # chapter 11: "Say where the Sahyadri are"
OLD_SINHAGAD = "42a80bb"  # chapter 11: "done Sinhagad", as the branch had it before any rebase
INSIDE = "9487545"  # chapter 12: the last commit of trails
LEAK = "a0aa73b"  # chapter 14: the commit with the key


def report(task, passed, message, expected=None, actual=None):
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"], r["actual"] = expected, actual
    print("@@RESULT " + json.dumps(r), flush=True)


# ---------- reading repositories ----------

def git(repo, *args):
    """(ok, stdout) of a read-only git command in a repository, given as a path relative to the workspace."""
    p = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(WS / repo), *args], capture_output=True, text=True,
                       errors="replace", timeout=10)
    return p.returncode == 0, p.stdout


def show(repo, ref, path):
    ok, out = git(repo, "show", f"{ref}:{path}")
    return out if ok else None


def rev(repo, ref):
    """The full hash of the commit that a name stands for, or None."""
    ok, out = git(repo, "rev-parse", "--verify", "-q", ref + "^{commit}")
    return out.strip() if ok else None


def exists(repo, ref):
    return rev(repo, ref) is not None


def is_ancestor(repo, a, b):
    return git(repo, "merge-base", "--is-ancestor", a, b)[0]


def by_message(repo, message, ref="--all"):
    ok, out = git(repo, "log", ref, "--format=%H %s")
    for line in out.splitlines():
        h, _, s = line.partition(" ")
        if s == message:
            return h
    return None


def subject(repo, ref):
    return git(repo, "log", "-1", "--format=%s", ref)[1].strip()


def branches(repo):
    return git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads")[1].splitlines()


def branch_with(repo, path, text):
    """A branch other than main whose newest commit has this text in this file, or None."""
    return next((b for b in branches(repo) if b != "main" and holds(show(repo, "refs/heads/" + b, path), text)), None)


def done_on(repo, branch):
    """True if this copy worked on that branch, also if the branch is deleted by now: HEAD was on it, or main has
    merged it. The reflogs remember both."""
    moves = git(repo, "log", "-g", "--format=%gs", "HEAD")[1] + git(repo, "log", "-g", "--format=%gs", MAIN)[1]
    return f" to {branch}\n" in moves or f"merge {branch}:" in moves or f"Merge branch '{branch}'" in moves


def made_on_main(repo, path, branch):
    """True if this branch and main share the commit that added a file, and main got it from a commit on main itself, not from a merge:
    the branch is then only a second name for main's own work. The reflog of main tells how the commit came there."""
    page = git(repo, "log", "--diff-filter=A", "--format=%H", MAIN, "--", path)[1].split()[:1]
    if not page or not is_ancestor(repo, page[0], branch):
        return False
    how = ""
    for line in git(repo, "log", "-g", "--format=%H %gs", MAIN)[1].splitlines():  # the newest first
        commit, _, did = line.partition(" ")
        if not is_ancestor(repo, page[0], commit):
            break
        how = did
    return how.startswith(("commit:", "commit (amend)"))


def left_behind(repo, path, text):
    """A commit from the reflog that has this text in this file, also if no branch leads to it any more; or None."""
    return next((c for c in git(repo, "log", "-g", "--format=%h", "HEAD")[1].split() if holds(show(repo, c, path), text)), None)


def aside(repo):
    """A sentence for a learner who stands on another branch than main; "" on main."""
    here = (local(repo, ".git/HEAD") or "").strip().removeprefix("ref: refs/heads/")
    if here == "main" or " " in here or not exists(repo, "refs/heads/" + here):
        return ""
    return f" (You are on the branch {here} now, and Check looks at main.)"


def staged(repo):
    """The files whose changes wait in the staging area."""
    return git(repo, "diff", "--cached", "--name-only")[1].split()


def stashed(repo, path, text=""):
    """The stash entry (stash@{0}...) that has this file with this text, also if the file was untracked; or None."""
    for n in range(len(git(repo, "stash", "list")[1].splitlines())):
        for ref in (f"stash@{{{n}}}", f"stash@{{{n}}}^3"):  # the third parent holds the untracked files
            content = show(repo, ref, path)
            if content is not None and text in content:
                return f"stash@{{{n}}}"
    return None


def pop(entry):
    return "git stash pop" if entry == "stash@{0}" else f"git stash pop {entry}"


def local(repo, path):
    """A file as it is in the learner's folder, committed or not; None if it is not there."""
    p = WS / repo / path
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else None


def answer(folder, name):
    """What an answer file holds: next to the trails folder, as the task says, or inside it, where `>` puts it when the learner stands there."""
    text = next((t for t in (local(folder, name), local(f"{folder}/trails", name)) if t is not None), None)
    return text.strip() if text is not None else None


def inside(folder, name):
    """A sentence for an answer file that lies inside the repository. The answer counts all the same."""
    if local(folder, name) is not None or local(f"{folder}/trails", name) is None:
        return ""
    return f" ({name} lies inside the repository, so git status shows it as untracked. mv {name} .. takes it out.)"


# ---------- reading texts ----------

def plain(text):
    """Text as a person compares it: without capitals, spaces, the dash or # in front and the full stop at the end."""
    return re.sub(r"\s+", "", text).lower().lstrip("-*#").rstrip(".,;:!")


def holds(text, line):
    """True if the text has this line, or the same words typed a little differently (Moderate, 9km, no full stop)."""
    return plain(line) in re.sub(r"\s+", "", text or "").lower()


def nearest(text, line):
    """What the learner wrote in place of a line: the most similar one, or None."""
    have = {plain(mine): mine.strip() for mine in (text or "").splitlines() if mine.strip()}
    best = difflib.get_close_matches(plain(line), have, n=1, cutoff=0.5)
    return have[best[0]] if best else None


def lacking(text, lines):
    """A sentence about the first of these lines that the text does not have; None if it has them all."""
    for line in lines:
        if not holds(text, line):
            mine = nearest(text, line)
            return f'You wrote "{mine}" where "{line}" should be.' if mine else f'The line "{line}" is missing.'
    return None


def section(text, name):
    """The part of trails.md under one heading, with the heading; "" if there is no such heading."""
    lines, inside = [], False
    for line in (text or "").splitlines():
        if line.startswith("#"):
            if inside:
                break
            inside = plain(line).startswith(plain(name))
        if inside:
            lines.append(line)
    return "\n".join(lines)


def trail_fault(text, name, lines):
    """A sentence about what is wrong with one trail in trails.md; None if its heading and these lines are there."""
    if not section(text, name):
        return f'Its heading is missing: the first line should be "## {name}".'
    return lacking(section(text, name), lines)


def marker(text):
    """Where the first conflict marker of a text stands, like: line 11, <<<<<<< HEAD. None if there is none."""
    for number, line in enumerate((text or "").splitlines(), 1):
        if MARKER.match(line):
            return f"line {number}, {line.strip()}"
    return None


def wish(message, later=False):
    """What a passing check says about a commit message that tells nothing; "" about any other. later: the commit is pushed already."""
    if not is_vague(message):
        return ""
    return f' (One wish: "{message}" does not tell a reader what the commit does. ' + (
        "It is pushed already, so leave it. Next time, name the thing.)" if later else
        "If it is your last commit, git commit --amend -m 'A better message' replaces it.)")


def is_vague(message):
    """True for a commit message that says nothing: wip, update, some changes, done Sinhagad..."""
    words = [w for w in re.findall(r"\w+", message.lower()) if not w.isdigit()]
    return set(words) <= VAGUE or words[0] in ("wip", "done") and len(set(words) - VAGUE) < 2


# A commit message is the learner's own sentence, and people have many words for one thing. So a check looks for the thing: a pattern with the
# words that people use, and names that also count with a typing mistake. It never asks for one word.
SAFETY = (r"rule|niyam|suraksh|\bsaf[et]|\bguid|instruct|advi[cs]e|caution|regulat|\bnorms?\b|\bpolic(y|ies)\b|principle|conduct|etiquette"
          r"|\bhabit|check ?list|\blaws?\b|manners|disciplin|commandment|\bmust\b|\bdo'?s?\b\W*(and|n|or)?\W*\bdon'?ts?\b|\b(what|how)\b[^.!?\n]*\bto\b"
          r"|danger|\brisk|\bwarn|\bremind|\bremember|\btips?\b|\bwater\b|\blit(re|er)s?\b|\b(3|three) ?(pm|p\.m|o'?clock)|\b(start|come|get|turn|be)\w* back\b",
          ["rules", "safety", "guidelines", "instructions", "precautions"])
SINHAGAD = (r"s[iy][nm]g?h\w{0,2}ga[dr]|\btrails?\b(?!\.md)|\btrekk?s?\b|\bforts?\b|\bhik(e|ing)|\bwalk|\bpath\b|\broute|\bclimb|distance|difficult"
            r"|season|\bkm\b", ["sinhagad"])
UNDONE = (r"\b(revert|un-?do|undid|withdr[ae]w|revers|cancel|retract|restor|return|again)|\bback\b|\brollback|\bout\b|\b(mistake|wrong|error)"
          r"|(\bnot|n't)( an?)? easy|\b(correct|fix|repair|remov|amend)\w*\b.*\beasy", ["revert"])
FITS_ALL = VAGUE | set(  # a message made only of these words fits every commit
    "a an and or but so as is are was be been am it its s t i we you he she they me him her us them our your his their on at by for from with "
    "into that these those what which here there now then today please kindly ok okay just only also too very no not yes first second third "
    "fourth last latest final next previous another other every each everything something thing things bit version copy text line lines page doc "
    "docs document content data code name md txt untracked task tasks step chapter lesson exercise homework lab practice git repo repository "
    "branch folder history staging staged pushed asha ravi meera learner student project website site works working worked ready review complete "
    "completed finish finished make makes made do does did have has had put write writes written create created creates creating adding adds "
    "insert include included instead better good clear own rework reworked".split())


def tells_of(message, thing, others="", least=1):
    """Does a commit message tell of this thing? "yes"; "no", when it could stand on any commit ("one more file", "Meera's work") or names
    another change; "perhaps", when it says something in words that nobody thought of here."""
    text, (pattern, names) = message.lower().replace("\u2019", "'"), thing
    words = re.findall(r"\w+", text)
    if re.search(pattern, text) or any(difflib.get_close_matches(w, names, 1, 0.75) for w in words if len(w) > 3):
        return "yes"
    own = {w for w in words if w not in FITS_ALL and not w.isdigit()}
    return "no" if len(own) < least or others and re.search(others, text) else "perhaps"


# ---------- words that many checks use ----------

def again(chapter):
    """How to begin one chapter again. Lighter than Reset lab, which also empties the other chapters."""
    return f"To begin the chapter again: bash /lab/setup/{chapter:02}.sh, then cd /workspace/{FOLDERS[chapter]}/trails"


def practised(chapter, done):
    """What a message says at its end when the learner did the task in the chapter's practice repository; "" if not."""
    return (f" You did it in the practice repository. Check looks at the task's own one: cd /workspace/{FOLDERS[chapter]}/trails, and do the same "
            "there.") if done else ""


def repo_ok(task, repo, chapter):
    """Reports and returns False if a repository is not there any more, or has lost its main."""
    if not (WS / repo / ".git").is_dir() and not (WS / repo / "HEAD").is_file():
        report(task, False, f"/workspace/{repo} is missing, or it is not a repository any more. {again(chapter)}")
        return False
    if not exists(repo, MAIN):
        report(task, False, f"There is no branch called main in /workspace/{repo} any more. If you gave it another name, git branch -m "
               f"NAME main gives the old one back. {again(chapter)}", "main", ", ".join(branches(repo)) or "no branches")
        return False
    return True


def halfway(task, repo, path, commit=None):
    """Reports and returns True while a merge (of this commit) or a rebase has stopped and waits for the learner."""
    if (WS / repo / ".git/rebase-merge").is_dir():
        report(task, False, "A rebase has stopped halfway, at a conflict or at an edit: git status shows where. Repair the file, stage it, and "
               "go on with git rebase --continue. Or go back to the start with git rebase --abort.")
        return True
    merging = (local(repo, ".git/MERGE_HEAD") or "").split()[:1]
    if not merging:
        return False
    if commit and merging != [rev(repo, commit)]:
        report(task, False, f'Another merge has stopped halfway, the one with the commit "{subject(repo, merging[0])}". Finish that one first '
               "(git status shows the file), or take it back with git merge --abort.")
    elif marker(local(repo, path)):
        report(task, False, f"The merge has stopped at a conflict, and {path} still has a marker line ({marker(local(repo, path))}). "
               "Edit the file, then stage it and commit.")
    elif path in git(repo, "diff", "--name-only")[1].split():
        report(task, False, f"The merge is not finished yet. Stage {path} with git add, then run git commit: that finishes it.")
    else:
        report(task, False, "The merge has begun, and it waits for its commit: git commit finishes it.")
    return True


# ---------- chapter 1: why version control ----------

def first_repo():
    r = "01-why-version-control/trails"
    if (WS / r / ".git").is_dir():
        if (WS / r / ".git/HEAD").is_file():
            return report("first_repo", True, "trails is a git repository: it can now remember every version.")
        return report("first_repo", False, "There is a folder called .git in trails, but Git did not make it, so nothing is in it that Git needs. "
                      f"Remove it with rm -r /workspace/{r}/.git, and then run git init inside trails: it makes the folder and fills it.")
    for wrong in ("01-why-version-control/.git", ".git"):
        if (WS / wrong).is_dir():
            return report("first_repo", False, f"The repository was made too high up: there is a /workspace/{wrong}. So git status "
                          "inside trails seems to work, but trails is not a repository of its own. Remove the extra one with "
                          f"rm -rf /workspace/{wrong}, and then run git init inside trails.")
    if (WS / r / "trails/.git").is_dir():
        return report("first_repo", False, "There is a new repository inside trails: git init trails makes a folder with that name. "
                      f"Remove it with rm -rf /workspace/{r}/trails, and then run git init with nothing after it.")
    report("first_repo", False, f"/workspace/{r} is not a git repository yet. Go into the folder and run git init.")


def first_commit():
    r = "01-why-version-control/trails"
    if not (WS / r / ".git/HEAD").is_file():
        return report("first_commit", False, "Make the repository first (the task before this one).")
    if not exists(r, "HEAD"):
        staged = git(r, "ls-files")[1].splitlines()
        if staged:
            return report("first_commit", False, f"Staged, but not committed yet: {', '.join(staged)}. "
                          "Save what is staged with git commit -m and a message.")
        return report("first_commit", False, f"The repository in /workspace/{r} has no commits yet. Go there, add both files, then commit them.")
    files = git(r, "ls-tree", "--name-only", "HEAD")[1].splitlines()
    missing = [f for f in ("README.md", "trails.md") if f not in files]
    if missing:
        return report("first_commit", False, f"The last commit does not have {missing[0]}. Add it and commit once more: "
                      "a second commit is fine.", "README.md and trails.md", ", ".join(files) or "nothing")
    empty = [f for f in ("README.md", "trails.md") if not (show(r, "HEAD", f) or "").strip()]
    if empty:
        return report("first_commit", False, f"{empty[0]} is in your last commit, but it is empty there: its text was lost before you committed. (A "
                      f"single > empties a file.) {again(1)}, and make the repository and the commit once more.", "the text of the file", "an empty file")
    report("first_commit", True, "Your first commit: both files, saved with who, when and why." + wish(subject(r, "HEAD")))


# ---------- chapter 2: commits ----------

def commit_hours():
    r = "02-commits/trails"
    if not repo_ok("commit_hours", r, 2):
        return
    content = show(r, MAIN, "rules.md")
    if content is None:
        taken = git(r, "diff", "--name-only", "0819462", MAIN)[1].split()  # what the learner's own commits have, compared with the start
        if "notes.txt" in taken:
            return report("commit_hours", False, f"Your commit has {' and '.join(taken)} in it, and rules.md is still outside. git commit -a takes "
                          f"only the files that Git knows already, and rules.md is new. {again(2)}, and stage only rules.md, by its name.",
                          "rules.md", ", ".join(taken))
        return report("commit_hours", False, "rules.md is staged, but it is not in a commit yet. git commit -m, with a message about the rules, saves it."
                      if "rules.md" in staged(r) else "rules.md is not in any commit on main yet. git add it, then git commit."
                      + practised(2, show("02-commits/practice", MAIN, "rules.md") is not None))
    fault = lacking(content, [line for line in RULES.splitlines() if line])
    if fault:
        return report("commit_hours", False, f"rules.md on main is not as you were given it. {fault} Correct the file, stage it by its name, "
                      "and commit once more: a second commit is fine.", RULES, content)
    commits = git(r, "log", MAIN, "--format=%H", "--", "rules.md")[1].split()
    names = git(r, "show", "--name-only", "--format=", commits[-1])[1].splitlines() if commits else []
    others = [n for n in names if n != "rules.md"]
    if others:
        return report("commit_hours", False, f"The commit with rules.md also has {' and '.join(others)} in it. The rules should be "
                      f"a commit of their own: stage only rules.md, by its name. {again(2)}", "rules.md", ", ".join(names))
    messages = git(r, "log", MAIN, "--format=%B", "--", "rules.md")[1].strip()
    tells = tells_of(messages, SAFETY, others=r"harishchandragad|\bnotes?\b|readme", least=2)
    if tells == "no":
        return report("commit_hours", False, "Say what the commit does: its message should mention the rules, in any words of your own. If it is "
                      "your last commit, git commit --amend -m 'A better message' gives it a new one.",
                      "a message about the safety rules", messages)
    report("commit_hours", True, "Committed on its own, with a message that says what the commit does." if tells == "yes" else
           f'Committed on its own. One thing to look at: Check did not find the rules in your message, "{messages.splitlines()[0]}". A good message '
           "names what the commit adds, so that a reader of the history finds it. If yours does that in other words, all is well.")


def stage_part():
    r = "02-commits/trails"
    if not repo_ok("stage_part", r, 2):
        return
    trek = section(show(r, MAIN, "trails.md"), "Harishchandragad")
    if show(r, MAIN, "notes.txt") != NOTES:
        return report("stage_part", False, f"notes.txt was committed{' too' if trek else ', and the new trail was not'}. Only trails.md belonged in "
                      f"that commit: stage one file by its name. {again(2)}", "notes.txt unchanged in git", "notes.txt committed")
    if not trek:
        return report("stage_part", False, "The new trail (Harishchandragad) is " + (
            "staged, but it is not in a commit yet. git commit -m, with a message about it, saves it." if "trails.md" in staged(r) else
            "not committed on main yet. Stage trails.md by its name, then commit."))
    private = git(r, "log", MAIN, "--format=%h", "-Sask Ravi", "--", "notes.txt")[1].split()
    if private:
        return report("stage_part", False, f"The last commit no longer has your private line, but the commit {private[-1]} does, and whoever gets "
                      f"the history can read it there. It belongs in no commit at all. {again(2)}, and stage only trails.md.",
                      "no commit with the private line",
                      git(r, "log", "-1", "--format=%h %s", private[-1])[1].strip())
    fault = lacking(trek, ["- Distance: 14 km", "- Difficulty: hard", "- Best season: September to February"])
    if fault:
        return report("stage_part", False, f"Only a part of the new trail is committed. {fault} Commit the rest of trails.md, too.")
    if "ask Ravi" not in (local(r, "notes.txt") or ""):
        entry = stashed(r, "notes.txt", "ask Ravi")
        return report("stage_part", False, f"Your private line in notes.txt is in the stash. {pop(entry)} puts it back into your folder." if entry
                      else "Your private line in notes.txt is gone from the folder. It should stay there, just not in git. " + again(2))
    message = git(r, "log", MAIN, "--format=%s", "-S## Harishchandragad", "--", "trails.md")[1].splitlines()[-1:]
    note = wish(message[0]) if message else ""
    if "notes.txt" in staged(r):
        note += " (notes.txt is staged now, so your next commit would take it along. git restore --staged notes.txt takes it out again.)"
    report("stage_part", True, f"One commit, one change: the trail went in, the scratch notes stayed out.{note}")


# ---------- chapter 3: history ----------

def the_hash(text):
    """The hash in an answer, also from a copied line such as "1a2b3c4 Add Lohagad"; None if there is none, or more than one."""
    hashes = re.findall(r"\b[0-9a-f]{7,40}\b", (text or "").lower())
    return hashes[0] if len(hashes) == 1 else None


def find_author():
    r = "03-history/trails"
    if not repo_ok("find_author", r, 3):
        return
    got = answer("03-history", "answer-author.txt")
    if not got:
        return report("find_author", False, "Write the name into /workspace/03-history/answer-author.txt (next to the trails folder).")
    if got.strip(" .<>").upper() == "NAME":
        return report("find_author", False, "NAME only holds the place. Write the first name that git blame shows on the line with 51 km.",
                      "a first name", got)
    words = set(re.findall(r"[a-z]+", got.lower()))
    names = words & {"ravi", "asha", "meera", "learner"}
    if names == {"ravi"}:
        return report("find_author", True, "Ravi changed it, in \"Update Rajmachi's distance\": blame shows who touched a line last."
                      + inside("03-history", "answer-author.txt"))
    if "learner" in words or "committed" in words:
        return report("find_author", False, "That is you: you have already changed the line yourself. The question is who wrote 51 km "
                      "before you. git log -S '51 km' shows that commit, and git show with its hash shows its author.", "a first name", got)
    if len(names) > 1:
        return report("find_author", False, "Write one name: the person who changed the distance line last.", "a first name", got)
    report("find_author", False, "That is not who changed the distance line last. Run git blame on trails.md and read that line.",
           "a first name", got)


def find_commit():
    r = "03-history/trails"
    if not repo_ok("find_commit", r, 3):
        return
    removed = by_message(r, "Tidy up the Rajmachi section")
    added = by_message(r, "Add a water point to Rajmachi")
    text = answer("03-history", "answer-commit.txt")
    if not text:
        return report("find_commit", False, "Write the commit's hash (the first 7 characters are enough) into "
                      "/workspace/03-history/answer-commit.txt.")
    got = the_hash(text)
    if not got and len(re.findall(r"\b[0-9a-f]{7,40}\b", text.lower())) > 1:
        return report("find_commit", False, "There is more than one hash in the file. One of the two commits put the line in, the other took it out: "
                      "git show tells you which is which. Write only the one that took it out.", "one hash", text)
    if not got:
        return report("find_commit", False, "Write just the hash: at least 7 of its characters, like 1a2b3c4.", "a hash", text)
    if added and added.startswith(got):
        return report("find_commit", False, "That is the commit that added the water point. You need the one that removed it: "
                      "git log -S shows both, newest first.")
    if removed and removed.startswith(got):
        return report("find_commit", True, "Found it: Meera's \"tidy up\" removed the water point. git log -S finds when text came or went."
                      + inside("03-history", "answer-commit.txt"))
    report("find_commit", False, "That hash is not the commit that removed the water point line.", "a hash from git log -S", got)


# ---------- chapter 4: branches ----------

def combo_branch():
    r, branch = "04-branches/trails", "refs/heads/feature/monsoon"
    if not repo_ok("combo_branch", r, 4):
        return
    on_main = show(r, MAIN, "monsoon.md")
    if not exists(r, branch):
        if holds(on_main, MONSOON) and done_on(r, "feature/monsoon"):
            return report("combo_branch", True, "The monsoon page grew on its own branch. It is merged, and you tidied the branch away.")
        other = branch_with(r, "monsoon.md", "monsoon")
        if other:
            return report("combo_branch", False, f"Your page is on a branch called {other}, and the task asks for feature/monsoon. This gives "
                          f"the branch that name: git branch -m {other} feature/monsoon", "feature/monsoon", other)
        if on_main is not None:
            return report("combo_branch", False, "monsoon.md was committed on main, and there is no branch called feature/monsoon. The page "
                          f"should grow on a branch of its own. {again(4)}, and start with git switch -c feature/monsoon.")
        lost = left_behind(r, "monsoon.md", MONSOON)
        if lost:
            return report("combo_branch", False, f"There is no branch called feature/monsoon, but your commit with the page is still in the "
                          f"repository: git branch feature/monsoon {lost} gives it that branch.", "feature/monsoon", ", ".join(branches(r)))
        return report("combo_branch", False, f"There is no branch called feature/monsoon in /workspace/{r}."
                      + practised(4, exists("04-branches/practice", branch)), "feature/monsoon", ", ".join(branches(r)))
    content = show(r, branch, "monsoon.md")
    if content is None:
        if on_main is not None:
            return report("combo_branch", False, "monsoon.md was committed on main, not on feature/monsoon. git branch makes "
                          "a branch but leaves you where you were; git switch -c makes it and moves you onto it. "
                          f"{again(4)}, and start with git switch -c feature/monsoon.")
        named = [f for f in git(r, "ls-tree", "-r", "--name-only", branch)[1].splitlines() if re.search(r"monsoon[^/]*$", f, re.I)]
        if named:
            return report("combo_branch", False, f"On the branch, the page is called {named[0]}. The task asks for monsoon.md, at the top of the "
                          f"repository: git mv {named[0]} monsoon.md, and then commit.", "monsoon.md", named[0])
        if holds(show(r, branch, "trails.md"), MONSOON):
            return report("combo_branch", False, "The line went into trails.md, and the task asks for a new file, monsoon.md. On the branch, git "
                          f"restore --source={TWO_TRAILS} trails.md brings trails.md back as it was. Then make monsoon.md, add both files and "
                          "commit.")
        entry, gone = stashed(r, "monsoon.md"), git(r, "log", "-1", "--format=%h", "--diff-filter=D", branch, "--", "monsoon.md")[1].strip()
        if entry:
            return report("combo_branch", False, f"monsoon.md is in the stash. On feature/monsoon, {pop(entry)} brings it back. Then add it and "
                          "commit it.")
        if gone:
            return report("combo_branch", False, f"A later commit on the branch, {gone}, has deleted monsoon.md again. git restore --source={gone}~1 "
                          "monsoon.md brings it back. Then add it and commit it.")
        lost = left_behind(r, "monsoon.md", MONSOON)
        if lost:
            return report("combo_branch", False, f"Your commit with the page, {lost}, is on no branch: you were not on feature/monsoon when you made "
                          f"it. Switch to feature/monsoon, and git merge {lost} brings it there.")
        return report("combo_branch", False, "monsoon.md is not committed on feature/monsoon. git status shows where you are, and "
                      "whether the file is still untracked: a new file needs git add before git commit.")
    if not holds(content, MONSOON):
        saved = holds(local(r, "monsoon.md"), MONSOON)
        return report("combo_branch", False, "The line is in your folder, but the commit has an older monsoon.md. Add the file, and commit it."
                      if saved
                      else "monsoon.md needs the line from the task. Correct it on the branch, and commit again.",
                      MONSOON, content.strip() or "an empty file")
    if made_on_main(r, "monsoon.md", branch):
        return report("combo_branch", False, "monsoon.md was committed on main, and feature/monsoon is only a second name for that same commit. main "
                      f"has to stay as it is until the merge. {again(4)}, and start with git switch -c feature/monsoon.",
                      "the commit on feature/monsoon only", "the commit on main")
    if exists(r, TWO_TRAILS) and not is_ancestor(r, TWO_TRAILS, branch):
        related = git(r, "merge-base", MAIN, branch)[0]
        way = "On the branch, git merge main brings it in." if related else f"{again(4)}, and start with git switch -c feature/monsoon."
        return report("combo_branch", False, "feature/monsoon does not start from the newest commit of main, \"Add Rajmachi and Kalsubai\", so the "
                      f"branch has no trails.md. {way}")
    lost = [name for name in ("Rajmachi", "Kalsubai") if not section(show(r, branch, "trails.md"), name)]
    if lost:
        return report("combo_branch", False, f"The page is right. But on the branch, {' and '.join(lost)} {'are' if len(lost) > 1 else 'is'} gone "
                      f"from trails.md, and the merge would take that to main. git restore --source={TWO_TRAILS} trails.md brings the file back. Then "
                      "add it and commit it.")
    report("combo_branch", True, "The monsoon page lives on its own branch.")


def merge_combo():
    r, branch = "04-branches/trails", "refs/heads/feature/monsoon"
    if not repo_ok("merge_combo", r, 4):
        return
    on_main = show(r, MAIN, "monsoon.md")
    if not exists(r, branch):
        if holds(on_main, MONSOON) and done_on(r, "feature/monsoon"):
            return report("merge_combo", True, "feature/monsoon is merged into main, and the finished branch is deleted: well tidied.")
        lost = left_behind(r, "monsoon.md", MONSOON) if on_main is None else None
        if lost:
            return report("merge_combo", False, f"The branch feature/monsoon is gone, and main does not have its page yet. The commit is still in "
                          f"the repository: git branch feature/monsoon {lost} brings the branch back. Merge it before you delete it.")
        return report("merge_combo", False, "Make the feature/monsoon branch first (the task before this one).")
    if show(r, branch, "monsoon.md") is None:
        return report("merge_combo", False, "feature/monsoon has no monsoon.md commit to merge yet. Finish the task before this one.")
    if made_on_main(r, "monsoon.md", branch):
        return report("merge_combo", False, "main has the page because it was committed there, and not through a merge. The task before this one "
                      "comes first: its message says how to begin again.")
    if not is_ancestor(r, branch, MAIN):
        if halfway("merge_combo", r, "monsoon.md", branch):
            return
        if on_main is not None:
            return report("merge_combo", False, "main has a monsoon page, but not the commits of feature/monsoon (a squash, or typed again?). "
                          "For this task, merge the branch itself: on main, git merge feature/monsoon.")
        return report("merge_combo", False, "main does not have the feature/monsoon commits yet. Switch to main, then merge.")
    if show(r, MAIN, "trails.md") is None:
        return report("merge_combo", False, "main lost trails.md. A merge should add the monsoon page, not drop other work.")
    if on_main is None:
        return report("merge_combo", False, "feature/monsoon is merged, but monsoon.md is not on main: a later commit has deleted it, or the merge "
                      "left it out. On main, git restore --source=feature/monsoon monsoon.md brings the page back. Then add it and commit it.")
    report("merge_combo", True, "feature/monsoon is merged into main.")


# ---------- chapter 5: merge conflicts ----------

def lost_line(repo, commit, path, text, *may_go):
    """A line that a file had in an earlier commit and that the text has not; None if nothing is lost."""
    before = (show(repo, commit, path) or "").splitlines()
    return next((line for line in before if line.strip() and line not in may_go and not holds(text, line)), None)


def merged(repo, branch, commit, message):
    """True if main has the work of a branch: its commit, or, after a rebase, the same commit under a new hash. A cherry-pick only copies the
    commit, and the branch itself stays outside main."""
    if is_ancestor(repo, commit, MAIN):
        return True
    there = exists(repo, "refs/heads/" + branch)
    return bool(by_message(repo, message, MAIN)) and (not there or is_ancestor(repo, "refs/heads/" + branch, MAIN))


def not_merged(task, repo, branch, commit, path, typed):
    """Reports why main does not have the commit of a branch, and how to go on. The branch's label may be deleted."""
    if halfway(task, repo, path, commit):
        return
    there = exists(repo, "refs/heads/" + branch)
    way = f"On main: git merge {branch}." if there else f"Its label is deleted, so use the hash of its commit. On main: git merge {commit}."
    if typed:
        return report(task, False, f"The text on main is right, but main does not have the commit of {branch} (a squash, a cherry-pick, or typed by "
                      f"hand?). For this task, merge the branch itself. {way}")
    report(task, False, f"{branch} is not merged into main yet. {way}")


def resolve_conflict():
    r = "05-merge-conflicts/trails"
    if not repo_ok("resolve_conflict", r, 5):
        return
    trails = show(r, MAIN, "trails.md") or ""
    rajmachi = section(trails, "Rajmachi")
    # Look for the commit, not for the branch: a merged branch may be deleted.
    if not merged(r, "ravi/rajmachi", RAVI_GPS, "Rajmachi is 16 km by GPS"):
        return not_merged("resolve_conflict", r, "ravi/rajmachi", RAVI_GPS, "trails.md", holds(rajmachi, "- Distance: 16 km"))
    if marker(trails):
        return report("resolve_conflict", False, f"trails.md on main still has a conflict marker ({marker(trails)}). Edit out every marker "
                      "line, then add and commit: a second commit that repairs the file is fine.")
    distances = [line.strip() for line in rajmachi.splitlines() if plain(line).startswith("distance")]
    if not holds(rajmachi, "- Distance: 16 km"):
        return report("resolve_conflict", False, "Rajmachi's distance should be Ravi's GPS number. Correct the line, then add and "
                      "commit again.", "- Distance: 16 km", " and ".join(distances) or "no distance line")
    if len(distances) > 1:
        return report("resolve_conflict", False, f"Rajmachi has {len(distances)} distance lines now, but only one can be right. Keep Ravi's "
                      "16 km, delete the other one, then add and commit again.", "- Distance: 16 km", " and ".join(distances))
    lost = lost_line(r, RAVI_GPS + "~1", "trails.md", trails, "- Distance: 15 km")
    if lost:
        return report("resolve_conflict", False, f'The line "{lost}" disappeared from trails.md while resolving. Everything else in the file '
                      "should stay. Write it back, then add and commit again.")
    report("resolve_conflict", True, "Conflict resolved: the right distance, " + (
        "nothing else lost, and a merge commit that says so." if git(r, "log", "--merges", "--format=%h", MAIN)[1].strip() else "and nothing else lost."))


def combine_both():
    r = "05-merge-conflicts/trails"
    if not repo_ok("combine_both", r, 5):
        return
    readme = show(r, MAIN, "README.md") or ""
    if not merged(r, "meera/readme", MEERA_PHOTOS, "Credit the photos"):
        return not_merged("combine_both", r, "meera/readme", MEERA_PHOTOS, "README.md", not lacking(readme, CREDITS))
    if marker(readme):
        return report("combine_both", False, f"README.md on main still has a conflict marker ({marker(readme)}). Edit out every marker line, "
                      "then add and commit again.")
    fault = lacking(readme, CREDITS)
    if fault:
        return report("combine_both", False, f"Both credits belong in the README: neither side was wrong. {fault} Correct the file by hand, "
                      "then add and commit again.", " and ".join(CREDITS), " and ".join(c for c in CREDITS if holds(readme, c)) or "neither")
    lost = lost_line(r, MEERA_PHOTOS + "~1", "README.md", readme)
    if lost:
        return report("combine_both", False, f'The line "{lost}" disappeared from README.md while resolving. Write it back, then add and '
                      "commit again.")
    report("combine_both", True, "Both credits kept: sometimes the right resolution is to keep both sides.")


# ---------- chapter 6: undoing local work ----------

def ignored(repo, path):
    """True if a pattern in the repository's own .gitignore (not in another ignore file) ignores this path."""
    ok, out = git(repo, "check-ignore", "-v", "--no-index", path)  # prints: .gitignore:LINE:PATTERN<tab>PATH
    source, _, rest = out.partition(":")
    return ok and source == ".gitignore" and not rest.partition(":")[2].startswith("!")


def rules_alone(rules):
    """A repository with nothing in it but this .gitignore. So the committed rules can be asked, whatever the folder holds by now."""
    place = tempfile.mkdtemp()
    subprocess.run(["git", "init", "-q", place], capture_output=True, timeout=10)
    Path(place, ".gitignore").write_text(rules)
    return place


def pattern_slip(rules, name):
    """Why a line of .gitignore that looks right does not ignore this name; "" if there is no such line."""
    lines = [line.strip() for line in rules.splitlines() if name in line and not line.startswith("#")]
    if any(line.startswith("!") and fnmatch.fnmatch(name, line[1:].strip().strip("/")) for line in rules.splitlines()):
        return f" The line with ! is an exception, and it brings {name} back."
    if any(line[0] in "\"'" for line in lines):
        return " The quotes belong to your pattern, and no file has them in its name: leave them out."
    if any(line.startswith("./") for line in lines):
        return " Git does not know ./ in front of a pattern: leave it out."
    if any(" " in line for line in lines):
        return (" Every line is one pattern, and all that stands on the line belongs to it. So give each pattern a line of its own, and a comment, "
                "too.")
    if name in ("secrets.env", ".env") and any(line.endswith("/") for line in lines):
        return f" A slash at the end means a folder, and {name} is a file: leave the slash out."
    return ""


def undo_secret():
    r = "06-undo-local/trails"
    if not repo_ok("undo_secret", r, 6):
        return
    touched = git(r, "log", MAIN, "--format=%h %s", "--", "secrets.env")[1].strip()
    if len(touched.splitlines()) > 1:
        return report("undo_secret", False, "You removed the file in a second commit. That is not enough: the commit before it still "
                      "holds the key. Take your new commit back with git reset --soft HEAD~1, and then replace the one before it "
                      "with git commit --amend.", "no commit with secrets.env", touched)
    if touched:
        return report("undo_secret", False, "The last commit on main still has secrets.env in it. Take the file out of git, and then "
                      f"replace that commit with git commit --amend.{aside(r)}", "no commit with secrets.env", touched)
    if not exists(r, FIRST_NOTES) and not by_message(r, "Add the README, trails and notes", MAIN):
        return report("undo_secret", False, "This is a new repository, and the history of the website is gone with the old one. The task is to "
                      f"repair the last commit and to keep the rest. {again(6)}", "two commits", git(r, "log", MAIN, "--format=%h %s")[1].strip())
    if exists(r, FIRST_NOTES) and not is_ancestor(r, FIRST_NOTES, MAIN):
        return report("undo_secret", False, "The secret is out, but so is the first commit, \"Add the README, trails and notes\": it was replaced, "
                      f"too, and there was nothing wrong with it. git reset --soft {FIRST_NOTES} puts main back on it, and keeps all your changes "
                      "staged. Then commit them again.",
                      "two commits", git(r, "log", MAIN, "--format=%h %s")[1].strip())
    leak = git(r, "log", "--format=%h", "--name-only", "-S", "not-a-real-key", MAIN)[1].split()
    if len(leak) > 1:
        return report("undo_secret", False, f"secrets.env is out, but the key itself is still in a commit: {leak[0]} has it in {leak[1]}. Whoever "
                      "gets the commit gets the key, whatever the file is called. Take it out there, too, and amend once more.",
                      "no commit with the key", f"{leak[1]} in {leak[0]}")
    if local(r, "secrets.env") is None:
        entry = stashed(r, "secrets.env")
        return report("undo_secret", False, f"secrets.env is in the stash, but not in your folder. {pop(entry)} brings it back." if entry else
                      "secrets.env is gone from your folder. Keep the file, just not in git. The replaced commit still has it, so this puts "
                      "it back: git show d21492f:secrets.env > secrets.env")
    if not re.search(r"MAPS_API_KEY\s*=\s*\S", local(r, "secrets.env")):
        return report("undo_secret", False, "secrets.env is still in your folder, but the key in it is gone, and the website needs it. The replaced "
                      "commit still has it, so this puts it back: git show d21492f:secrets.env > secrets.env")
    committed, here = show(r, MAIN, ".gitignore"), local(r, ".gitignore")
    if committed is None:
        return report("undo_secret", False, "There is no .gitignore in the commit, so secrets.env can be added again by accident. Write "
                      "its name into .gitignore, stage that file, and amend once more.")
    rules = rules_alone(committed)
    good = [ignored(place, "secrets.env") and not ignored(place, "visapur.md") for place in (rules, r)]  # in the commit, in the folder
    if good == [False, True]:
        return report("undo_secret", False, "Your .gitignore has a change that is not in the commit yet. Stage it, and amend once more.",
                      (here or "no file").strip(), committed.strip())
    if not ignored(rules, "secrets.env"):
        return report("undo_secret", False, "The .gitignore in the commit does not ignore secrets.env." + (
                      pattern_slip(committed, "secrets.env") or " Write the file's name on a line of its own.")
                      + " Then stage .gitignore, and amend once more.", "secrets.env", committed.strip())
    if ignored(rules, "visapur.md"):
        return report("undo_secret", False, "Your .gitignore ignores too much: Git would not see a new page either, such as visapur.md, and nobody "
                      "would notice. Name only the secret file, and amend once more.", "secrets.env", committed.strip())
    if not holds(show(r, MAIN, "README.md"), "Ask Asha for the maps API settings."):
        return report("undo_secret", False, f"The README change from that commit is gone. Remove only the secret, keep the rest. {again(6)}")
    if "## Kalsubai" not in (show(r, MAIN, "trails.md") or ""):
        return report("undo_secret", False, "The secret is out, but the half-deleted trails.md is in the commit now: git add . stages every change, "
                      "not only .gitignore. This takes trails.md and notes.md out of the commit again, and leaves both files as they are: git restore "
                      "--staged --source=c38489a trails.md notes.md, and then git commit --amend --no-edit.", ".gitignore and README.md",
                      ", ".join(git(r, "diff", "--name-only", "c38489a", MAIN)[1].split()))
    repaired = git(r, "log", "-1", "--format=%h", MAIN, "--", "README.md")[1].strip()
    if "notes.md" in git(r, "show", "--format=", "--name-only", repaired)[1].split():
        return report("undo_secret", False, "The secret is out, but the change of notes.md is in that commit now, and this task leaves notes.md "
                      f"alone. This takes it out of the commit again, and leaves the file as it is: git restore --staged --source={FIRST_NOTES} "
                      "notes.md, and then git commit --amend --no-edit.",
                      ".gitignore and README.md", ", ".join(git(r, "diff", "--name-only", FIRST_NOTES, MAIN)[1].split()))
    report("undo_secret", True, "On your branch the secret never happened, and .gitignore keeps it out." + ("" if committed == here else
           " One thing to tidy up: the .gitignore in your folder is not the committed one any more. Commit your change, or take it back with "
           "git restore .gitignore."))


def discard_changes():
    r = "06-undo-local/trails"
    if not repo_ok("discard_changes", r, 6):
        return
    committed = show(r, MAIN, "trails.md") or ""
    if "## Kalsubai" not in committed:
        return report("discard_changes", False, "The half-deleted trails.md is in your last commit now. The first commit still has the good "
                      "one: git restore --source=c38489a trails.md, then git add trails.md, then git commit --amend --no-edit.")
    here, waiting = local(r, "trails.md"), "trails.md" in staged(r)
    if here != committed:
        return report("discard_changes", False, ("trails.md is not in your folder any more. The last commit has it, and git restore brings back a "
                      "deleted file, too." if here is None else
                                                 "trails.md in your folder is still different from the last commit.")
                      + (" The accident is staged, and git restore takes the file from the staging area. So unstage it first, with git restore --staged "
                         "trails.md, and then run git restore trails.md." if waiting else "" if here is None else " git diff trails.md shows every "
                         "line."),
                      "the committed version", "no trails.md" if here is None else "a changed file")
    if waiting:
        return report("discard_changes", False, "trails.md is right in your folder, but the accident is still staged, and the next commit would take "
                      "it. git restore --staged trails.md takes it out of the staging area.", " M notes.md", "MM trails.md")
    if "night trek" not in (local(r, "notes.md") or ""):
        entry = stashed(r, "notes.md", "night trek")
        if entry:
            return report("discard_changes", False, f"Your good edit to notes.md is in the stash, together with the accident. {pop(entry)} brings "
                          "both back. Then restore only trails.md, by its name.")
        return report("discard_changes", False, "Your good edit to notes.md was thrown away too. It was never committed, so git cannot "
                      f"bring it back. {again(6)}, and this time name only trails.md.")
    report("discard_changes", True, "trails.md is back as it was, and your notes edit survived.")


# ---------- chapter 7: undoing shared history ----------

def kalsubai_hard(repo):
    return holds(section(show(repo, MAIN, "trails.md"), "Kalsubai"), "- Difficulty: hard")


def reverted(repo, pushed):
    """How a new commit on main undoes "Make Kalsubai easy", or None: "git", if git revert made it (its message has the hash, and the reflog
    knows it, also if the message was written anew); "own", if only the learner's own words say it."""
    by_revert = {line.split()[0] for line in git(repo, "log", "-g", "--format=%H %gs", "HEAD")[1].splitlines() if " revert:" in line}
    for commit in git(repo, "log", "--format=%H", f"{pushed}..{MAIN}")[1].split():
        message = git(repo, "log", "-1", "--format=%B", commit)[1].lower()
        if EASY in message or commit in by_revert and "trails.md" in git(repo, "show", "--format=", "--name-only", commit)[1].split():
            return "git"
        if "kalsubai" in message and tells_of(message, UNDONE) == "yes":
            return "own"
    return None


def revert_bad():
    r, server = "07-undo-shared/trails", "07-undo-shared/server/trails.git"
    if not repo_ok("revert_bad", r, 7) or not repo_ok("revert_bad", server, 7):
        return
    pushed = by_message(server, "Add trekking tips", MAIN)
    if not pushed or not by_message(server, "Make Kalsubai easy", MAIN):  # also after a rebase that left the bad commit out
        return report("revert_bad", False, "The commits that were already pushed are gone from the server's main: a forced push replaced "
                      f"them. Pushed history must not be rewritten, because others have it. {again(7)}")
    if not is_ancestor(r, pushed, MAIN):
        return report("revert_bad", False, "Your main no longer has the commits that were already pushed. Pushed history must not be "
                      "rewritten, because others have it. git reset --hard origin/main brings the commits back. Then undo the mistake "
                      "with a new commit.")
    # A revert of the wrong commit is easy to make: the example of the lesson reverts "Add trekking tips", and the hash is the same here.
    no_tips = []
    if show(r, MAIN, "tips.md") is None:
        no_tips = git(r, "log", "--format=%h", "--diff-filter=D", f"{pushed}..{MAIN}", "--", "tips.md")[1].split()
    tips_back = f"Bring it back with a revert of your revert: git revert --no-edit {no_tips[0]}." if no_tips else ""
    if not kalsubai_hard(r):
        if kalsubai_hard(server):
            return report("revert_bad", False, "The server has the correction, but your own main does not: git pull.")
        begun = (local(r, ".git/REVERT_HEAD") or "").strip()
        if begun and subject(r, begun) == "Make Kalsubai easy":
            return report("revert_bad", False, "Your revert has begun, but it has no commit yet. git commit finishes it (in nano, Ctrl+X accepts the "
                          "message). Then push.")
        if begun:
            return report("revert_bad", False, f"A revert of another commit, \"{subject(r, begun)}\", has stopped halfway. git revert --abort takes "
                          "it back. Then look for the hash of \"Make Kalsubai easy\" in git log --oneline, and revert that one.")
        fixed = next((b for b in branches(r) if holds(section(show(r, "refs/heads/" + b, "trails.md"), "Kalsubai"), "- Difficulty: hard")), None)
        if fixed:
            return report("revert_bad", False, f"Your correction is on the branch {fixed}, and main does not have it yet. Switch to main, git merge "
                          f"{fixed} brings it in, and then push.", "- Difficulty: hard", "- Difficulty: easy")
        if reverted(r, pushed):
            return report("revert_bad", False, "You did revert the bad commit, but a later commit brought the mistake back: git log --oneline shows "
                          "it. Revert that later commit, too, and push.", "- Difficulty: hard", "- Difficulty: easy")
        if no_tips:
            return report("revert_bad", False, "Kalsubai is still marked easy on main. Your revert took back another commit, \"Add trekking tips\", "
                          f"and tips.md is gone. {tips_back} Then look for the hash of \"Make Kalsubai easy\" in git log --oneline, and revert that "
                          "one.", "- Difficulty: hard", "- Difficulty: easy")
        return report("revert_bad", False, "Kalsubai is still marked easy on main." + practised(7, kalsubai_hard("07-undo-shared/practice")),
                      "- Difficulty: hard", "- Difficulty: easy")
    tip = rev(server, MAIN)
    if kalsubai_hard(server) and exists(r, tip) and not is_ancestor(r, tip, MAIN) and not is_ancestor(r, MAIN, tip):
        return report("revert_bad", False, "The server has the correction, but your own main has another commit in its place. (git commit --amend "
                      "after a push does that.) What is pushed stays as it is: git reset --hard origin/main takes the pushed commit again.",
                      "up to date with origin/main", "two different histories")
    if not reverted(r, pushed):
        way = " Your own commit is already pushed, so revert that one first, then the bad commit, and push both." if kalsubai_hard(server) \
            else " Your own commit is not pushed yet, so git reset --hard origin/main takes it back."
        return report("revert_bad", False, "Kalsubai is hard again, but the history does not say which commit was wrong. git revert writes that into "
                      f"its message by itself: undo the bad commit with it, and keep the message.{way}", "a Revert commit",
                      git(r, "log", "--format=%s", f"{pushed}..{MAIN}")[1].strip() or "no new commits")
    if no_tips:
        return report("revert_bad", False, "Kalsubai is hard again, and through a revert. But another revert took back \"Add trekking tips\", which was no "
                      f"mistake, and tips.md is gone. {tips_back} Then push.", "tips.md is still there", "no tips.md on main")
    if not kalsubai_hard(server):
        other = next((b for b in branches(server) if holds(section(show(server, "refs/heads/" + b, "trails.md"), "Kalsubai"), "- Difficulty: hard")),
                     None)
        return report("revert_bad", False, f"The server has your correction only on its branch {other}. Everyone reads main: git push origin main."
                      if other else
                      "The fix is only on your machine. Push it, so everyone gets it.")
    report("revert_bad", True, "Pushed history kept, mistake undone in the open, and the fix pushed." + (
        "" if reverted(r, pushed) == "git" else
        " One thing to know: git revert makes such a commit in one step, and its own message names the wrong commit with its hash."))


def rescue_commit():
    r, branch = "07-undo-shared/trails", "refs/heads/rescued"
    if not repo_ok("rescue_commit", r, 7):
        return
    if not exists(r, branch):
        if section(show(r, MAIN, "trails.md"), "Visapur") and done_on(r, "rescued"):
            return report("rescue_commit", True, "The \"lost\" commit came back on a branch, and it is in main by now: rescued and merged.")
        other = branch_with(r, "trails.md", "## Visapur")
        if other:
            return report("rescue_commit", False, f"Your branch {other} has the lost commit. The task asks for the name rescued, so rename "
                          f"it: git branch -m {other} rescued", "rescued", other)
        if section(show(r, MAIN, "trails.md"), "Visapur"):
            return report("rescue_commit", False, "Visapur is back on main. The task asks for a branch, too, one that is called rescued and "
                          f"points at the commit \"Add Visapur\": git branch rescued {VISAPUR_LOST}")
        return report("rescue_commit", False, "There is no branch called rescued yet. Find the lost commit with git reflog. Then git branch takes "
                      "two words, in this order: the new name, and the hash.")
    if not section(show(r, branch, "trails.md"), "Visapur"):
        return report("rescue_commit", False, "rescued does not contain the \"Add Visapur\" commit. The reflog's numbers move "
                      "with every command (after your revert, HEAD@{1} is no longer Visapur), so use the hash on the line that "
                      "says \"commit: Add Visapur\", and move the branch with git branch -f rescued HASH.", "Add Visapur", subject(r, branch))
    # The commit itself, or Asha's commit with a new message or on a new parent.
    if not is_ancestor(r, VISAPUR_LOST, branch) and "Asha" not in git(r, "log", "--format=%an", f"^{EASY}~1", branch, "--", "trails.md")[1]:
        return report("rescue_commit", False, "rescued has a Visapur section, but not Asha's commit \"Add Visapur\" (typed again?). Find her "
                      "commit with git reflog, and move the branch to it: git branch -f rescued HASH.", "Add Visapur", subject(r, branch))
    report("rescue_commit", True, "The \"lost\" commit is back on a branch. Almost nothing in git is ever really gone.")


# ---------- chapter 8: stash and clean ----------

def spelled_right(text):
    return "Sahyadri" in (text or "") and "Sahyadry" not in (text or "")


def stash_work():
    r, mine = "08-stash/trails", "refs/heads/feature/lohagad"
    if not repo_ok("stash_work", r, 8):
        return
    readme, lohagad = show(r, MAIN, "README.md"), section(show(r, MAIN, "trails.md"), "Lohagad")
    finished = len([line for line in lohagad.splitlines() if line.strip()]) > 2  # half-written, it has a heading and one line
    fix = git(r, "log", MAIN, "-SSahyadry", "--format=%H", "--", "README.md")[1].split()  # newest first: the correction
    if spelled_right(readme) and fix and "trails.md" in git(r, "show", "--format=", "--name-only", fix[0])[1].split():
        return report("stash_work", False, "The half-written Lohagad section ended up on main, together with the fix. Stash it before you "
                      f"switch. {again(8)}")
    if (lohagad and not finished) or "## Lohagad" in (readme or ""):
        return report("stash_work", False, f"The half-written Lohagad section ended up on main. Stash it before you switch. {again(8)}")
    if not spelled_right(readme):
        if spelled_right(show(r, mine, "README.md")):
            return report("stash_work", False, "The fix is committed on feature/lohagad, but the website shows main. Put your own work into "
                          "the stash, switch to main, and commit the same fix there.")
        if spelled_right(local(r, "README.md")):
            return report("stash_work", False, "README.md is corrected in your folder, but not in a commit on main yet. The first line of git "
                          "status must say main; then commit README.md.")
        now = [word for word in re.findall(r"\bSahy\w*", readme or "") if word != "Sahyadry"]
        if now:
            return report("stash_work", False, f"README.md on main says {now[0]} now, and the word is Sahyadri. Correct it on main, and commit once more.",
                          "Sahyadri", now[0])
        return report("stash_work", False, "The README typo (Sahyadry) is not fixed in a commit on main yet.")
    lost = lost_line(r, MAIN + "~1", "trails.md", show(r, MAIN, "trails.md")) or (
        None if holds(readme, "hills near Pune and Mumbai, written by people who walked them") else "Treks in the Sahyadri hills near Pune and Mumbai...")
    if lost:
        return report("stash_work", False, f'The spelling is right on main, but the line "{lost}" is gone. The fix should change one word and '
                      f"nothing else. {again(8)}")
    if finished:
        return report("stash_work", True, "Fix shipped on main, and the Lohagad section is finished and merged by now, too.")
    head = git(r, "symbolic-ref", "--short", "HEAD")[1].strip()
    if head != "feature/lohagad":
        return report("stash_work", False, "The fix is on main. Now go back to feature/lohagad.", "feature/lohagad", head or "a detached HEAD")
    entry = stashed(r, "trails.md", "## Lohagad")
    if not section(local(r, "trails.md"), "Lohagad"):
        way = f"It is still in the stash: {pop(entry)}." if entry else again(8)
        return report("stash_work", False, f"Your half-written Lohagad section is not back in trails.md. {way}")
    left = " (git stash list still shows an entry. You have its lines again, so git stash drop can delete it.)" if entry else ""
    report("stash_work", True, f"Fix shipped on main, and your unfinished work is back exactly where you left it.{left}")


def clean_untracked():
    r = "08-stash/trails"
    if not repo_ok("clean_untracked", r, 8):
        return
    if local(r, "ideas.md") is None and not branch_with(r, "ideas.md", "Ideas") and show(r, MAIN, "ideas.md") is None:
        entry = stashed(r, "ideas.md")
        if entry:
            return report("clean_untracked", False, f"ideas.md is not in your folder, but it is not lost: it is in the stash. {pop(entry)} "
                          "brings it back. Then delete only the junk.")
        return report("clean_untracked", False, "ideas.md was deleted too: it was a keeper, and git cannot bring back a file that was never "
                      f"committed. Preview with git clean -n -d first. {again(8)}")
    if not any("monsoon treks" in (text or "") for text in
               [local(r, "ideas.md"), show(r, MAIN, "ideas.md")] + [show(r, "refs/heads/" + b, "ideas.md") for b in branches(r)]):
        return report("clean_untracked", False, f"There is a file called ideas.md, but Meera's ideas are not in it any more: the text is gone. {again(8)}",
                      "her ideas in ideas.md", (local(r, "ideas.md") or "").strip() or "an empty file")
    gone = [f for f in ("README.md", "trails.md") if not (WS / r / f).exists()]
    if gone:
        return report("clean_untracked", False, f"{gone[0]} is gone from your folder, and it is no junk. git restore {gone[0]} brings back the "
                      "version of the last commit.", "README.md, ideas.md, trails.md",
                      ", ".join(sorted(p.name for p in (WS / r).iterdir() if p.name != ".git")))
    left = [p for p in ("preview", "draft.tmp") if (WS / r / p).exists()]
    if left:
        return report("clean_untracked", False, f"{' and '.join(left)} {'are' if len(left) > 1 else 'is'} still in /workspace/{r}.",
                      "preview and draft.tmp gone", ", ".join(left))
    report("clean_untracked", True, "Junk gone, ideas.md kept. A dry run first is the habit that saves you.")


# ---------- chapter 9: remotes ----------

def pull_changes():
    r, server = "09-remotes/trails", "09-remotes/server/trails.git"
    if not repo_ok("pull_changes", r, 9) or not repo_ok("pull_changes", server, 9):
        return
    if is_ancestor(r, RAVI_TREK, MAIN):
        if not section(show(r, MAIN, "trails.md"), "Harishchandragad"):
            return report("pull_changes", False, "Ravi's commit is in your main, but his trail is not in trails.md any more. That happens when a "
                          "conflict is resolved with only one side. Both belong there: git show 312f52a:trails.md prints his section. "
                          "Put it back, then commit.",
                          "Harishchandragad in trails.md", headings(r, MAIN))
        return report("pull_changes", True, "Ravi's Harishchandragad commit is in your main.")
    if not is_ancestor(server, RAVI_TREK, MAIN):
        return report("pull_changes", False, f"Ravi's commit is gone from the server's main: a forced push replaced it. {again(9)}")
    if not exists(r, RAVI_TREK):
        return report("pull_changes", False, f"Your copy, /workspace/{r}, does not have Ravi's commit yet. git fetch downloads it, and git pull also "
                      "brings it into your main.")
    if not halfway("pull_changes", r, "trails.md"):
        head = git(r, "symbolic-ref", "--short", "HEAD")[1].strip()
        report("pull_changes", False, "You have downloaded Ravi's commit: it is on origin/main. But your own main does not have it yet. "
               + ("git pull brings it in." if head == "main" else
                  f"You are {'on the branch ' + head if head else 'on no branch'} now. So git switch main first, and then git pull."))


def push_work():
    r, server = "09-remotes/trails", "09-remotes/server/trails.git"
    if not repo_ok("push_work", r, 9) or not repo_ok("push_work", server, 9):
        return
    if not is_ancestor(server, RAVI_TREK, MAIN):
        return report("push_work", False, f"Ravi's commit is gone from the server's main. Never force a push over others' work. {again(9)}")
    trails, mine = show(server, MAIN, "trails.md") or "", show(r, MAIN, "trails.md") or ""
    if not holds(trails, "Visapur"):
        if halfway("push_work", r, "trails.md"):
            return
        if holds(mine, "Visapur"):
            return report("push_work", False, f"trails.md in your commit still has a conflict marker ({marker(mine)}). Edit out every marker "
                          "line and commit again, before you push." if marker(mine) else "Visapur is committed but not pushed yet." + (
                              "" if is_ancestor(r, RAVI_TREK, MAIN) else " The server refuses your push as long as it has a commit that you do not "
                              "have, Ravi's. So git pull first, and then git push."))
        other = branch_with(r, "trails.md", "Visapur")
        if other:
            return report("push_work", False, f"Visapur is committed on your branch {other}, and main does not have it. Switch to main, merge "
                          f"{other}, and push main.")
        if holds(local(r, "trails.md"), "Visapur"):
            return report("push_work", False, "You have written the Visapur section, but it is not in a commit yet, and git push sends only "
                          "commits. Commit trails.md, then push.")
        if holds(show(server, MAIN, "README.md"), "Visapur"):
            return report("push_work", False, "Your Visapur section is on the server, but in README.md. It belongs in trails.md, at the end, with "
                          "the other trails. Move it, commit, and push again.", "in trails.md", "in README.md")
        return report("push_work", False, "There is no Visapur section on the server yet."
                      + practised(9, holds(show("09-remotes/server/practice.git", MAIN, "trails.md"), "Visapur")))
    if marker(trails):
        return report("push_work", False, f"trails.md on the server still has a conflict marker ({marker(trails)}). Edit out every marker "
                      "line, commit, and push again.")
    if not section(trails, "Rajmachi") or not section(trails, "Kalsubai"):
        return report("push_work", False, "Visapur is on the server, but the other trails are gone from trails.md. (A single > replaces the whole "
                      "file; >> adds to its end.) git restore --source=312f52a trails.md brings back the file as Ravi left it. Then add the Visapur "
                      "section at its end, commit, and push again.", "Rajmachi, Kalsubai, Harishchandragad, Visapur", headings(server, MAIN))
    if not section(trails, "Harishchandragad"):
        return report("push_work", False, "Ravi's trail disappeared from trails.md when the conflict was resolved. Both trails belong there: put "
                      "his section back (git show 312f52a:trails.md prints it), commit, and push again.")
    fault = trail_fault(trails, "Visapur", ["- Distance: 9 km", "- Difficulty: moderate"])
    if fault:
        return report("push_work", False, f"The Visapur section on the server is not right yet. {fault} Correct it, commit, and push again.")
    message = git(server, "log", MAIN, "--format=%s", "-S## Visapur", "--", "trails.md")[1].splitlines()[-1:]
    report("push_work", True, "Your Visapur commit is on the server, on top of Ravi's." + (wish(message[0], later=True) if message else ""))


# ---------- chapter 10: a pull request ----------

def torna(repo, branch):
    """The Torna section of trails.md on a branch ("" if there is none)."""
    return section(show(repo, branch, "trails.md"), "Torna")


def received(server, branch):
    """The newest commit that the server ever received for this branch, also if the branch is deleted there by now; "" if
    it never received it. A hook of the server (setup/10.sh) notes every push. None: a workspace from before that hook."""
    pushes = local(server, "received.txt")
    if pushes is None:
        return None
    news = [line.split()[1] for line in pushes.splitlines() if line.endswith(" " + branch)]
    return next((new for new in reversed(news) if new.strip("0")), "")


def replaced(server, branch):
    """True if a push of this branch took back a commit that the server already had: an amended commit and a forced push."""
    pushes = [line.split() for line in (local(server, "received.txt") or "").splitlines() if line.endswith(" " + branch)]
    return any(exists(server, old) and exists(server, new) and not is_ancestor(server, old, new) for old, new, _ in pushes)


def unreviewed(server):
    """True if Torna came to the server's main before the branch feature/torna did, so that nobody could review it first. The
    server's own list of pushes tells the order. A main that was put right again counts as right."""
    on_branch = on_main = too_early = False
    for line in (local(server, "received.txt") or "").splitlines():
        _, new, ref = (line.split() + ["", "", ""])[:3]
        if ref == "refs/heads/feature/torna":
            on_branch = on_branch or bool(torna(server, new))
        elif ref == MAIN:
            has = bool(torna(server, new))
            too_early = has and (too_early if on_main else not on_branch)
            on_main = has
    return too_early


def headings(repo, branch):
    """The trails in trails.md on a branch, as the page shows them beside the message."""
    return ", ".join(re.findall(r"^##\s*(.+?)\s*$", show(repo, branch, "trails.md") or "", re.M)) or "no trails"


def lost_trails(repo, branch):
    """What to say when the two trails of the start are not in trails.md on this branch any more; None if they are there."""
    text = show(repo, branch, "trails.md")
    gone = [name for name in ("Rajmachi", "Kalsubai") if not section(text, name)]
    if not gone:
        return None
    first = git(repo, "rev-list", "--max-parents=0", "--abbrev-commit", MAIN)[1].split()[0]
    return (f"{' and '.join(gone)} {'are' if len(gone) > 1 else 'is'} gone from trails.md. (A single > replaces the whole file; >> adds to its "
            f"end.) git restore --source={first} trails.md brings the file of the first commit back. Then add the Torna section at its end")


def misprint(text, before):
    """What a reviewer would see at once in trails.md with the Torna section; None if nothing. before: the file as it was at the start."""
    lines = text.splitlines()
    at = [i for i, line in enumerate(lines) if line.startswith("#") and plain(line).startswith("torna")]
    if len(at) > 1:
        return "But the Torna section is in trails.md more than once: every >> adds it again. Keep one of them."
    if not re.match(r"##[^#]", lines[at[0]]):
        return f'But the heading is "{lines[at[0]].strip()}". The other trails have two #, so this one needs them as well: "## Torna".'
    if at[0] and lines[at[0] - 1].strip():
        return 'But there is no empty line in front of "## Torna". The task asks for one, and the other trails have it.'
    if any(line.startswith("#") and plain(line).startswith(("rajmachi", "kalsubai")) for line in lines[at[0]:]):
        return "But Torna stands in front of another trail, and the task asks for it at the end of trails.md."
    for name in ("Rajmachi", "Kalsubai"):
        fault = lacking(section(text, name), [line for line in section(before, name).splitlines() if line.strip()])
        if fault:
            return f"But the branch changes {name}, too, and nobody asked for that. {fault}"
    return None


def push_branch():
    r, server, branch = "10-pull-request/trails", "10-pull-request/server/trails.git", "refs/heads/feature/torna"
    if not repo_ok("push_branch", r, 10) or not repo_ok("push_branch", server, 10):
        return
    if received(server, branch) and unreviewed(server):
        return report("push_branch", False, "Torna was on the server's main before the branch feature/torna came, so nobody could look at it first. In "
                      f"this task main stays as it is, and only the branch is pushed. {again(10)}", "the branch first", "main first")
    if not exists(server, branch):
        sent = received(server, branch)
        if torna(server, MAIN) and done_on(r, "feature/torna"):
            if sent != "":
                return report("push_branch", True, "feature/torna has done its job: reviewed, merged, and deleted on the server.")
            return report("push_branch", False, "Torna is on the server's main, but the server never received the branch feature/torna, so nobody "
                          f"could review it. Push the branch first, and merge it after the review. {again(10)}")
        if torna(server, MAIN):
            return report("push_branch", False, "The Torna commit went straight to the server's main, without a review. It belongs on a branch "
                          f"of its own, feature/torna. {again(10)}")
        if sent and torna(server, sent):
            return report("push_branch", True, "The server has received feature/torna, ready for review. (The branch is deleted there by now.)")
        other = branch_with(server, "trails.md", "## Torna")
        if other:
            return report("push_branch", False, f"The server has your Torna section on a branch called {other}. The task asks for feature/torna. "
                          f"git branch -m {other} feature/torna renames your branch, and git push -u origin feature/torna sends it under its "
                          "new name.", "feature/torna", other)
        return report("push_branch", False, "The server has no feature/torna branch yet. Commit on that branch, and push it with git push -u, "
                      "the name of the remote and the name of the branch." + practised(10, exists("10-pull-request/server/practice.git", branch)))
    trails = show(server, branch, "trails.md")
    if not holds(trails, "Torna"):
        return report("push_branch", False, "The server has the branch feature/torna, but there is no Torna section in its trails.md. Commit the "
                      "section on the branch, and push the branch again.")
    fault = trail_fault(trails, "Torna", ["- Distance: 7 km", "- Difficulty: moderate"])
    if fault:
        return report("push_branch", False, f"The Torna section on the server's feature/torna is not right yet. {fault} Correct it on the branch, "
                      "commit, and push the branch again.")
    lost = lost_trails(server, branch)
    if lost:
        return report("push_branch", False, f"Torna is on the branch, but {lost}, commit, and push the branch again.", "Rajmachi, Kalsubai, Torna",
                      headings(server, branch))
    fault = misprint(trails, show(server, TORNA_START, "trails.md"))
    if fault:
        return report("push_branch", False, f"The server has the branch. {fault} Correct it on the branch, commit, and push the branch again.")
    linked = f" {branch}\n" in git(r, "config", "--get-regexp", r"^branch\..*\.merge$")[1]
    if not linked and exists(r, branch):
        return report("push_branch", False, "The server has the branch. But your own feature/torna has no upstream yet, so a plain git push will not "
                      "work on it later. Push it once more, with -u: that sets the link.",
                      "[origin/feature/torna] in git branch -vv", "no upstream")
    report("push_branch", True, "The branch is on the server, ready for review.")


def merge_reviewed():
    r, server, branch = "10-pull-request/trails", "10-pull-request/server/trails.git", "refs/heads/feature/torna"
    if not repo_ok("merge_reviewed", r, 10) or not repo_ok("merge_reviewed", server, 10):
        return
    tip, merged = rev(server, branch), torna(server, MAIN)
    damaged = next((ref for ref in [MAIN] * bool(merged) + [branch] * bool(tip) if lost_trails(server, ref)), None)
    if damaged:
        where = ", commit, and push the branch. Then merge it into main, and push main." if tip else (
            ". Do that on a new branch, commit, merge the branch into main, and push main.")
        return report("merge_reviewed", False, f"Torna is there, but {lost_trails(server, damaged)}{where}", "Rajmachi, Kalsubai, Torna",
                      headings(server, damaged))
    if not tip:  # not pushed yet, or merged and deleted on the server
        if holds(merged, SEASON) and done_on(r, "feature/torna"):
            return report("merge_reviewed", True, "Reviewed, fixed, merged and pushed: a pull request, end to end.")
        if merged and done_on(r, "feature/torna"):
            return report("merge_reviewed", False, f"Torna is on the server's main, but without what the review asked for. {lacking(merged, [SEASON])} "
                          "The branch is deleted by now, so make a new one for the correction, merge it into main, and push.")
        if torna(r, MAIN) and done_on(r, "feature/torna"):
            return report("merge_reviewed", False, "Your main has the merge, but the server's main does not: push main.")
        return report("merge_reviewed", False, "The server has no feature/torna branch to merge. Push the branch first (the task before this one).")
    fault = lacking(torna(server, branch), [SEASON])
    if fault:
        if holds(torna(r, branch), SEASON):
            return report("merge_reviewed", False, "Torna's best season is committed on your feature/torna, but the server's copy of the branch "
                          "does not have it yet, so the reviewer cannot see it. Push the branch.")
        if holds(section(local(r, "trails.md"), "Torna"), SEASON) and "trails.md" in git(r, "diff", "HEAD", "--name-only")[1].split():
            return report("merge_reviewed", False, "Torna's best season is in your folder, but in no commit yet. Commit it on feature/torna, and "
                          "push the branch: only then the reviewer can see it.")
        return report("merge_reviewed", False, f"The review asked for Torna's best season, on the server's feature/torna. {fault} Put it "
                      "right on the branch, commit, and push the branch.")
    if sum(plain(line) == plain(SEASON) for line in torna(server, branch).splitlines()) > 1:
        return report("merge_reviewed", False, "Torna's best season is there twice. Take one of the two lines out on the branch, commit, and push the "
                      "branch.")
    if is_ancestor(server, branch, MAIN) and not holds(merged, SEASON):
        return report("merge_reviewed", False, "feature/torna is merged into main, but the text of main does not have Torna's best season: the merge "
                      "left it out, or a later commit took it away. On main, git restore --source=feature/torna trails.md brings the text back. Then "
                      "add it, commit it, and push main.",
                      "Rajmachi, Kalsubai, Torna", headings(server, MAIN))
    if is_ancestor(server, branch, MAIN):
        return report("merge_reviewed", True, "Reviewed, fixed, merged and pushed: a pull request, end to end." + (
            " (You replaced the commit that was already pushed. Then a reviewer cannot see what is new since the last look. A new commit and a plain git "
            "push show it.)" if replaced(server, branch) else ""))
    if is_ancestor(r, tip, MAIN):
        return report("merge_reviewed", False, "Your main has the merge, but the server's main does not: push main.")
    if halfway("merge_reviewed", r, "trails.md", branch if exists(r, branch) else None):
        return
    if holds(torna(r, MAIN), SEASON):
        return report("merge_reviewed", False, "Your main has the Torna text, but not the commits of feature/torna (a squash, or typed again?). "
                      "For this task, merge the branch itself: on main, git merge with its name, then push.")
    report("merge_reviewed", False, "The reviewed branch is not merged into main on the server yet. Switch to main, merge feature/torna, push.")


# ---------- chapter 11: rebase ----------

def sinhagad_tip(r):
    """The newest commit of the Sinhagad work: the tip of its branch, also under a new name; or its last commit on main,
    when the finished branch was merged and deleted."""
    if exists(r, "refs/heads/feature/sinhagad"):
        return "refs/heads/feature/sinhagad"
    other = branch_with(r, "trails.md", "## Sinhagad")
    if other:
        return "refs/heads/" + other
    if section(show(r, MAIN, "trails.md"), "Sinhagad"):
        return git(r, "log", "-1", "--no-merges", "--format=%H", f"{LATEST_MAIN}..{MAIN}", "--", "trails.md")[1].strip() or None
    return None


def on_latest_main(task, r):
    """The newest commit of the Sinhagad work, if it starts from the latest main. If not: reports, and returns None."""
    if halfway(task, r, "trails.md"):
        return None
    tip = sinhagad_tip(r)
    if not is_ancestor(r, LATEST_MAIN, MAIN):
        report(task, False, "main itself was moved: it no longer has the commit 181b8a1 that everyone else knows. Put main back with git switch "
               "main and git reset --hard 181b8a1. Then switch to feature/sinhagad, and rebase that branch onto main.")
    elif not tip:
        report(task, False, f"The feature/sinhagad branch is missing. {again(11)}")
    elif is_ancestor(r, OLD_SINHAGAD, MAIN):
        report(task, False, "The branch was merged into main. In this chapter it is the other way round: main stays where it is, and the branch "
               "moves. Take main back with git switch main and git reset --hard 181b8a1. Then git switch feature/sinhagad, and git rebase main.")
    elif not is_ancestor(r, LATEST_MAIN, tip):
        report(task, False, f"feature/sinhagad, in /workspace/{r}, does not start from the latest main yet. On that branch: git rebase main.")
    elif rev(r, tip) == rev(r, LATEST_MAIN) and section(local(r, "trails.md"), "Sinhagad"):  # after git reset --soft main, or without --soft
        report(task, False, "The three commits are taken back, and their changes are in your folder" + (
            ", staged. One step is missing: git commit, with one clear message." if "trails.md" in staged(r) else
            ". Two steps are missing: stage trails.md, and commit it, with one clear message."))
    else:
        return tip
    return None


def sinhagad_fault(r, tip):
    """What is wrong with the files of the branch, or None. The branch should change only trails.md compared with main: a
    squash with git reset --soft main done before the rebase stages the branch's old files, so its one commit quietly
    undoes main's work (tips.md deleted)."""
    fault = trail_fault(show(r, tip, "trails.md"), "Sinhagad", ["- Distance: 6 km", "- Difficulty: moderate", "- Best season: all year"])
    if fault:
        return f"The Sinhagad section on the branch is not complete any more. {fault} Write it back and commit, or start again. {again(11)}"
    extra = [n for n in git(r, "diff", "--name-only", LATEST_MAIN, tip)[1].splitlines() if n != "trails.md"]
    if extra:
        return (f"feature/sinhagad undoes work from main ({', '.join(extra)}). That happens when git reset --soft main runs before the rebase: "
                f"the staged files are the branch's old ones. {again(11)}. Rebase first, and then squash.")
    return None


def rebase_branch():
    r = "11-rebase/trails"
    tip = repo_ok("rebase_branch", r, 11) and on_latest_main("rebase_branch", r)
    if not tip:
        return
    if git(r, "log", "--merges", "--format=%h", f"{LATEST_MAIN}..{tip}")[1].strip():
        return report("rebase_branch", False, "main was merged into the branch, so the branch has a merge commit, and the graph is not one line. "
                      "Run git rebase main on the branch now: it replays your commits and leaves the merge out.")
    fault = sinhagad_fault(r, tip)
    if fault:
        return report("rebase_branch", False, fault)
    report("rebase_branch", True, "feature/sinhagad now sits on top of the latest main: a straight line of history.")


def squash_commits():
    r = "11-rebase/trails"
    tip = repo_ok("squash_commits", r, 11) and on_latest_main("squash_commits", r)
    if not tip:
        return
    subjects = git(r, "log", "--format=%s", f"{LATEST_MAIN}..{tip}")[1].splitlines()
    merged = is_ancestor(r, tip, MAIN)  # the finished branch may already be merged into main, and deleted
    if not subjects:
        return report("squash_commits", False, f"feature/sinhagad has no commit of its own any more. {again(11)}")
    if len(subjects) != 1:
        way = ""
        if merged and tip.startswith("refs/"):
            way = (" The branch is already merged into main, so first take main back: git switch main, git reset --hard 181b8a1, "
                   "git switch feature/sinhagad.")
        elif merged:
            way = (" The branch is already merged into main and deleted, so first make it again and take main back: git switch -c "
                   "feature/sinhagad, git branch -f main 181b8a1.")
        elif section(show(r, MAIN, "trails.md"), "Sinhagad"):
            way = (" You made the one commit on main, and the branch still has the three. Take main back first: git switch main, git reset --hard "
                   "181b8a1, git switch feature/sinhagad. Then squash on the branch.")
        return report("squash_commits", False, f"feature/sinhagad has {len(subjects)} commits ahead of main. Make them one.{way}", "1", str(len(subjects)))
    tells = tells_of(subjects[0], SINHAGAD)
    if tells == "no" or is_vague(subjects[0]):
        return report("squash_commits", False, "One commit, good. Now give it a message that says what it adds, like \"Add Sinhagad\": git commit "
                      "--amend opens the message again.", "a clear message", subjects[0])
    fault = sinhagad_fault(r, tip)
    if fault:
        return report("squash_commits", False, fault)
    note = " And main has it already." if merged else ""
    if git(r, "log", "-1", "--format=%an", tip)[1].strip() != "Meera":
        note += (" (Its author is not Meera any more, although it is her work. While nobody else has the commit, git commit --amend --no-edit "
                 "--author='Meera <meera@trails.example>' gives her name back.)")
    if tells == "perhaps":
        note += (" One thing to look at: Check did not find in its message what the commit adds, the Sinhagad trail. If yours says that in other "
                 "words, all is well.")
    elif re.search(r"\bwip\b(?!.*\b(over|finish|complet|done|ready|no more|end))", subjects[0].lower()):
        note += " (\"wip\" tells a reader that the work goes on. git commit --amend opens the message, and you can take the word out.)"
    report("squash_commits", True, f"One {'clear ' if tells == 'yes' else ''}commit, \"{subjects[0]}\", instead of three wip ones.{note}")


# ---------- chapter 12: inside git ----------

def hash_answer(task, file, path, what):
    """Checks an answer file that should hold the hash of an object of the last commit: HEAD^{tree}, or HEAD:trails.md."""
    folder = "12-inside-git"
    r = f"{folder}/trails"
    if not repo_ok(task, r, 12):
        return
    text = answer(folder, file)
    if not text:
        return report(task, False, f"Write the hash of the {what} into /workspace/{folder}/{file} (next to the trails folder).")
    got = the_hash(text)
    if not got:
        return report(task, False, "Write just the hash, at least 7 characters.", "a hash", text)

    def is_(ref):
        """True if the answer is the hash of this object, in the newest commit or in the one that the chapter began with."""
        return any(git(r, "rev-parse", "-q", "--verify", commit + ref)[1].startswith(got) for commit in ("HEAD", INSIDE))
    if is_(path):
        return report(task, True, f"Right: {got[:12]}, the name of the {what}, computed from its content.{inside(folder, file)}")
    if is_(""):
        return report(task, False, f"That is the commit's hash. You need the hash of the {what}: git cat-file -p HEAD shows the way.")
    if is_("~1"):
        return report(task, False, f"That is the parent's hash: the commit before the last one, and not the {what}.")
    if is_("~1^{tree}"):
        return report(task, False, "That is the tree of the commit before the last one. Look at the last commit: git cat-file -p HEAD.",
                      f"the hash of the {what}", got)
    if path == ":trails.md" and hashlib.sha1((show(r, "HEAD", "trails.md") or "").encode()).hexdigest().startswith(got):
        return report(task, False, "That is the SHA-1 of the file alone. For a blob, Git puts the word blob, the length and a zero byte in front of "
                      "the content, and hashes all of it. git cat-file -p with the hash of the tree shows the blob's real name.",
                      f"the hash of the {what}", got)
    for ref, is_the in (("^{tree}", "tree of the last commit, and not of a file. That tree lists the files with their hashes"),
                        (":README.md", "blob of README.md"), (":trails.md", "blob of trails.md, one file. The tree is the list with its name")):
        if is_(ref):
            return report(task, False, f"That is the hash of the {is_the}.", f"the hash of the {what}", got)
    if git(f"{folder}/practice", "cat-file", "-e", got)[0]:
        return report(task, False, "That hash belongs to the practice repository. Go to the other one with cd /workspace/12-inside-git/trails, and "
                      "look again.", f"the hash of the {what} in trails", got)
    report(task, False, f"That is not the hash of the {what}.", "the hash git shows", got)


def tree_hash():
    hash_answer("tree_hash", "answer-tree.txt", "^{tree}", "tree")


def blob_hash():
    hash_answer("blob_hash", "answer-blob.txt", ":trails.md", "trails.md blob")


# ---------- chapter 13: good habits ----------

def gitignore_files():
    r = "13-good-habits/trails"
    if not repo_ok("gitignore_files", r, 13):
        return
    committed, here = show(r, "HEAD", ".gitignore"), local(r, ".gitignore")
    if committed is None:
        other = next((b for b in branches(r) if show(r, "refs/heads/" + b, ".gitignore")), None)
        if other:
            return report("gitignore_files", False, f"Your .gitignore is committed on the branch {other}, and the branch you are on does not have "
                          f"it. git merge {other} brings it in.")
        return report("gitignore_files", False, "Your .gitignore is not committed yet, so nobody else has the rules. Add it and commit it."
                      if here is not None else "There is no .gitignore at the top of the repository yet. Write it, then add and commit it.")
    if committed != here:
        return report("gitignore_files", False, "Your .gitignore has changes that are not committed yet. Add it and commit it again.",
                      (here or "no file").strip(), committed.strip())
    for path in ("node_modules/marked/index.js", "build.log", ".env"):
        if not ignored(r, path):
            name = path.split("/")[0]
            return report("gitignore_files", False, f"{path} is not ignored by your .gitignore.{pattern_slip(committed, name)} Correct the file, and "
                          "commit it again.", "ignored", "not ignored")
    if not ignored(r, "node_modules/semver/LICENSE"):
        return report("gitignore_files", False, "node_modules/marked/index.js is ignored, but the next file that the tool brings, such as "
                      "node_modules/semver/LICENSE, would not be. The task asks for the folder with everything in it: name the folder node_modules "
                      "itself.",
                      "node_modules/semver/LICENSE ignored", "node_modules/semver/LICENSE not ignored")
    if not ignored(r, "deploy.log"):
        return report("gitignore_files", False, "build.log is ignored, but another log file, such as deploy.log, would not be. The task asks for "
                      "every file that ends in .log: a star stands for any name.", "deploy.log ignored", "deploy.log not ignored")
    if not ignored(r, "site/deploy.log"):
        return report("gitignore_files", False, "Logs at the top of the repository are ignored, but a log in a folder, such as site/deploy.log, is "
                      "not. A slash in front of a pattern means \"only at the top\": leave it out.", "site/deploy.log ignored",
                      "site/deploy.log not ignored")
    bad = [f for f in git(r, "ls-files")[1].splitlines() if f.startswith("node_modules/") or f in ("build.log", ".env")]
    if bad:
        return report("gitignore_files", False, f"{bad[0]} is already committed. Ignoring does not untrack: take it out of git with "
                      "git rm --cached (and -r for a folder), then commit.")
    if ignored(r, "visapur.md"):
        return report("gitignore_files", False, "Your .gitignore ignores too much: Git would not see a new page either, such as visapur.md, and nobody "
                      "would notice. Name only the three things from the task, and commit the file again.", "visapur.md not ignored",
                      "visapur.md ignored")
    if ignored(r, ".gitattributes"):
        return report("gitignore_files", False, "Your .gitignore ignores too much: every name that begins with a dot. Other files with such a name "
                      "belong in the repository, for example .gitattributes, at the end of this chapter. Name only .env, and commit the file again.",
                      ".gitattributes not ignored",
                      ".gitattributes ignored")
    gone = [p for p in (".env", "build.log", "node_modules") if not (WS / r / p).exists()]
    if gone:
        had = git(r, "log", "--all", "--format=%h", "--diff-filter=A", "--", gone[0])[1].split()  # the commit that added it, if there is one
        back = (f"git rm without --cached deletes a file from the disk, too. The commit {had[0]} still has it, so this brings it back: git restore "
                f"--source={had[0]} {' '.join(gone)}") if had else again(13)
        return report("gitignore_files", False, f"The rules are right, but {gone[0]} is gone from your folder, and all three things should stay on the "
                      f"disk. {back}", "still on disk", f"{', '.join(gone)} missing")
    report("gitignore_files", True, "Dependencies, logs and secrets can never be committed by accident now.")


def tag_release():
    r, tag = "13-good-habits/trails", "refs/tags/v1.0"
    if not repo_ok("tag_release", r, 13):
        return
    if not git(r, "rev-parse", "-q", "--verify", tag)[0]:
        tags = git(r, "tag")[1].splitlines()
        close = next((t for t in tags if re.search(r"(?<![0-9.])1([._-]0)*$", t)), None)  # 1.0, V1.0, v1 or release-1.0, but not v0.1
        hint = practised(13, git("13-good-habits/practice", "rev-parse", "-q", "--verify", tag)[0])
        if close:
            hint = f" You have a tag called {close}, and the task asks for v1.0: delete it with git tag -d {close}, and tag again under the right name."
        elif exists(r, "refs/heads/v1.0"):
            hint = " You have a branch with that name. A branch moves on with every commit, and a release must not. Delete it with git branch -d v1.0, " \
                   "and make a tag: git tag -a."
        elif not hint and not tags:
            hint = " git tag takes the new name first, and the hash of the commit at the very end."
        return report("tag_release", False, f"There is no tag called v1.0 in /workspace/{r}.{hint}", "v1.0", ", ".join(tags) or "no tags")
    if git(r, "cat-file", "-t", tag)[1].strip() != "tag":
        return report("tag_release", False, "v1.0 is a lightweight tag. A release tag should be annotated (-a, with a message). "
                      "Delete it with git tag -d v1.0 and tag again.", "annotated", "lightweight")
    if subject(r, tag) != "Ready for the first release":
        return report("tag_release", False, "v1.0 points at the wrong commit. Without a hash, git tag marks the commit you are "
                      "on (after the .gitignore task, that is your .gitignore commit). Delete it with git tag -d v1.0, then tag "
                      "the hash of \"Ready for the first release\".", "Ready for the first release", subject(r, tag))
    if not git(r, "for-each-ref", "--format=%(contents)", tag)[1].strip():
        return report("tag_release", False, "v1.0 has an empty message, so nobody can read there what was released. Delete it with git tag -d v1.0, "
                      "and tag again with some words behind -m.", "a message", "no message")
    report("tag_release", True, "v1.0 is tagged, annotated, on exactly the commit that was released.")


# ---------- chapter 14: capstone ----------

def key_was_pushed(task, server):
    """Reports and returns True if the server ever received the commit with the key, also if a forced push hid it again."""
    if not git(server, "cat-file", "-e", LEAK + "^{commit}")[0]:
        return False
    report(task, False, "The key reached the server: it has received the commit a0aa73b. A push cannot be taken back, so in real life this key "
           f"would have to be replaced at once. Here you may try again, and clean before you push. {again(14)}")
    return True


def leaky_commits(repo):
    return git(repo, "log", MAIN, "--format=%h %s", "--", "credentials.json")[1].strip()


def capstone_clean():
    r, server = "14-capstone/trails", "14-capstone/server/trails.git"
    if not repo_ok("capstone_clean", r, 14) or not repo_ok("capstone_clean", server, 14) or key_was_pushed("capstone_clean", server):
        return
    if halfway("capstone_clean", r, "tips.md"):
        return
    pushed = by_message(server, "Add the README and two trails", MAIN)
    if not pushed or not is_ancestor(r, pushed, MAIN):
        return report("capstone_clean", False, f"The pushed commit is gone from main. Rewrite only the commits that are not pushed. {again(14)}")
    if leaky_commits(r):
        return report("capstone_clean", False, "credentials.json is still in a commit on main. Removing it in a later commit is not enough.",
                      "no commit with credentials.json", leaky_commits(r))
    tips = show(r, MAIN, "tips.md")
    if not holds(tips, TIPS):
        if holds(local(r, "tips.md"), TIPS):
            return report("capstone_clean", False, "The key is out of the history. But tips.md is only in your folder now, and in no commit on main. "
                          "Commit it, with a clear message.", "tips.md in a commit", "tips.md not committed")
        what = "tips.md was lost while cleaning. Keep it; only the credentials must go." if tips is None else "tips.md is not the same as before."
        return report("capstone_clean", False, f"{what} git show a0aa73b:tips.md > tips.md brings Ravi's text back. Then add the file and commit.",
                      TIPS, (tips or "no tips.md").strip())
    mine = git(r, "log", "--no-merges", "--format=%h %s", f"{pushed}..{MAIN}")[1].splitlines()
    empty = [c for c in mine if not git(r, "diff-tree", "-r", "--no-commit-id", "--name-only", c.split()[0])[1].strip()]
    if empty:
        return report("capstone_clean", False, f"The key is out of the history. But main still has an empty commit, {empty[0]}: it changes nothing, "
                      "and it makes a reader ask which credentials. git rebase -i origin/main opens the list of your commits. Delete the "
                      "line of the empty one, and save.",
                      "only your clean commit", ", ".join(mine))
    tidy = git(r, "log", "--format=%s", f"{pushed}..{MAIN}", "--", "tips.md")[1].splitlines()[:1]
    report("capstone_clean", True, "The leaked file is gone from every commit on main, and the pushed history is untouched."
           + (wish(tidy[0]) if tidy else ""))


def capstone_release():
    r, server, tag = "14-capstone/trails", "14-capstone/server/trails.git", "refs/tags/v2.0"
    if not repo_ok("capstone_release", r, 14) or not repo_ok("capstone_release", server, 14) or key_was_pushed("capstone_release", server):
        return
    if leaky_commits(r):
        return report("capstone_release", False, "Clean the history first (the task before this one): credentials.json is still in a commit on "
                      "main. Do not push yet.")
    if not holds(show(r, MAIN, "maps.md"), MAPS) and is_ancestor(r, "0048c8d", MAIN):
        return report("capstone_release", False, "feature/maps is merged, but Meera's page is not on main as she wrote it: a later commit changed or "
                      "deleted maps.md. On main, git restore --source=0048c8d maps.md brings it back. Then add it and commit it.")
    if not holds(show(r, MAIN, "maps.md"), MAPS):
        return report("capstone_release", False, "main does not have Meera's maps page yet. Switch to main and merge feature/maps.")
    marked = rev(server, tag)
    if not holds(show(server, MAIN, "maps.md"), MAPS):
        return report("capstone_release", False, "The server has v2.0, but its main does not have the maps page yet. Push main too." if marked
                      else "The server's main does not have the maps page yet. Tag your main as v2.0 (annotated), then push main and the tag.")
    if not marked:
        close = next((t for t in git(r, "tag")[1].splitlines() if t != "v2.0" and re.search(r"(?<![0-9.])2([._-]0)*$", t)), None)  # 2.0, V2.0, v2
        if close:
            return report("capstone_release", False, f"You have a tag called {close}, and the task asks for v2.0. Delete it on the server, if it is "
                          f"there (git push origin --delete {close}), and here (git tag -d {close}). Then tag main again under the right "
                          "name, and push that tag.", "v2.0", close)
        return report("capstone_release", False, "v2.0 exists only on your machine: a plain git push does not send tags. Push it by its name."
                      if exists(r, tag) else "The server has the new main, but no v2.0 yet. Tag main (annotated), then push the tag.")
    retag = "Replace the tag: git push origin --delete v2.0, then git tag -d v2.0, then tag the newest commit on main and push the tag again."
    if git(server, "cat-file", "-t", tag)[1].strip() != "tag":
        return report("capstone_release", False, "v2.0 is a lightweight tag: it does not record who released it, or why. It should be annotated "
                      f"(-a, with a message). {retag}", "annotated", "lightweight")
    if marked != rev(server, MAIN):
        if is_ancestor(server, MAIN, marked):
            return report("capstone_release", False, "v2.0 marks a commit that the server's main does not have yet. Push main too.")
        # Commits after the release are fine, if the marked version is on main and has everything.
        if not (is_ancestor(server, marked, MAIN) and holds(show(server, marked, "maps.md"), MAPS) and holds(show(server, marked, "tips.md"), TIPS)):
            return report("capstone_release", False, f"v2.0 marks \"{subject(server, tag)}\", and not the newest commit on main. (Was the tag made "
                          f"before the merge?) {retag}", subject(server, MAIN), subject(server, tag))
    report("capstone_release", True, "Clean history, the maps feature merged, v2.0 tagged and pushed. That is a release.")


CHECKS = [first_repo, first_commit, commit_hours, stage_part, find_author, find_commit, combo_branch, merge_combo,
          resolve_conflict, combine_both, undo_secret, discard_changes, revert_bad, rescue_commit, stash_work, clean_untracked,
          pull_changes, push_work, push_branch, merge_reviewed, rebase_branch, squash_commits, tree_hash, blob_hash,
          gitignore_files, tag_release, capstone_clean, capstone_release]

for check in CHECKS:
    if not WANTED or check.__name__ in WANTED:
        check()
