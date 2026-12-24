#!/usr/bin/env bash
# rollback.sh: a rollback by hand, in the calls an MCP client makes. Between two calls it keeps the draft's handle and the
# sealed request state in small files, as a client keeps them in its memory.
#   bash rollback.sh draft SEARCH "INC-2044 old prices"   draft_rollback: makes a draft and remembers its handle
#   bash rollback.sh ask                                  rollback_deploy, first call: remembers the request state
#   bash rollback.sh answer yes                           rollback_deploy again, with the engineer's answer and the state
# The answers: yes (accept, box ticked), unticked (accept, box not ticked), no (decline).
# WHO=arjun bash rollback.sh ... keeps a second engineer's draft apart from yours. MCP_URL chooses another copy of Opsdesk.
cd "$(dirname "$0")" || exit 1
MINE=/tmp/rollback-${WHO:-me}
export MCP_CAPABILITIES='{"elicitation":{"form":{}}}'  # this client can show a form

call() { bash modern.sh tools/call "$1" "$(jq -r .name <<< "$1")"; }
show() { jq -r 'if .error then "error \(.error.code): \(.error.message)" elif .result.content then .result.content[].text else .result | del(._meta) end'; }

case "${1:-}" in
  draft)
    OUT=$(call "$(jq -cn --arg s "$2" --arg r "$3" '{name:"draft_rollback",arguments:{service:$s,reason:$r}}')") || exit 1
    show <<< "$OUT" | tee "$MINE.draft"
    grep -o 'rb_[A-Za-z0-9_-]*' "$MINE.draft" | head -1 > "$MINE.handle" ;;
  ask)
    OUT=$(call "$(jq -cn --arg h "${2:-$(cat "$MINE.handle")}" '{name:"rollback_deploy",arguments:{handle:$h}}')") || exit 1
    jq -r '.result.requestState // empty' <<< "$OUT" > "$MINE.state"
    show <<< "$OUT" ;;
  answer)
    case "${2:-}" in
      yes) A='{"action":"accept","content":{"confirm":true}}' ;;
      unticked) A='{"action":"accept","content":{"confirm":false}}' ;;
      no) A='{"action":"decline"}' ;;
      *) echo "usage: bash rollback.sh answer yes|unticked|no" >&2; exit 1 ;;
    esac
    P=$(jq -cn --arg h "$(cat "$MINE.handle")" --arg s "$(cat "$MINE.state")" --argjson a "$A" \
      '{name:"rollback_deploy",arguments:{handle:$h},inputResponses:{confirm:$a},requestState:$s}')
    echo "sent: $(jq -c '.requestState |= .[0:16] + "..."' <<< "$P")"
    OUT=$(call "$P") || exit 1
    show <<< "$OUT" ;;
  *) sed -n '2,9s/^# //p' "$0"; exit 1 ;;
esac
