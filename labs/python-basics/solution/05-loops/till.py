# Chapter 5: a small till. Type one amount after another, and then the word stop.
total = 0

while True:
    answer = input("Amount (or stop): ")
    if answer == "stop":
        break
    total = total + int(answer)
    print("  so far:", total)

print("You spent", total)
