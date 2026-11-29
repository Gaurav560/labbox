#!/usr/bin/env bash
# Hidden checks for "Express, a real API" (Hivelog). Runs in the lab image, on the lab network (the db service),
# with the learner's files mounted read-only. LABBOX_CHAPTER and LABBOX_TASKS limit the run.
cd /check/workspace
node /check/tests/check.js
