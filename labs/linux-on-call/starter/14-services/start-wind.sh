#!/usr/bin/env bash
# start-wind.sh: the old way to keep the wind monitor running. wind.service does the same job, and more.
# (On the real server the folder is /srv/wind.) Nothing to change here.
cd /workspace/14-services
export STATION=dish-1
nohup /usr/bin/bash wind.sh >> wind.log 2>&1 &
echo $! > wind.pid
