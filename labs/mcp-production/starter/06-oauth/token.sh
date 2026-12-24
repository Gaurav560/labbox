#!/usr/bin/env bash
# token.sh: asks the sign-in service (signin/, port 9090) for an access token, as the on-call assistant, and prints it.
#   export OPSDESK_TOKEN=$(bash token.sh)                                  a token for Opsdesk (read scope)
#   bash token.sh incidents:read http://localhost:3000                     a token for another service
SCOPE=${1:-incidents:read}
RESOURCE=${2:-http://localhost:8080/mcp}
OUT=$(curl -sS -u assistant:lab-only-assistant-secret -d grant_type=client_credentials --data-urlencode "scope=$SCOPE" \
  --data-urlencode "resource=$RESOURCE" http://localhost:9090/oauth2/token) ||
  { echo "No answer from the sign-in service: start it first, in the folder signin." >&2; exit 1; }
jq -er '.access_token // empty' <<< "$OUT" 2> /dev/null || { echo "The sign-in service gave no token: $OUT" >&2; exit 1; }
