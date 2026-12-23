#!/usr/bin/env bash
# Does, in the learner's 15-capstone folder, the repair of the app, and gives the watchdog its x. (The scripts of this chapter are beside this file.)
set -euo pipefail
chmod +x watchdog.sh
cd app
chmod +x start.sh
mkdir -p logs
chmod 644 tonight.json
