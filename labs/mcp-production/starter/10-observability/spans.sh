#!/usr/bin/env bash
# spans.sh: the last traces in Opsdesk's log as trees: what ran inside what, and how long it took.
#   bash spans.sh      the last three traces
#   bash spans.sh 1    only the last one
# Start Opsdesk with "| tee /tmp/opsdesk.log" first. Spans are written up to five seconds after they end, so this waits.
LOG=${OPSDESK_LOG:-/tmp/opsdesk.log}
[ -e "$LOG" ] || { echo "No $LOG: start Opsdesk with | tee $LOG" >&2; exit 1; }
sleep 6
grep -o 'span name=.*' "$LOG" | awk -v last="${1:-3}" '
  function field(key,  v) { v = $0; sub(".* " key "=", "", v); sub(/ .*/, "", v); return v }
  function show(id, indent,  i) {
    print indent name[id] "  " ms[id] " ms" note[id]
    for (i = 1; i <= n; i++) if (parent[span[i]] == id) show(span[i], indent "  ")
  }
  {
    kind = match($0, /error\.type=[^,}]*/) ? " " substr($0, RSTART + 11, RLENGTH - 11) : ""
    label = $0; sub(/^span name="/, "", label); sub(/" trace=.*/, "", label); sub(/ attributes=.*/, "")
    id = field("span"); span[++n] = id; name[id] = label; ms[id] = field("ms"); parent[id] = field("parent"); trace[id] = field("trace")
    note[id] = field("status") == "ERROR" ? "  ERROR" kind : ""
    if (!(trace[id] in seen)) { seen[trace[id]] = 1; traces[++t] = trace[id] }
  }
  END {
    for (k = (t > last ? t - last + 1 : 1); k <= t; k++) {
      print "trace " traces[k]
      for (i = 1; i <= n; i++) if (trace[span[i]] == traces[k] && !(parent[span[i]] in name)) {
        if (parent[span[i]] !~ /^0+$/) print "  (the caller'"'"'s span " parent[span[i]] ")"
        show(span[i], parent[span[i]] ~ /^0+$/ ? "  " : "    ")
      }
    }
  }'
