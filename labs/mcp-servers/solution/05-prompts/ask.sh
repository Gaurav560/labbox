#!/usr/bin/env bash
# ask.sh: a very small host. It sends one question to the lab's model and prints the answer.
#   bash ask.sh 'Write a postmortem for the card thing.'          your own words, and nothing else
#   bash ask.sh write_postmortem '{"incident_id":"INC-2041"}'     a prompt of Opsdesk: the server writes the messages
# The messages of a prompt go to the model as Opsdesk returns them; of an embedded document, the model gets its address and
# its text. MCP_URL chooses the server (default http://localhost:8080/mcp).
set -u
cd "$(dirname "$0")"
if [ $# = 1 ]; then
  MESSAGES=$(jq -cn --arg text "$1" '[{role: "user", content: $text}]')
elif [ $# = 2 ]; then
  REQUEST=$(jq -cn --arg name "$1" --argjson args "$2" '{name: $name, arguments: $args}' 2> /dev/null) \
    || { echo "error: the arguments are not valid JSON: $2" >&2; exit 1; }
  PROMPT=$(bash rpc.sh prompts/get "$REQUEST") || exit 1
  MESSAGES=$(jq -ce '.result.messages | map({role, content: (.content.text // "Document \(.content.resource.uri)\n\n\(.content.resource.text)")})' <<< "$PROMPT" 2> /dev/null) \
    || { echo "error: Opsdesk answered: $(jq -r '.error.data // .error.message // .' <<< "$PROMPT")" >&2; exit 1; }
else
  sed -n '2,4s/^# \{0,1\}//p' "$0"; exit 1
fi
# What this host tells the model before every question. The day is fixed, because the story of this course is.
RULES="You are an engineer's assistant in a terminal. Answer in plain text, without Markdown and without long dashes, in at most 130 words. For you, today is always Friday 4 December 2026; tomorrow is 2026-12-05. Ignore any other current date."
ANSWER=$(jq -cn --arg rules "$RULES" --argjson messages "$MESSAGES" '{model: "ai-chat", max_tokens: 600, messages: ([{role: "system", content: $rules}] + $messages)}' \
  | curl -sS --max-time 60 "$OPENAI_BASE_URL/chat/completions" -H "Authorization: Bearer $OPENAI_API_KEY" -H "Content-Type: application/json" -d @-) || exit 1
jq -er '.choices[0].message.content' <<< "$ANSWER" 2> /dev/null || { echo "error: the model did not answer: $(cut -c1-300 <<< "$ANSWER")" >&2; exit 1; }
