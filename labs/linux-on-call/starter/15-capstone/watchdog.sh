#!/usr/bin/env bash
# watchdog.sh: keep the Tara observatory app alive. cron runs it every minute.
#   http://localhost:8090/health answers with 200 within 3 seconds -> do nothing at all
#   otherwise (the app has stopped, or it is frozen) -> bring it back with app/start.sh, and once it answers again
#       add one line to watchdog.log: "YYYY-MM-DD HH:MM:SS restarted the app"
# It must work from any folder (cron does not start in this one).
# TODO (task capstone_watch): your script here.
