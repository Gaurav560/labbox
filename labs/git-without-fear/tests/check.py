"""Live checks for git-without-fear (Trails, a trekking website): read the learner's real repositories (mounted
read-only) with plain, read-only git commands. Never runs learner code. Only the tasks in LABBOX_TASKS run."""
import json
import os
import re
import subprocess
from pathlib import Path

WS = Path("/check/workspace")
WANTED = {t for t in os.environ.get("LABBOX_TASKS", "").split(",") if t}
FOLDERS = ["", "01-why-version-control", "02-commits", "03-history", "04-branches", "05-merge-conflicts", "06-undo-local",
           "07-undo-shared", "08-stash", "09-remotes", "10-pull-request", "11-rebase", "12-inside-git", "13-good-habits",
           "14-capstone"]

RULES = "# Safety rules\n\n1. Tell someone where you are going.\n2. Carry two litres of water.\n3. Start back before 3 pm.\n"
NOTES = "Ideas for later:\n- a map page\n"
MONSOON = "Monsoon treks: carry a raincoat and check the forecast"
SEASON = "- Best season: October to February"
TIPS = "Start early. Carry water."
MAPS = "Rajmachi: from Lonavala station"
MARKERS = re.compile(r"^(<<<<<<<|=======|>>>>>>>)", re.M)
# Commits that the setups make. Their authors and dates are fixed, so everyone has the same hashes.
LATEST_MAIN = "181b8a1"  # chapter 11: "Say where the Sahyadri are"
LEAK = "a0aa73b"  # chapter 14: the commit with the key


def report(task, passed, message, expected=None, actual=None):
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"], r["actual"] = expected, actual
    print("@@RESULT " + json.dumps(r), flush=True)


def git(repo, *args):
    """(ok, stdout) of a read-only git command in a repository, given as a path relative to the workspace."""
    p = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(WS / repo), *args], capture_output=True, text=True, timeout=10)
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


def local(repo, path):
    """A file as it is in the learner's folder, committed or not; None if it is not there."""
    p = WS / repo / path
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else None


def answer(folder, name):
    text = local(folder, name)
    return text.strip() if text is not None else None


def been_on(repo, branch):
    """True if this copy was once on that branch (HEAD's reflog says so, also after the branch was deleted)."""
    return f" to {branch}\n" in git(repo, "log", "-g", "--format=%gs", "HEAD")[1]


def again(chapter):
    """How to begin one chapter again. Lighter than Reset lab, which also empties the other chapters."""
    return f"To begin the chapter again: bash /lab/setup/{chapter:02}.sh, then cd /workspace/{FOLDERS[chapter]}/trails"


def repo_ok(task, repo, chapter):
    if (WS / repo / ".git").is_dir() or (WS / repo / "HEAD").is_file():
        return True
    report(task, False, f"/workspace/{repo} is missing, or it is not a repository any more. {again(chapter)}")
    return False


# ---------- chapter 1: why version control ----------

def first_repo():
    r = "01-why-version-control/trails"
    if (WS / r / ".git").is_dir():
        return report("first_repo", True, "trails is a git repository: it can now remember every version.")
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
    if not (WS / r / ".git").is_dir():
        return report("first_commit", False, "Make the repository first (the task before this one).")
    if not exists(r, "HEAD"):
        staged = git(r, "ls-files")[1].splitlines()
        if staged:
            return report("first_commit", False, f"Staged, but not committed yet: {', '.join(staged)}. "
                          "Save what is staged with git commit -m and a message.")
        return report("first_commit", False, "The repository has no commits yet. Add both files, then commit them.")
    files = git(r, "ls-tree", "--name-only", "HEAD")[1].splitlines()
    missing = [f for f in ("README.md", "trails.md") if f not in files]
    if missing:
        return report("first_commit", False, f"The last commit does not have {missing[0]}. Add it and commit once more: "
                      "a second commit is fine.", "README.md and trails.md", ", ".join(files) or "nothing")
    report("first_commit", True, "Your first commit: both files, saved with who, when and why.")


# ---------- chapter 2: commits ----------

def commit_hours():
    r = "02-commits/trails"
    if not repo_ok("commit_hours", r, 2):
        return
    content = show(r, "main", "rules.md")
    if content is None:
        return report("commit_hours", False, "rules.md is not in any commit on main yet. git add it, then git commit.")
    if content != RULES:
        return report("commit_hours", False, "rules.md on main is different from the file you were given.", RULES, content)
    commits = git(r, "log", "main", "--format=%H", "--", "rules.md")[1].split()
    names = git(r, "show", "--name-only", "--format=", commits[-1])[1].splitlines() if commits else []
    others = [n for n in names if n != "rules.md"]
    if others:
        return report("commit_hours", False, f"The commit with rules.md also has {' and '.join(others)} in it. The rules should be "
                      f"a commit of their own: stage only rules.md, by its name. {again(2)}", "rules.md", ", ".join(names))
    messages = git(r, "log", "main", "--format=%B", "--", "rules.md")[1]
    if "rule" not in messages.lower():
        return report("commit_hours", False, "Say what the commit does: its message should mention the rules. If it is your last "
                      "commit, git commit --amend -m 'A better message' gives it a new one.",
                      "a message about the safety rules", messages.strip())
    report("commit_hours", True, "Committed, with a message that says what and why.")


