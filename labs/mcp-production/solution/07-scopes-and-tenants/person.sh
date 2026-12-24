#!/usr/bin/env bash
# person.sh: Meera signs in with her name and password, for an assistant on her own computer (OAuth's authorization code
# flow, with PKCE). This script plays the assistant and her browser. It shows the steps and prints her access token.
#   export OPSDESK_TOKEN=$(bash person.sh)
#   export OPSDESK_TOKEN=$(bash person.sh "incidents:read incidents:write")      ask for these scopes (from chapter 7 on)
#   bash person.sh thief       somebody reads the code on its way back, and tries to get the token with it
#   CLIENT_ID=http://localhost:9091/client.json bash person.sh       an assistant that nobody has registered: its id is an address
MCP=http://localhost:8080/mcp
CLIENT=${CLIENT_ID:-laptop-assistant}
BACK=http://127.0.0.1:7777/callback
COOKIES=$(mktemp); trap 'rm -f "$COOKIES"' EXIT
say() { echo "$*" >&2; }
b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
browser() { curl -sS -i -b "$COOKIES" -c "$COOKIES" -H 'Accept: text/html' "$@" | tr -d '\r'; }
location() { sed -n 's/^Location: //p'; }

# 1. The assistant knows only Opsdesk's address. It follows the link in the 401, and uses the document only if it is about that address.
LINK=$(curl -sS -i -X POST "$MCP" | grep -o 'resource_metadata="[^"]*' | cut -d'"' -f2)
[ -n "$LINK" ] || { say "No link from $MCP: start Opsdesk first."; exit 1; }
DOC=$(curl -sS "$LINK")
[ "$(jq -r .resource <<< "$DOC")" = "$MCP" ] || { say "The document at $LINK is about another address."; exit 1; }
SIGNIN=$(jq -r '.authorization_servers[0]' <<< "$DOC")
SCOPE=$(jq -r '.scopes_supported | join(" ")' <<< "$DOC")
[[ "${1:-}" == *:* ]] && SCOPE=$1
ABOUT=$(curl -sS "$SIGNIN/.well-known/oauth-authorization-server") || { say "No answer from the sign-in service: start it first, in the folder signin."; exit 1; }
jq -e '.code_challenge_methods_supported | index("S256")' <<< "$ABOUT" > /dev/null || { say "This sign-in service does not know PKCE. The assistant stops here."; exit 1; }
[[ "$CLIENT" != http* ]] || jq -e .client_id_metadata_document_supported <<< "$ABOUT" > /dev/null || { say "This sign-in service takes only clients that are registered."; exit 1; }
say "1. Opsdesk answers 401, and its document sends the assistant to $SIGNIN. The assistant will ask for $SCOPE."

# 2. A new secret for this one sign-in.
VERIFIER=$(openssl rand 32 | b64url)
CHALLENGE=$(printf %s "$VERIFIER" | openssl dgst -sha256 -binary | b64url)
STATE=$(openssl rand 9 | b64url)
say "2. The assistant makes up the verifier and keeps it to itself. The challenge is its SHA-256: $CHALLENGE"

# 3. The browser opens the sign-in service, gets the login page, and Meera types her name and password.
ASK="$(jq -r .authorization_endpoint <<< "$ABOUT")?response_type=code&client_id=$CLIENT&scope=${SCOPE// /%20}&state=$STATE&code_challenge=$CHALLENGE&code_challenge_method=S256&resource=$MCP&redirect_uri=$BACK"
say "3. It opens the browser: $ASK"
PAGE=$(browser "$ASK"); CAME=$(location <<< "$PAGE")
if [[ "$CAME" == "$BACK"* ]]; then say "   The sign-in service sends the browser back at once: $CAME"; exit 1; fi
if [ -z "$CAME" ]; then say "   The sign-in service refuses, and sends the browser nowhere: $(grep -o '\[[^<]*' <<< "$PAGE")"; exit 1; fi
FORM=$(browser "$SIGNIN/login" | sed -n 's/.*name="_csrf".*value="\([^"]*\)".*/\1/p')
NEXT=$(browser --data-urlencode username=meera --data-urlencode password=lab-only-meera --data-urlencode "_csrf=$FORM" "$SIGNIN/login" | location)
say "   The sign-in service shows its own login page. Meera types her password there, and nowhere else."

# 4. The browser is sent back to the assistant, with a code in the address. For an assistant that nobody knows, Meera is asked first.
CAME=$(browser "$NEXT" | location)
if [[ "$CAME" == "$SIGNIN/consent"* ]]; then
  say "   It asks her: $(browser "$CAME" | sed -n 's/^<p>\(.*\)<\/p>$/\1/p') Meera says yes."
  CAME=$(browser --data-urlencode "client_id=$CLIENT" --data-urlencode "scope=$SCOPE" -d "state=$(sed -n 's/.*[?&]state=\([^&]*\).*/\1/p' <<< "$CAME")" \
    "$SIGNIN/oauth2/authorize" | location)
fi
CODE=$(sed -n 's/.*[?&]code=\([^&]*\).*/\1/p' <<< "$CAME")
[ -n "$CODE" ] || { say "   No code came back: ${CAME:-no answer}"; exit 1; }
[[ "$CAME" == *"state=$STATE"* ]] || { say "   This is the answer to another sign-in."; exit 1; }
say "4. The browser comes back: $BACK?code=${CODE:0:12}...&state=$STATE"

# 5. The code and the verifier together get the token.
WITH=$VERIFIER
[ "${1:-}" = thief ] && WITH=$(openssl rand 32 | b64url)
OUT=$(curl -sS -d grant_type=authorization_code -d "client_id=$CLIENT" -d "code=$CODE" -d "redirect_uri=$BACK" -d "code_verifier=$WITH" \
  --data-urlencode "resource=$MCP" "$(jq -r .token_endpoint <<< "$ABOUT")")
if [ "${1:-}" = thief ]; then say "5. A thief has the code, but not the verifier. The answer: $OUT"; exit 1; fi
jq -er '.access_token // empty' <<< "$OUT" 2> /dev/null || { say "5. No token: $OUT"; exit 1; }
say "5. The assistant sends the code and the verifier, and gets a token for $(jq -r .scope <<< "$OUT")."
