#!/usr/bin/env bash
# token.sh: asks the sign-in service (signin/, port 9090) for an access token and prints it.
#   export OPSDESK_TOKEN=$(bash token.sh)                                                   the assistant, read only
#   export OPSDESK_TOKEN=$(OPSDESK_CLIENT=payments-oncall bash token.sh "incidents:read incidents:write")
#   export OPSDESK_TOKEN=$(OPSDESK_CLIENT=platform-lead bash token.sh "incidents:read opsdesk:admin")
# Clients (lab-only secrets): assistant, payments-oncall, growth-oncall, platform-lead.
SCOPE=${1:-incidents:read}
RESOURCE=${2:-http://localhost:8080/mcp}
CLIENT=${OPSDESK_CLIENT:-assistant}
case "$CLIENT" in
  assistant) SECRET=lab-only-assistant-secret ;;
  payments-oncall) SECRET=lab-only-payments-secret ;;
  growth-oncall) SECRET=lab-only-growth-secret ;;
  platform-lead) SECRET=lab-only-lead-secret ;;
  *) echo "No client $CLIENT. Clients: assistant, payments-oncall, growth-oncall, platform-lead." >&2; exit 1 ;;
esac
OUT=$(curl -sS -u "$CLIENT:$SECRET" -d grant_type=client_credentials --data-urlencode "scope=$SCOPE" \
  --data-urlencode "resource=$RESOURCE" http://localhost:9090/oauth2/token) ||
  { echo "No answer from the sign-in service: start it first, in the folder signin." >&2; exit 1; }
jq -er '.access_token // empty' <<< "$OUT" 2> /dev/null || { echo "The sign-in service gave no token: $OUT" >&2; exit 1; }