def stage_part():
    r = "02-commits/trails"
    if not repo_ok("stage_part", r, 2):
        return
    trails = show(r, "main", "trails.md") or ""
    if "## Harishchandragad" not in trails:
        return report("stage_part", False, "The new trail (Harishchandragad) is not committed on main yet.")
    if show(r, "main", "notes.txt") != NOTES:
        return report("stage_part", False, "notes.txt was committed too. Only trails.md belonged in that commit: stage one file "
                      f"by its name. {again(2)}", "notes.txt unchanged in git", "notes.txt committed")
    if "ask Ravi" not in (local(r, "notes.txt") or ""):
        return report("stage_part", False, "Your private line in notes.txt is gone from the folder. It should stay there, just "
                      f"not in git. {again(2)}")
    report("stage_part", True, "One commit, one change: the trail went in, the scratch notes stayed out.")


# ---------- chapter 3: history ----------

def misplaced(task, folder, name):
    """Reports and returns True if the answer file was written inside the repository, not next to it."""
    if local(f"{folder}/trails", name) is None:
        return False
    report(task, False, f"{name} is inside the trails repository, but it belongs next to the trails folder. This moves it: "
           f"mv /workspace/{folder}/trails/{name} /workspace/{folder}/")
    return True


def find_author():
    r = "03-history/trails"
    if not repo_ok("find_author", r, 3):
        return
    got = answer("03-history", "answer-author.txt")
    if not got:
        if misplaced("find_author", "03-history", "answer-author.txt"):
            return
        return report("find_author", False, "Write the name into /workspace/03-history/answer-author.txt (next to the trails folder).")
    if got.lower() == "ravi":
        return report("find_author", True, "Ravi changed it, in \"Update Rajmachi's distance\": blame shows who touched a line last.")
    words = set(re.findall(r"[a-z]+", got.lower()))
    if "ravi" in words and not words & {"asha", "meera", "learner"}:
        return report("find_author", False, "Right person. Now write just the first name into the file, and nothing else.", "a first name", got)
    if words & {"learner", "committed"}:
        return report("find_author", False, "That is you: you have already changed the line yourself. The question is who wrote 51 km "
                      "before you. git log -S '51 km' shows that commit, and git show with its hash shows its author.", "a first name", got)
    report("find_author", False, "That is not who changed the distance line last. Run git blame on trails.md and read that line.",
           "a first name", got)


def find_commit():
    r = "03-history/trails"
    if not repo_ok("find_commit", r, 3):
        return
    removed = by_message(r, "Tidy up the Rajmachi section")
    added = by_message(r, "Add a water point to Rajmachi")
    got = (answer("03-history", "answer-commit.txt") or "").lower()
    if not got:
        if misplaced("find_commit", "03-history", "answer-commit.txt"):
            return
        return report("find_commit", False, "Write the commit's hash (the first 7 characters are enough) into "
                      "/workspace/03-history/answer-commit.txt.")
    if len(got) < 7 or not re.fullmatch(r"[0-9a-f]+", got):
        return report("find_commit", False, "Write just the hash: at least 7 of its characters, like 1a2b3c4.", "a hash", got)
    if added and added.startswith(got):
        return report("find_commit", False, "That is the commit that added the water point. You need the one that removed it: "
                      "git log -S shows both, newest first.")
    if removed and removed.startswith(got):
        return report("find_commit", True, "Found it: Meera's \"tidy up\" removed the water point. git log -S finds when text came or went.")
    report("find_commit", False, "That hash is not the commit that removed the water point line.", "a hash from git log -S", got)


# ---------- chapter 4: branches ----------

def combo_branch():
    r = "04-branches/trails"
    if not repo_ok("combo_branch", r, 4):
        return
    on_main = show(r, "main", "monsoon.md")
    if not exists(r, "refs/heads/feature/monsoon"):
        if MONSOON in (on_main or "") and been_on(r, "feature/monsoon"):
            return report("combo_branch", True, "The monsoon page grew on its own branch. It is merged, and you tidied the branch away.")
        return report("combo_branch", False, "There is no branch called feature/monsoon.", "feature/monsoon",
                      ", ".join(git(r, "branch", "--format=%(refname:short)")[1].splitlines()))
    content = show(r, "feature/monsoon", "monsoon.md")
    if content is None:
        if on_main is not None:
            return report("combo_branch", False, "monsoon.md was committed on main, not on feature/monsoon. git branch makes "
                          "a branch but leaves you where you were; git switch -c makes it and moves you onto it. "
                          f"{again(4)}, and start with git switch -c feature/monsoon.")
        return report("combo_branch", False, "monsoon.md is not committed on feature/monsoon. git status shows where you are, and "
                      "whether the file is still untracked: a new file needs git add before git commit.")
    if MONSOON not in content:
        return report("combo_branch", False, "monsoon.md needs the line from the task.", MONSOON, content.strip())
    report("combo_branch", True, "The monsoon page lives on its own branch.")


