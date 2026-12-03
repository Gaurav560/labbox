#!/usr/bin/env bash
# token.sh: asks the sign-in service (signin/, port 9090) for an access token, as the on-call assistant, and prints it.
#   export OPSDESK_TOKEN=$(bash token.sh)                                  a token for Opsdesk (read scope)
#   export OPSDESK_TOKEN=$(bash token.sh "incidents:read incidents:write")  read and write
#   bash token.sh incidents:read http://localhost:3000                     a token for another service
SCOPE=${1:-incidents:read}
RESOURCE=${2:-http://localhost:8080/mcp}
curl -s -u assistant:lab-only-assistant-secret -d grant_type=client_credentials --data-urlencode "scope=$SCOPE" \
  --data-urlencode "resource=$RESOURCE" http://localhost:9090/oauth2/token | jq -r .access_token
