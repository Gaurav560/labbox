#!/usr/bin/env bash
# Live checks for the rate limiter course: requests and k6 load tests against the learner's running app
# (workspace:8001 in Part 1, the load balancer lb:8080 after), plus the lab's Redis. The learner's files are mounted
# read-only (/check/workspace) and only read, to tell old running code from wrong code. Never runs learner code.
# LABBOX_CHAPTER limits the run to one chapter.
python /check/tests/check.py