def merge_combo():
    r = "04-branches/trails"
    if not repo_ok("merge_combo", r, 4):
        return
    if not exists(r, "refs/heads/feature/monsoon"):
        if MONSOON in (show(r, "main", "monsoon.md") or "") and been_on(r, "feature/monsoon"):
            return report("merge_combo", True, "feature/monsoon is merged into main, and the finished branch is deleted: well tidied.")
        return report("merge_combo", False, "Make the feature/monsoon branch first.")
    if show(r, "feature/monsoon", "monsoon.md") is None:
        return report("merge_combo", False, "feature/monsoon has no monsoon.md commit to merge yet. Finish the task before this one.")
    if not is_ancestor(r, "feature/monsoon", "main"):
        return report("merge_combo", False, "main does not have the feature/monsoon commits yet. Switch to main, then merge.")
    if show(r, "main", "trails.md") is None:
        return report("merge_combo", False, "main lost trails.md. A merge should add the monsoon page, not drop other work.")
    report("merge_combo", True, "feature/monsoon is merged into main.")


# ---------- chapter 5: merge conflicts ----------

def unfinished(task, repo, other, path):
    """Reports and returns True while the merge of `other` has stopped and is not committed yet."""
    head = local(repo, ".git/MERGE_HEAD")
    if head is None or head.split()[:1] != [rev(repo, other)]:
        return False
    if MARKERS.search(local(repo, path) or ""):
        report(task, False, f"The merge has stopped at a conflict, and {path} still has the marker lines (<<<<<<<, =======, >>>>>>>). "
               "Edit the file, then stage it and commit.")
    else:
        report(task, False, f"The merge is not finished yet. Stage {path} with git add, then run git commit: that finishes it.")
    return True


def resolve_conflict():
    r = "05-merge-conflicts/trails"
    if not repo_ok("resolve_conflict", r, 5):
        return
    if not is_ancestor(r, "ravi/rajmachi", "main"):
        if not unfinished("resolve_conflict", r, "ravi/rajmachi", "trails.md"):
            report("resolve_conflict", False, "ravi/rajmachi is not merged into main yet. On main: git merge ravi/rajmachi.")
        return
    trails = show(r, "main", "trails.md") or ""
    if MARKERS.search(trails):
        return report("resolve_conflict", False, "trails.md on main still has conflict markers (<<<<<<<, =======, >>>>>>>). "
                      "Edit them out, then add and commit: a second commit that repairs the file is fine.")
    if "- Distance: 16 km" not in trails:
        line = next((l for l in trails.splitlines() if l.startswith("- Distance: 1")), "missing")
        return report("resolve_conflict", False, "Rajmachi's distance should be Ravi's GPS number. Correct the line, then add and "
                      "commit again.", "- Distance: 16 km", line)
    if "- Distance: 15.5 km" in trails:
        return report("resolve_conflict", False, "Both distances are in trails.md now, but Rajmachi has only one. Keep Ravi's 16 km, "
                      "delete the line with 15.5 km, then add and commit again.", "- Distance: 16 km", "16 km and 15.5 km")
    if "## Kalsubai" not in trails:
        return report("resolve_conflict", False, "Kalsubai disappeared from trails.md while resolving. Everything else in the file "
                      f"should stay. {again(5)}")
    report("resolve_conflict", True, "Conflict resolved: the right distance, nothing else lost, and a merge commit that says so.")


def combine_both():
    r = "05-merge-conflicts/trails"
    if not repo_ok("combine_both", r, 5):
        return
    if not is_ancestor(r, "meera/readme", "main"):
        if not unfinished("combine_both", r, "meera/readme", "README.md"):
            report("combine_both", False, "meera/readme is not merged into main yet.")
        return
    readme = show(r, "main", "README.md") or ""
    if MARKERS.search(readme):
        return report("combine_both", False, "README.md on main still has conflict markers (<<<<<<<, =======, >>>>>>>). Edit them out, "
                      "then add and commit again.")
    have = [x for x in ("Photos by Meera.", "Maps by Asha.") if x in readme]
    if len(have) < 2:
        return report("combine_both", False, "Both credits belong in the README: neither side was wrong. Add the missing line by hand, "
                      "then add and commit again.", "Photos by Meera. and Maps by Asha.", ", ".join(have) or "neither")
    report("combine_both", True, "Both credits kept: sometimes the right resolution is to keep both sides.")


# ---------- chapter 6: undoing local work ----------

def ignored(repo, path):
    """True if a pattern in the repository's own .gitignore (not in another ignore file) ignores this path."""
    ok, out = git(repo, "check-ignore", "-v", "--no-index", path)  # prints: .gitignore:LINE:PATTERN<tab>PATH
    source, _, rest = out.partition(":")
    return ok and source == ".gitignore" and not rest.partition(":")[2].startswith("!")


