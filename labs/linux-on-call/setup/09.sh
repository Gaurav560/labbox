#!/usr/bin/env bash
# Chapter 9: a server folder with one huge log, whose files lost their permissions in a careless copy.
. /lab/setup/common.sh
fresh 09-disk-full
rm -rf server
cp -r /lab/files/09-disk-full/server server   # the same files as in starter/, so running this again repairs them
chmod 644 server/bin/*.sh server/config/*.env server/var/log/app/*.log
