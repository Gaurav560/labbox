# Chapter 16: one class built on another. A SaleItem is an Item with a discount.
class Item:
    def __init__(self, name, price):
        self.name = name
        self.price = price

    def to_pay(self):
        return self.price

    def __str__(self):
        return f"{self.name}: ₹{self.to_pay():.2f}"


class SaleItem(Item):
    def __init__(self, name, price, percent):
        super().__init__(name, price)
        self.percent = percent

    def to_pay(self):
        return self.price * (100 - self.percent) / 100


basket = [Item("pen", 15), SaleItem("cake", 40, 25)]
for item in basket:
    print(item)

print("Together:", sum([item.to_pay() for item in basket]))
print(isinstance(basket[1], Item))