def undo_secret():
    r = "06-undo-local/trails"
    if not repo_ok("undo_secret", r, 6):
        return
    touched = git(r, "log", "main", "--format=%h %s", "--", "secrets.env")[1].strip()
    if len(touched.splitlines()) > 1:
        return report("undo_secret", False, "You removed the file in a second commit. That is not enough: the commit before it still "
                      "holds the key. Take your new commit back with git reset --soft HEAD~1, and then replace the one before it "
                      "with git commit --amend.", "no commit with secrets.env", touched)
    if touched:
        return report("undo_secret", False, "The last commit on main still has secrets.env in it. Take the file out of git, and then "
                      "replace that commit with git commit --amend.", "no commit with secrets.env", touched)
    if local(r, "secrets.env") is None:
        return report("undo_secret", False, "secrets.env is gone from your folder. Keep the file, just not in git. The replaced commit "
                      "still has it, so this puts it back: git show d21492f:secrets.env > secrets.env")
    committed, here = show(r, "main", ".gitignore"), local(r, ".gitignore")
    if committed is None:
        return report("undo_secret", False, "There is no .gitignore in the commit, so secrets.env can be added again by accident. Write "
                      "its name into .gitignore, stage that file, and amend once more.")
    if committed != here:
        return report("undo_secret", False, "Your .gitignore has a change that is not in the commit yet. Stage it, and amend once more.",
                      (here or "no file").strip(), committed.strip())
    if not ignored(r, "secrets.env"):
        return report("undo_secret", False, "The .gitignore in the commit does not ignore secrets.env. Write the file's name on a line of "
                      "its own, stage .gitignore, and amend once more.", "secrets.env", committed.strip())
    if "maps API settings" not in (show(r, "main", "README.md") or ""):
        return report("undo_secret", False, f"The README change from that commit is gone. Remove only the secret, keep the rest. {again(6)}")
    report("undo_secret", True, "On your branch the secret never happened, and .gitignore keeps it out.")


def discard_changes():
    r = "06-undo-local/trails"
    if not repo_ok("discard_changes", r, 6):
        return
    committed = show(r, "main", "trails.md") or ""
    if "## Kalsubai" not in committed:
        return report("discard_changes", False, "The half-deleted trails.md is in your last commit now. The first commit still has the good "
                      "one: git restore --source=c38489a trails.md, then git add trails.md, then git commit --amend --no-edit.")
    if local(r, "trails.md") != committed:
        return report("discard_changes", False, "trails.md in your folder is still different from the last commit.",
                      "the committed version", "a changed file")
    if "night trek" not in (local(r, "notes.md") or ""):
        return report("discard_changes", False, "Your good edit to notes.md was thrown away too. It was never committed, so git cannot "
                      f"bring it back. {again(6)}, and this time name only trails.md.")
    report("discard_changes", True, "trails.md is back as it was, and your notes edit survived.")


# ---------- chapter 7: undoing shared history ----------

def kalsubai_hard(repo):
    return "- Difficulty: hard" in (show(repo, "main", "trails.md") or "").split("## Kalsubai")[-1]


def revert_bad():
    r, server = "07-undo-shared/trails", "07-undo-shared/server/trails.git"
    if not repo_ok("revert_bad", r, 7):
        return
    pushed = by_message(server, "Add trekking tips", "main")
    if not pushed:
        return report("revert_bad", False, "The commits that were already pushed are gone from the server's main: a forced push replaced "
                      f"them. Pushed history must not be rewritten, because others have it. {again(7)}")
    if not is_ancestor(r, pushed, "main"):
        return report("revert_bad", False, "Your main no longer has the commits that were already pushed. Pushed history must not be "
                      "rewritten, because others have it. git reset --hard origin/main brings the commits back. Then undo the mistake "
                      "with a new commit.")
    if not kalsubai_hard(r):
        return report("revert_bad", False, "Kalsubai is still marked easy on main.", "- Difficulty: hard", "- Difficulty: easy")
    subjects = git(r, "log", "--format=%s", f"{pushed}..main")[1]
    if not any(s.startswith("Revert") and "Kalsubai" in s for s in subjects.splitlines()):
        way = " Your own commit is already pushed, so revert that one first, then the bad commit, and push both." if kalsubai_hard(server) \
            else " Your own commit is not pushed yet, so git reset --hard origin/main takes it back."
        return report("revert_bad", False, "Kalsubai is hard again, but not through a revert. Undo the bad commit with git revert, so that "
                      f"the history says which commit was wrong.{way}", "a Revert commit", subjects.strip() or "no new commits")
    if not kalsubai_hard(server):
        return report("revert_bad", False, "The fix is only on your machine. Push it, so everyone gets it.")
    report("revert_bad", True, "Pushed history kept, mistake undone in the open, and the fix pushed.")


def rescue_commit():
    r = "07-undo-shared/trails"
    if not repo_ok("rescue_commit", r, 7):
        return
    if not exists(r, "refs/heads/rescued"):
        return report("rescue_commit", False, "There is no branch called rescued yet. Find the lost commit with git reflog.")
    if by_message(r, "Add Visapur", "rescued") is None:
        return report("rescue_commit", False, "rescued does not contain the \"Add Visapur\" commit. The reflog's numbers move "
                      "with every command (after your revert, HEAD@{1} is no longer Visapur), so use the hash on the line that "
                      "says \"commit: Add Visapur\", and move the branch with git branch -f rescued HASH.", "Add Visapur", subject(r, "rescued"))
    if "## Visapur" not in (show(r, "rescued", "trails.md") or ""):
        return report("rescue_commit", False, "rescued has the commit, but trails.md there has no Visapur section.")
    report("rescue_commit", True, "The \"lost\" commit is back on a branch. Almost nothing in git is ever really gone.")


