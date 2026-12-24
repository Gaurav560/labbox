# Chapter 11: two lists that belong together, and a place number in front of every line.
names = ["books", "rent", "bus"]
amounts = [120, 9000, 40]

for name, amount in zip(names, amounts):
    print(name, "cost", amount)

pairs = sorted(zip(names, amounts), key=lambda pair: -pair[1])
for place, pair in enumerate(pairs, start=1):
    print(place, pair[0], pair[1])
