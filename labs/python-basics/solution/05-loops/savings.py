# Chapter 5: a while loop. How many months of saving until there is enough?
goal = 1000
savings = 0
months = 0

while savings < goal:
    savings = savings + 300
    months = months + 1
    print("Month", months, "saved so far:", savings)

print("Enough after", months, "months.")