# ---------- chapter 8: stash and clean ----------

def spelled_right(text):
    return "Sahyadri" in (text or "") and "Sahyadry" not in (text or "")


def stash_work():
    r = "08-stash/trails"
    if not repo_ok("stash_work", r, 8):
        return
    if any("## Lohagad" in (show(r, "main", f) or "") for f in ("trails.md", "README.md")):
        return report("stash_work", False, f"The half-written Lohagad section ended up on main. Stash it before you switch. {again(8)}")
    if not spelled_right(show(r, "main", "README.md")):
        if spelled_right(show(r, "feature/lohagad", "README.md")):
            return report("stash_work", False, "The fix is committed on feature/lohagad, but the website shows main. Put your own work into "
                          "the stash, switch to main, and commit the same fix there.")
        return report("stash_work", False, "The README typo (Sahyadry) is not fixed in a commit on main yet.")
    head = git(r, "symbolic-ref", "--short", "HEAD")[1].strip()
    if head != "feature/lohagad":
        return report("stash_work", False, "The fix is on main. Now go back to feature/lohagad.", "feature/lohagad", head or "a detached HEAD")
    entries = git(r, "stash", "list")[1].strip()
    if "## Lohagad" not in (local(r, "trails.md") or ""):
        way = "It is still in the stash: git stash pop." if entries else again(8)
        return report("stash_work", False, f"Your half-written Lohagad section is not back in trails.md. {way}")
    left = " (git stash list still shows an entry. You have its lines again, so git stash drop can delete it.)" if entries else ""
    report("stash_work", True, f"Fix shipped on main, and your unfinished work is back exactly where you left it.{left}")


def clean_untracked():
    r = "08-stash/trails"
    if not repo_ok("clean_untracked", r, 8):
        return
    if local(r, "ideas.md") is None:
        return report("clean_untracked", False, "ideas.md was deleted too: it was a keeper, and git cannot bring back a file that was never "
                      f"committed. Preview with git clean -n -d first. {again(8)}")
    left = [p for p in ("preview", "draft.tmp") if (WS / r / p).exists()]
    if left:
        return report("clean_untracked", False, f"{' and '.join(left)} {'are' if len(left) > 1 else 'is'} still there.",
                      "preview and draft.tmp gone", ", ".join(left))
    report("clean_untracked", True, "Junk gone, ideas.md kept. A dry run first is the habit that saves you.")


# ---------- chapter 9: remotes ----------

def pull_changes():
    r, server = "09-remotes/trails", "09-remotes/server/trails.git"
    if not repo_ok("pull_changes", r, 9):
        return
    ravi = by_message(server, "Add Harishchandragad")
    if not ravi:
        return report("pull_changes", False, f"Ravi's commit is missing from the server. {again(9)}")
    if not exists(r, ravi):
        return report("pull_changes", False, "Your copy does not have Ravi's commit yet. git fetch downloads it, and git pull also brings it "
                      "into your main.")
    if is_ancestor(r, ravi, "main"):
        return report("pull_changes", True, "Ravi's Harishchandragad commit is in your main.")
    if not unfinished("pull_changes", r, ravi, "trails.md"):
        report("pull_changes", False, "You have downloaded Ravi's commit: it is on origin/main. But your own main does not have it yet. "
               "git pull brings it in.")


def push_work():
    r, server = "09-remotes/trails", "09-remotes/server/trails.git"
    if not repo_ok("push_work", r, 9):
        return
    ravi = by_message(server, "Add Harishchandragad", "main")
    if not ravi:
        return report("push_work", False, f"Ravi's commit is gone from the server's main. Never force a push over others' work. {again(9)}")
    trails = show(server, "main", "trails.md") or ""
    if "## Visapur" not in trails:
        if unfinished("push_work", r, ravi, "trails.md"):
            return
        committed = "## Visapur" in (show(r, "main", "trails.md") or "")
        return report("push_work", False, "Visapur is committed but not pushed yet." if committed else "There is no Visapur section on the server yet.")
    if MARKERS.search(trails):
        return report("push_work", False, "trails.md on the server still has conflict markers (<<<<<<<, =======, >>>>>>>). Edit them out, "
                      "commit, and push again.")
    if "## Harishchandragad" not in trails:
        return report("push_work", False, "Ravi's trail disappeared from trails.md when the conflict was resolved. Both trails belong there: put "
                      "his section back (git show 312f52a:trails.md prints it), commit, and push again.")
    section = trails.split("## Visapur", 1)[1].split("\n## ", 1)[0]
    if "- Distance: 9 km" not in section or "- Difficulty: moderate" not in section:
        return report("push_work", False, "The Visapur section on the server is not complete. Correct it, commit, and push again.",
                      "- Distance: 9 km and - Difficulty: moderate", section.strip() or "only the heading")
    report("push_work", True, "Your Visapur commit is on the server, on top of Ravi's.")


# ---------- chapter 10: a pull request ----------

def torna(repo, branch):
    """The Torna section of trails.md on a branch ("" if there is none)."""
    text = show(repo, branch, "trails.md") or ""
    return "## Torna" + text.split("## Torna", 1)[1].split("\n## ", 1)[0] if "## Torna" in text else ""


