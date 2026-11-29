#!/usr/bin/env bash
# Hidden checks for "Postgres on call" (Gridpay). Runs in the lab image on the learner's lab network (db is the
# Postgres service, workspace is the learner's machine), with the learner's files mounted read-only.
# LABBOX_CHAPTER and LABBOX_TASKS limit the run.
python3 /check/tests/check.py
