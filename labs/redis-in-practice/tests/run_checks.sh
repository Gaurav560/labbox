#!/usr/bin/env bash
# Live check: runs in the checker container on the learner's lab network. Never runs learner code;
# it reads Redis and calls the learner's running app over HTTP. When the app does not answer, it
# reads the learner's app.py (mounted read-only) to say which line stops it.
python /check/tests/check.py
