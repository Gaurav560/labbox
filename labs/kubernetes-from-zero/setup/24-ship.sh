#!/bin/sh
# Chapter 24 setup: the state Busboard is in on release morning, after a busy week. Three things drifted: someone
# turned off the namespace's Pod Security enforcement to debug, someone deleted the database's disruption budget during
# a maintenance, and someone suspended the nightly backup. Run it again by hand to put the drift back:
# sh /lab/setup/24-ship.sh
[ "$(id -u)" != 0 ] || export HOME=/root      # HOME is the learner's, also for root: leave no files of root's in there
bash /lab/setup/busboard.sh 24 --if-missing || exit 1
kubectl label namespace busboard pod-security.kubernetes.io/enforce- >/dev/null 2>&1
kubectl delete pdb db -n busboard --ignore-not-found >/dev/null
kubectl patch cronjob db-backup -n busboard -p '{"spec":{"suspend":true}}' >/dev/null 2>&1
echo "Release morning: Busboard is waiting for its checklist."
