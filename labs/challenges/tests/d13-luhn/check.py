"""Checks d13: luhn_ok(number), the check digit of cards and IMEI numbers."""
from common import Case, check


def total(digits, double=lambda place, n: place % 2 == 1, nine=9):
    """The sum of the Luhn check, with a slip in it. place: 0 for the last digit; n: how many digits there are."""
    out = 0
    for place, d in enumerate(map(int, reversed(digits))):
        if double(place, len(digits)):
            d *= 2
            d = d - 9 if d > nine else d
        out += d
    return out


def luhn(number, away=" ", few=2, by=10, **slip):
    digits = "".join(c for c in number if c not in away)
    return len(digits) >= few and (digits.isdigit() or digits == "") and total(digits, **slip) % by == 0


FEW = "Fewer than two digits are never a valid number."
check("luhn_ok", "d13-luhn/luhn.py", "luhn_ok", [
    Case("490154203237518", want=True, tip="Counted from the right, your code should add up 8, 2, 5, 5, 3, 4, 3, 0, 2, 8, 5, 2, 0, 9 and 4. That is 60, a multiple of 10."),
    Case("490154203237519", want=False, tip="The last digit is wrong here, so the sum is 61 and no multiple of 10."),
    Case("4111 1111 1111 1111", want=True, tip="These are 16 digits, an even number, and the sum is 30. Every second digit is counted from the right."),
    Case("79927398713", want=True, tip="The sum is 70. Every second digit is counted from the right."),
    Case("59", want=True, tip="5 doubled is 10, and that is over 9: 10 - 9 is 1. Then 1 + 9 is 10."),
    Case("4111 1111 1111 1112", want=False, tip="The last digit is wrong here, so the sum is 31 and no multiple of 10."),
    Case("4111 1111 1111 1116", want=False, tip="The last digit is wrong here, so the sum is 35 and no multiple of 10."),
    Case("7992739871a", want=False, tip="The a is no digit, so the answer is False."),
    Case("4111-1111-1111-1111", want=False, tip="Only spaces are ignored. A dash is no digit, so the answer is False."),
    Case("695-", want=False, tip="Only spaces are ignored. A dash is no digit, so the answer is False."),
    Case("91a", want=False, tip="The a is no digit, so the answer is False."),
    Case("0", want=False, tip=FEW),
    Case("", want=False, tip=FEW),
    Case(" ", want=False, tip=FEW),
    Case("67", want=True, tip="6 doubled is 12, and 12 - 9 is 3. Then 3 + 7 is 10."),
    Case("64", want=False, tip="6 doubled is 12, and 12 - 9 is 3. Then 3 + 4 is 7."),
], slips=[
    (lambda n: luhn(n, double=lambda place, size: (size - 1 - place) % 2 == 1), "Your code counts every second digit from the left. Count from the right: with 16 "
                                                                                "digits these are other ones."),
    (lambda n: luhn(n, double=lambda place, size: (size - 1 - place) % 2 == 0), "Your code counts every second digit from the left. Count from the right."),
    (lambda n: luhn(n, double=lambda place, size: place % 2 == 0), "Your code doubles the last digit, and then every second one. The last digit stays as it is, and "
                                                                   "the one before it is the first to be doubled."),
    (lambda n: luhn(n, nine=99), "A doubled digit that is over 9 stays as it is in your sum. 9 has to come off."),
    (lambda n: luhn(n, nine=10), "A doubled 5 is 10, and that is over 9 as well: 9 has to come off."),
    (lambda n: luhn(n, away=""), "The spaces make your answer False. They are ignored, so take them out first."),
    (lambda n: luhn(n, few=0), "An empty text has the sum 0, and 0 is a multiple of 10. " + FEW),
    (lambda n: luhn(n, few=1), "One digit alone can pass the sum, 0 for example. " + FEW),
    (lambda n: luhn(n, away=" -"), "Your code takes out the dashes too. Only spaces are ignored: everything else that is no digit makes the answer False."),
    (lambda n: luhn("".join(c for c in n if c.isdigit())), "Your code leaves out whatever is no digit. Only spaces are ignored: everything else makes the answer "
                                                           "False."),
    (lambda n: total(n.replace(" ", "")) % 10 if luhn(n, by=1) else False, "That is the remainder itself. The number is valid when it is 0: that question has the "
                                                                          "answer True or False."),
    (lambda n: luhn(n, double=lambda place, size: True), "Your code doubles every digit. Only every second one is doubled."),
    (lambda n: luhn(n, double=lambda place, size: False), "Your code adds up the digits as they are. Every second one has to be doubled first."),
    *[(lambda n, k=k: luhn(n) and len(n.replace(" ", "")) == k, "Your code wants a certain number of digits. The check works for any number of them, from two "
                                                                "up: an IMEI has 15, and most cards have 16.") for k in (15, 16)],
    (lambda n: luhn(n, by=5), "Your code is content with a multiple of 5. It has to be a multiple of 10."),
], done="Right: from the right, for any number of digits, and one wrong digit is always found. Rohit's counter can say so while the customer is still there.")
