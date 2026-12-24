# Chapter 10: a set that grows. Who comes to the shop for the first time today?
visits = ["Asha", "Ravi", "Asha", "Meera", "Ravi"]
seen = set()

for name in visits:
    if name in seen:
        print(name, "again")
    else:
        print(name, "is new")
        seen.add(name)

print(len(seen), "different people")

seen.discard("Ravi")
seen.discard("Kabir")
print(sorted(seen))
