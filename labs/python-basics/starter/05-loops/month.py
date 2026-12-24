# Chapter 5: three weeks of spending. Each week is a list of its own, inside one big list.
month = [
    [120, -50, 80],
    [450, 900, 300],
    [60, 40],
]

for week in month:
    print("Week:", week)
    for amount in week:
        if amount < 0:
            continue
        if amount > 500:
            print("  too much:", amount)
            break
        print("  fine:", amount)
