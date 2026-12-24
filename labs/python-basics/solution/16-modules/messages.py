# Chapter 17: the bank sends a text message for every payment. A pattern finds the amount in it.
import re

messages = [
    "Paid Rs 450 to Fresh Mart on 2026-03-03.",
    "Your parcel arrives on 2026-03-04.",
    "Paid Rs 1299 to Metro Shoes on 2026-03-28.",
]

for message in messages:
    found = re.search(r"Rs (\d+)", message)
    if found:
        print("paid:", found.group(1))
    else:
        print("no payment:", message)
