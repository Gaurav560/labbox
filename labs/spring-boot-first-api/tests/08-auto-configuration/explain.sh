#!/usr/bin/env bash
# The app did not start: two Greeter beans, and perhaps a condition on the wrong one? Prints what is wrong, or nothing.
# $1: the copy of the learner's project, $2: the log
grep -q "GreetingController required a single bean, but 2 were found" "$2" || exit 0
if grep -rqE "^ *@([a-z]+\.)*ConditionalOnMissingBean" "$1/src/main/java/com/shop"; then
  echo "the app does not start, because there are two Greeter beans, shopGreeter and defaultGreeter. Your condition stands on the shop's own bean, in com.shop. It belongs on the bean that should step aside: defaultGreeter, in ShopKit's GreetingAutoConfiguration."
elif ann=$(awk '/^ *(\/\/|\*|\/\*)/ {next} /Greeter defaultGreeter\(/ {print t; exit} /[;{}] *$/ {t = ""; next} {t = t " " $0}' "$1"/src/main/java/com/shopkit/greeting/GreetingAutoConfiguration.java 2>/dev/null | grep -oE "@Conditional[A-Za-z]*(\([^@]*\))?" | head -1) && [ -n "$ann" ]; then
  echo "the app does not start, because there are two Greeter beans, shopGreeter and defaultGreeter. defaultGreeter has a condition now, $ann, and it was true here, so the default was made all the same. Which condition is true only as long as there is no bean of the type Greeter?"
else
  echo "the app does not start, because there are two Greeter beans, the shop's own (shopGreeter) and ShopKit's default (defaultGreeter), and GreetingController asks for one. The default should step aside as soon as the shop has its own."
fi
