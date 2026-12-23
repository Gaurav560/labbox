#!/usr/bin/env bash
# sloppy.sh FOLDER: removes the .tmp files of a folder. It works on a good day. Run shellcheck on it and see.
cd $1
rm -f *.tmp
echo "cleaned $1"
