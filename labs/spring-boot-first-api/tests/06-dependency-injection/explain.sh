#!/usr/bin/env bash
# The app did not start: can Spring not choose a gateway? Prints what is wrong, or nothing.
# $1: the copy of the learner's project, $2: the log
if grep -q "more than one 'primary' bean found" "$2"; then
  echo "the app does not start, because more than one gateway is marked as the one to use. Only one can be the main gateway: leave the mark on UpiGateway and take it off the others."
elif grep -qE "CheckoutService required a single bean, but [0-9]+ were found" "$2"; then
  echo "the app does not start, because more than one bean fits the PaymentGateway that CheckoutService asks for (cardGateway and upiGateway), and nothing says which of them is the main one."
fi
