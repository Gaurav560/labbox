# Shared by the chapter setups. They run as the learner, when a chapter is opened and again after Reset lab; a learner
# can also start one chapter again with: bash /lab/setup/05.sh
# Every commit made here has a fixed author and a fixed date, so every learner gets the same history and the same
# commit hashes.
export HOME=/home/learner
# The setups use their own Git settings: another name or editor, set by the learner, changes nothing here.
export GIT_CONFIG_GLOBAL=/lab/setup/gitconfig
# The learner's settings come with the image and belong to the learner. Put them back only if the file is gone.
[ -e "$HOME/.gitconfig" ] || cp /lab/setup/learner.gitconfig "$HOME/.gitconfig"
# who NAME: the next commits are by NAME (Asha, Ravi or Meera).
who() { export GIT_AUTHOR_NAME="$1" GIT_AUTHOR_EMAIL="$(echo "$1" | tr 'A-Z' 'a-z')@trails.example"
        export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"; }
who Asha
# commit DATE MESSAGE: commit what is staged, at a fixed date.
commit() { GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1" git commit -q -m "$2"; }
# fresh FOLDER: start a chapter folder from nothing. Only what the setups and the lessons make is removed; other files
# stay.
fresh() { mkdir -p "/workspace/$1"; cd "/workspace/$1"
          rm -rf practice trails server meera ravi conflict practice-main packing-list fork answer-*.txt; }
# ready FOLDER: the last line of a setup, for a learner who ran it by hand.
ready() { echo "Fresh again: $(cd "/workspace/$1" && ls -d */ | tr -d '/' | paste -sd ' ') in /workspace/$1"; }
# The Trails website's first files.
trails_v1() {
  cat > README.md <<'MD'
# Trails

Treks in the Sahyadri hills near Pune and Mumbai, written by people who walked them.
MD
  cat > trails.md <<'MD'
# Trails

## Rajmachi
- Distance: 15 km
- Difficulty: easy
- Best season: June to September

## Kalsubai
- Distance: 6 km
- Difficulty: hard
- Best season: October to February
MD
}
