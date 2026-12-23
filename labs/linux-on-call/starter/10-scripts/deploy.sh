#!/usr/bin/env bash
# deploy.sh: build the site, then copy it into the folder named by the TARGET variable.
# Run it like this: TARGET=live bash deploy.sh
# TODO (task safe_deploy): this script keeps going after a failure, and it runs even when TARGET is not set, or is set to
# nothing. Make it stop at the first failure, and refuse to run without a TARGET.
./build.sh
rm -rf "$TARGET"/site
cp -r site "$TARGET"/
echo "Deployed to $TARGET"
