"""Checks d10: valid_ipv4(text), four numbers from 0 to 255."""
import ast

from common import Case, called, check, nodes, open_pattern


def part(p, most=255, zero=True):
    return p.isdigit() and int(p) <= most and (p == "0" and zero or p[0] != "0")


def look(fn, args, got, want):
    if args[0] == "::1" and called(fn, "ip_address"):
        return "`ip_address` reads the longer IPv6 addresses as well. The same module has a class for IPv4 alone."
    if want is True and any(isinstance(c, ast.Constant) and c.value == "255" for n in nodes(fn, ast.Compare) for c in [n.left, *n.comparators]):
        return 'Your code compares two texts, letter by letter, and then `"99"` is larger than `"255"`. Compare the numbers.'
    if want is False and args[0].startswith("192.168.1.") and open_pattern(fn):
        return f"{args[0][10:]} is larger than 255. And {open_pattern(fn)}"
    return open_pattern(fn) if args[0] == "1.2.3.4.5" else ""


check("valid_ipv4", "d10-ipv4/ip.py", "valid_ipv4", [
    Case("192.168.1.10", want=True, tip="Four parts, digits only, none over 255 and no leading zero."),
    Case("255.255.255.255", want=True, tip="255 is the largest number that is allowed."),
    Case("0.0.0.0", want=True, tip="A single 0 is fine. Only a 0 in front of other digits is refused."),
    Case("10.9.0.99", want=True, tip="Four parts, digits only, none over 255 and no leading zero."),
    Case("192.168.1.300", want=False, tip="300 is larger than 255."),
    Case("192.168.1.256", want=False, tip="256 is larger than 255, if only by one."),
    Case("300.1.1.1", want=False, tip="300 is larger than 255, in the first part as well as in the last."),
    Case("10.0.0", want=False, tip="These are three parts, one too few."),
    Case("1.2.3.4.5", want=False, tip="These are five parts, one too many."),
    Case("10.0.0.01", want=False, tip="The last part, 01, has a leading zero."),
    Case("a.b.c.d", want=False, tip="Letters are no digits. Ask for that before `int(...)` reads a part."),
    Case("10.0..1", want=False, tip="Between the two dots there is nothing: an empty part, and no digit."),
    Case("10.0.-1.2", want=False, tip="The minus is no digit, even if `int(...)` can read it."),
    Case("1.2.3. 4", want=False, tip="There is a space in front of the 4. A space is no digit, even if `int(...)` looks past it."),
    Case("::1", want=False, tip="There is no dot in it, so these are not four parts."),
    Case("", want=False, tip="Nothing was typed at all, so there are no four parts."),
], slips=[
    (lambda t: part(t.split(".")[0]) if t.count(".") == 3 else False, "The first part decides alone: a `return` inside the loop ends the function at once. True is "
                                                                      "certain only after the last part."),
    (lambda t: t.count(".") == 3 and any(map(part, t.split("."))), "One good part is enough for your code. All four have to be good."),
    (lambda t: t.count(".") == 3, "Three dots alone do not make an address. The four parts between them have rules too."),
], look=look, done="Right: four parts, digits only, 0 to 255, no leading zeros. To some programs 010 is 8 and to others 10, and a firewall must not guess.")
