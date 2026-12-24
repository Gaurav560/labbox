#!/usr/bin/env bash
# The app did not start: is it because of the two versions that this chapter builds? Prints what is wrong, or nothing.
# $1: the copy of the learner's project, $2: the log
if grep -q "no ApiVersionStrategy configured\|no ApiVersionResolver provided" "$2"; then
  echo "the app does not start, because Spring does not know where a client names the version it wants. In src/main/resources/application.properties, write: spring.mvc.apiversion.use.header=X-API-Version"
elif grep -qF "to {GET [/products/{id}/view]}" "$2" && ! grep -rq "version *=" "$1/src/main/java"; then
  echo "the app does not start, because two methods in ProductController have the same path. The new one needs its version: @GetMapping(path = \"/products/{id}/view\", version = \"2\")"
elif grep -qF "to {GET [/products]}" "$2"; then
  echo "the app does not start, because two methods in ProductController answer GET /products. The one that creates a product needs @PostMapping instead of @GetMapping."
fi
