#!/usr/bin/env bash
# args.sh: shows what a script sees of the words after its name. Run it like this: bash args.sh Jupiter "Crab Nebula"
echo "name of script: $0"
echo "first: $1, second: $2"
echo "how many: $#"
echo "all:" "$@"
