#!/bin/bash
# tiny_app.sh LOG: a very small app, to try things on. It opens its log once, keeps it open, and adds a line every second,
# as real apps do. (Chapter 9, "The trap". Nothing to change here.)
exec >> "$1"          # from here on, all this program prints is added to the end of LOG, which stays open
while :; do
  echo "$(date '+%H:%M:%S') DEBUG still here"
  sleep 1
done
