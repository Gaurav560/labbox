#!/bin/sh
# Chapter 15 setup: a Busboard if there is none, then the Gateway API's CRDs and Traefik (traefik.sh). Safe to run again
# by hand (sh /lab/setup/15-gateway.sh).
set -e
[ "$(id -u)" != 0 ] || export HOME=/root      # HOME is the learner's, also for root: leave no files of root's in there
bash /lab/setup/busboard.sh 15 --if-missing
exec sh /lab/setup/traefik.sh
