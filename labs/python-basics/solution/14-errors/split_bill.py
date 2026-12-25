# Chapter 14: one try, two kinds of trouble. It uses your own to_number, so finish that task first.
from errors import to_number

bills = [("900", 3), ("abc", 3), ("900", 0)]

for amount, people in bills:
    try:
        share = to_number(amount) / people
        print("each pays", share)
    except ValueError as error:
        print("skipped:", error)
    except ZeroDivisionError:
        print("skipped: nobody is there to pay")