def torna_done(r, server):
    """The branch is gone from the server, its work is on the server's main: merged and tidied away, as in the lesson."""
    return SEASON in torna(server, "main") and been_on(r, "feature/torna")


def push_branch():
    r, server = "10-pull-request/trails", "10-pull-request/server/trails.git"
    if not repo_ok("push_branch", r, 10):
        return
    if not exists(server, "refs/heads/feature/torna"):
        if torna_done(r, server):
            return report("push_branch", True, "feature/torna has done its job: reviewed, merged, and deleted on the server.")
        if torna(server, "main"):
            return report("push_branch", False, "The Torna commit went straight to the server's main, without a review. It belongs on a branch "
                          f"of its own, feature/torna. {again(10)}")
        return report("push_branch", False, "The server has no feature/torna branch yet. Commit on that branch, and push it with git push -u, "
                      "the name of the remote and the name of the branch.")
    section = torna(server, "feature/torna")
    if "- Distance: 7 km" not in section or "- Difficulty: moderate" not in section:
        return report("push_branch", False, "feature/torna on the server needs the Torna section from the task. Commit it on the branch, and "
                      "push the branch again.", "## Torna, - Distance: 7 km, - Difficulty: moderate", section.strip() or "no Torna section")
    linked = git(r, "config", "--get", "branch.feature/torna.merge")[0]
    note = "" if linked else " (It has no upstream yet, so a plain git push will not work on it. Push it once more with -u to set the link.)"
    report("push_branch", True, f"The branch is on the server, ready for review.{note}")


def merge_reviewed():
    r, server = "10-pull-request/trails", "10-pull-request/server/trails.git"
    if not repo_ok("merge_reviewed", r, 10):
        return
    pushed = exists(server, "refs/heads/feature/torna")
    if (not pushed and torna_done(r, server)) or (pushed and SEASON in torna(server, "feature/torna") and is_ancestor(server, "feature/torna", "main")):
        return report("merge_reviewed", True, "Reviewed, fixed, merged and pushed: a pull request, end to end.")
    if not pushed:
        return report("merge_reviewed", False, "Push the feature/torna branch first (the task before this one).")
    if SEASON not in torna(server, "feature/torna"):
        if SEASON in torna(r, "feature/torna"):
            return report("merge_reviewed", False, "Torna's best season is committed on your feature/torna, but the server's copy of the branch "
                          "does not have it yet, so the reviewer cannot see it. Push the branch.")
        return report("merge_reviewed", False, "The review asked for Torna's best season, and it is missing on the server's feature/torna. Add "
                      "the line on that branch, commit, and push the branch.", SEASON, "missing")
    if exists(r, "refs/heads/feature/torna") and is_ancestor(r, "feature/torna", "main"):
        return report("merge_reviewed", False, "Your main has the merge, but the server's main does not: push main.")
    if SEASON in torna(r, "main"):
        return report("merge_reviewed", False, "Your main has the Torna text, but not the commits of feature/torna (a squash, or typed again?). "
                      "For this task, merge the branch itself: on main, git merge with its name, then push.")
    report("merge_reviewed", False, "The reviewed branch is not merged into main on the server yet. Switch to main, merge feature/torna, push.")


# ---------- chapter 11: rebase ----------

def sinhagad_undoes_main(r):
    """The branch should change only trails.md compared with main. A squash with git reset --soft main done before the
    rebase stages the branch's old files, so its one commit quietly undoes main's work (tips.md deleted)."""
    names = git(r, "diff", "--name-only", LATEST_MAIN, "feature/sinhagad")[1]
    extra = [n for n in names.splitlines() if n != "trails.md"]
    if not extra:
        return None
    return (f"feature/sinhagad undoes work from main ({', '.join(extra)}). That happens when git reset --soft main runs before the rebase: the "
            f"staged files are the branch's old ones. {again(11)}. Rebase first, and then squash.")


def on_latest_main(task, r):
    """Reports and returns False while the branch does not start from the latest main."""
    if not exists(r, "refs/heads/feature/sinhagad"):
        report(task, False, f"The feature/sinhagad branch is missing. {again(11)}")
    elif not is_ancestor(r, LATEST_MAIN, "main"):
        report(task, False, "main itself was moved: it no longer has the commit 181b8a1 that everyone else knows. Put main back with git switch "
               "main and git reset --hard 181b8a1. Then switch to feature/sinhagad, and rebase that branch onto main.")
    elif not is_ancestor(r, LATEST_MAIN, "feature/sinhagad"):
        report(task, False, "feature/sinhagad does not start from the latest main yet. On that branch: git rebase main.")
    else:
        return True
    return False


def rebase_branch():
    r = "11-rebase/trails"
    if not repo_ok("rebase_branch", r, 11) or not on_latest_main("rebase_branch", r):
        return
    if git(r, "log", "--merges", "--format=%h", f"{LATEST_MAIN}..feature/sinhagad")[1].strip():
        return report("rebase_branch", False, "main was merged into the branch, so the branch has a merge commit, and the graph is not one line. "
                      "Run git rebase main on the branch now: it replays your commits and leaves the merge out.")
    if "- Best season: all year" not in (show(r, "feature/sinhagad", "trails.md") or ""):
        return report("rebase_branch", False, f"The Sinhagad section on the branch is not complete any more. {again(11)}")
    undo = sinhagad_undoes_main(r)
    if undo:
        return report("rebase_branch", False, undo)
    report("rebase_branch", True, "feature/sinhagad now sits on top of the latest main: a straight line of history.")


