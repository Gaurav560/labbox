#!/usr/bin/env bash
# One more merchant in MERCHANTS for this run: names typed in by hand, or an order that is right only by chance, then show.
# $1: the copy of the learner's project
f=$(find "$1/src/main/java" -name MerchantController.java 2>/dev/null | head -1)
[ -z "$f" ] || sed -i -E '/MERCHANTS *= *List\.of\(/ s/"Annapurna Mess"\)/"Annapurna Mess", "Book Bazaar")/' "$f"
