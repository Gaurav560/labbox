# Chapter 6: this program stops at breakpoint() and waits for your questions. Type c to let it go on.
def doubled_total(prices):
    total = 0
    for price in prices:
        breakpoint()
        total = total + price
    return total * 2


print(doubled_total([10, 20]))
