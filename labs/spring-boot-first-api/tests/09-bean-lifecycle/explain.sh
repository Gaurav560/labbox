#!/usr/bin/env bash
# The app did not start: is it the scope of ReceiptPrinter? Prints what is wrong, or nothing.
# $1: the copy of the learner's project, $2: the log
name=$(grep -m1 -oE "No Scope registered for scope name '[^']*'" "$2" | sed "s/.*name '//; s/'$//")
if [ -n "$name" ]; then
  small=$(printf '%s' "$name" | tr '[:upper:]' '[:lower:]' | tr -d ' ')
  if [ "$small" = prototype ]; then echo "the app does not start: Spring knows no scope called \"$name\". The names of the scopes are written in small letters only."
  else echo "the app does not start: Spring knows no scope called \"$name\". The lesson names the four scopes, and says which one gives a new object each time."; fi
elif grep -q "No thread-bound request found" "$2"; then
  echo "the app does not start: ReceiptPrinter has a scope that exists only while a request is being answered (request or session), but TrapController asks for a receipt at the start already. The task wants another one: a new object each time somebody asks."
fi