def squash_commits():
    r = "11-rebase/trails"
    if not repo_ok("squash_commits", r, 11) or not on_latest_main("squash_commits", r):
        return
    subjects = git(r, "log", "--format=%s", f"{LATEST_MAIN}..feature/sinhagad")[1].splitlines()
    merged = is_ancestor(r, "feature/sinhagad", "main")  # the finished branch may already be merged into main
    if not subjects:
        return report("squash_commits", False, f"feature/sinhagad has no commit of its own any more. {again(11)}")
    if len(subjects) != 1:
        way = (" The branch is already merged into main, so first take main back: git switch main, git reset --hard 181b8a1, "
               "git switch feature/sinhagad.") if merged else ""
        return report("squash_commits", False, f"feature/sinhagad has {len(subjects)} commits ahead of main. Make them one.{way}", "1", str(len(subjects)))
    if re.match(r"(wip|done)\b", subjects[0].lower()):
        return report("squash_commits", False, "One commit, good. Now give it a real message, like \"Add Sinhagad\": git commit --amend opens "
                      "the message again.", "a clear message", subjects[0])
    if "- Best season: all year" not in (show(r, "feature/sinhagad", "trails.md") or ""):
        return report("squash_commits", False, f"The squashed commit lost some of the Sinhagad lines. {again(11)}")
    undo = sinhagad_undoes_main(r)
    if undo:
        return report("squash_commits", False, undo)
    report("squash_commits", True, f"One clear commit, \"{subjects[0]}\", instead of three wip ones.{' And main has it already.' if merged else ''}")


# ---------- chapter 12: inside git ----------

def hash_answer(task, file, ref, what):
    folder = "12-inside-git"
    r = f"{folder}/trails"
    if not repo_ok(task, r, 12):
        return
    truth = git(r, "rev-parse", ref)[1].strip()
    got = (answer(folder, file) or "").lower()
    if not got:
        if not misplaced(task, folder, file):
            report(task, False, f"Write the hash of the {what} into /workspace/{folder}/{file} (next to the trails folder).")
        return
    if len(got) < 7 or not re.fullmatch(r"[0-9a-f]+", got):
        return report(task, False, "Write just the hash, at least 7 characters.", "a hash", got)
    if truth.startswith(got):
        return report(task, True, f"Right: {truth[:12]}..., the name of the {what}, computed from its content.")
    if (rev(r, "HEAD") or "-").startswith(got):
        return report(task, False, f"That is the commit's hash. You need the hash of the {what}: git cat-file -p HEAD shows the way.")
    if (rev(r, "HEAD~1") or "-").startswith(got):
        return report(task, False, f"That is the parent's hash: the commit before the last one, and not the {what}.")
    for name, is_the in (("HEAD^{tree}", "tree of the last commit, and not of a file. That tree lists the files with their hashes"),
                         ("HEAD:README.md", "blob of README.md"), ("HEAD:trails.md", "blob of trails.md, one file. The tree is the list with its name")):
        if git(r, "rev-parse", name)[1].startswith(got):
            return report(task, False, f"That is the hash of the {is_the}.", f"the hash of the {what}", got)
    report(task, False, f"That is not the hash of the {what}.", "the hash git shows", got)


def tree_hash():
    hash_answer("tree_hash", "answer-tree.txt", "HEAD^{tree}", "tree")


def blob_hash():
    hash_answer("blob_hash", "answer-blob.txt", "HEAD:trails.md", "trails.md blob")


# ---------- chapter 13: good habits ----------

def gitignore_files():
    r = "13-good-habits/trails"
    if not repo_ok("gitignore_files", r, 13):
        return
    committed, here = show(r, "HEAD", ".gitignore"), local(r, ".gitignore")
    if committed is None:
        return report("gitignore_files", False, "Your .gitignore is not committed yet, so nobody else has the rules. Add it and commit it."
                      if here is not None else "There is no .gitignore at the top of the repository yet. Write it, then add and commit it.")
    if committed != here:
        return report("gitignore_files", False, "Your .gitignore has changes that are not committed yet. Add it and commit it again.",
                      (here or "no file").strip(), committed.strip())
    for path in ("node_modules/marked/index.js", "build.log", ".env"):
        if not ignored(r, path):
            return report("gitignore_files", False, f"{path} is not ignored by your .gitignore. Correct the file, and commit it again.",
                          "ignored", "not ignored")
    if not ignored(r, "deploy.log"):
        return report("gitignore_files", False, "build.log is ignored, but another log file, such as deploy.log, would not be. The task asks for "
                      "every file that ends in .log: a star stands for any name.", "deploy.log ignored", "deploy.log not ignored")
    bad = [f for f in git(r, "ls-files")[1].splitlines() if f.startswith("node_modules/") or f in ("build.log", ".env")]
    if bad:
        return report("gitignore_files", False, f"{bad[0]} is already committed. Ignoring does not untrack: take it out of git with "
                      "git rm --cached (and -r for a folder), then commit.")
    report("gitignore_files", True, "Dependencies, logs and secrets can never be committed by accident now.")


