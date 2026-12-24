#!/usr/bin/env bash
# Watches the alert FeedStale while the feed is stopped (chapter 20).
# Every ten seconds it asks Prometheus two things: how old are the arrivals, and what does the alert do?

# ask <question>: sends one question to Prometheus, from inside its own pod, and prints the answer as JSON
ask() {
  kubectl exec -n monitoring deploy/prometheus -- wget -qO- "http://localhost:9090/api/v1/$1"
}

start=$(date +%s)
for i in $(seq 14); do
  sleep 10

  # the largest age that an API pod reported when it was scraped last
  age=$(ask 'query?query=max(busboard_arrivals_age_seconds)' | jq -r '.data.result[0].value[1]')

  # alerts lists those that are pending or firing. A FeedStale that is not in the list is inactive
  state=$(ask alerts | jq -r '[.data.alerts[] | select(.labels.alertname == "FeedStale") | .state] | first // "inactive"')

  printf '%4ss  age %6s  FeedStale %s\n' "$(( $(date +%s) - start ))" "$age" "$state"
  [ "$state" = firing ] && break
done

# the text that a person would get
ask alerts | jq -r '.data.alerts[] | select(.state == "firing") | .annotations.summary'
