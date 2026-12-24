#!/usr/bin/env bash
# wind.sh: writes the wind speed at the dishes, every 2 seconds. (A stand-in for the real sensor: the numbers are made up.)
# An example to read and run (chapter 14, "From a start script to a unit"). Nothing to change here.
while :; do
  echo "$STATION: wind $((RANDOM % 30 + 5)) km/h"
  sleep 2
done