def tag_release():
    r, tag = "13-good-habits/trails", "refs/tags/v1.0"
    if not repo_ok("tag_release", r, 13):
        return
    if not git(r, "rev-parse", "-q", "--verify", tag)[0]:
        return report("tag_release", False, "There is no tag called v1.0.", "v1.0", ", ".join(git(r, "tag")[1].splitlines()) or "no tags")
    if git(r, "cat-file", "-t", tag)[1].strip() != "tag":
        return report("tag_release", False, "v1.0 is a lightweight tag. A release tag should be annotated (-a, with a message). "
                      "Delete it with git tag -d v1.0 and tag again.", "annotated", "lightweight")
    if rev(r, tag) != by_message(r, "Ready for the first release"):
        return report("tag_release", False, "v1.0 points at the wrong commit. Without a hash, git tag marks the commit you are "
                      "on (after the .gitignore task, that is your .gitignore commit). Delete it with git tag -d v1.0, then tag "
                      "the hash of \"Ready for the first release\".", "Ready for the first release", subject(r, tag))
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
    return git(repo, "log", "main", "--format=%h %s", "--", "credentials.json")[1].strip()


def capstone_clean():
    r, server = "14-capstone/trails", "14-capstone/server/trails.git"
    if not repo_ok("capstone_clean", r, 14) or key_was_pushed("capstone_clean", server):
        return
    pushed = by_message(server, "Add the README and two trails", "main")
    if not pushed or not is_ancestor(r, pushed, "main"):
        return report("capstone_clean", False, f"The pushed commit is gone from main. Rewrite only the commits that are not pushed. {again(14)}")
    if leaky_commits(r):
        return report("capstone_clean", False, "credentials.json is still in a commit on main. Removing it in a later commit is not enough.",
                      "no commit with credentials.json", leaky_commits(r))
    tips = show(r, "main", "tips.md")
    if (tips or "").strip() != TIPS:
        what = "tips.md was lost while cleaning. Keep it; only the credentials must go." if tips is None else "tips.md is not the same as before."
        return report("capstone_clean", False, f"{what} git show a0aa73b:tips.md > tips.md brings Ravi's text back. Then add the file and commit.",
                      TIPS, (tips or "no tips.md").strip())
    report("capstone_clean", True, "The leaked file is gone from every commit on main, and the pushed history is untouched.")


def capstone_release():
    r, server, tag = "14-capstone/trails", "14-capstone/server/trails.git", "refs/tags/v2.0"
    if not repo_ok("capstone_release", r, 14) or key_was_pushed("capstone_release", server):
        return
    if leaky_commits(r):
        return report("capstone_release", False, "Clean the history first (the task before this one): credentials.json is still in a commit on "
                      "main. Do not push yet.")
    if MAPS not in (show(r, "main", "maps.md") or ""):
        return report("capstone_release", False, "main does not have Meera's maps page yet. Switch to main and merge feature/maps.")
    has_tag = git(server, "rev-parse", "-q", "--verify", tag)[0]
    if MAPS not in (show(server, "main", "maps.md") or ""):
        return report("capstone_release", False, "The server has v2.0, but its main does not have the maps page yet. Push main too." if has_tag
                      else "The server's main does not have the maps page yet. Tag your main as v2.0 (annotated), then push main and the tag.")
    if not has_tag:
        mine = git(r, "rev-parse", "-q", "--verify", tag)[0]
        return report("capstone_release", False, "v2.0 exists only on your machine: a plain git push does not send tags. Push it by its name."
                      if mine else "The server has the new main, but no v2.0 yet. Tag main (annotated), then push the tag.")
    retag = "Replace the tag: git push origin --delete v2.0, then git tag -d v2.0, then tag the newest commit on main and push the tag again."
    if git(server, "cat-file", "-t", tag)[1].strip() != "tag":
        return report("capstone_release", False, "v2.0 is a lightweight tag: it does not record who released it, or why. It should be annotated "
                      f"(-a, with a message). {retag}", "annotated", "lightweight")
    if rev(server, tag) != rev(server, "main"):
        if is_ancestor(server, "main", tag):
            return report("capstone_release", False, "v2.0 marks a commit that the server's main does not have yet. Push main too.")
        return report("capstone_release", False, f"v2.0 marks \"{subject(server, tag)}\", and not the newest commit on main. (Was the tag made "
                      f"before the merge?) {retag}", subject(server, "main"), subject(server, tag))
    report("capstone_release", True, "Clean history, the maps feature merged, v2.0 tagged and pushed. That is a release.")


CHECKS = [first_repo, first_commit, commit_hours, stage_part, find_author, find_commit, combo_branch, merge_combo,
          resolve_conflict, combine_both, undo_secret, discard_changes, revert_bad, rescue_commit, stash_work, clean_untracked,
          pull_changes, push_work, push_branch, merge_reviewed, rebase_branch, squash_commits, tree_hash, blob_hash,
          gitignore_files, tag_release, capstone_clean, capstone_release]

for check in CHECKS:
    if not WANTED or check.__name__ in WANTED:
        check()
