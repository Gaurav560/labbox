#!/usr/bin/env bash
# The app did not start: is the @Id in Product.java the one of Spring Data? Prints what is wrong, or nothing.
# $1: the copy of the learner's project
p=$(find "$1/src/main/java" -name Product.java 2>/dev/null | head -1)
[ -n "$p" ] || exit 0
if grep -qE '^import org\.springframework\.data\.annotation\.(Id|\*);' "$p" && ! grep -qE '^import jakarta\.persistence\.Id;' "$p"; then
  echo "Product has an @Id, but the wrong one: JPA does not know org.springframework.data.annotation.Id, so for JPA the entity has no identifier. Import jakarta.persistence.Id instead."
fi
