"""Checks d07: valid_pin(text), six digits and no 0 in front."""
import ast

from common import Case, check, nodes, open_pattern


def good(text, digits=str.isdigit):
    return len(text) == 6 and digits(text) and text[0] != "0"


def look(fn, args, got, want):
    if args[0] == "012345" and any(isinstance(c, ast.Constant) and c.value == 0 and type(c.value) is int for n in nodes(fn, ast.Compare) for c in n.comparators):
        return 'Your code compares a character with the number 0, and these two are never equal. In a text, that digit is `"0"`, with quotes.'
    if want is False and any(isinstance(n.op, ast.Or) and any("len(" in ast.unparse(v) for v in n.values) for n in nodes(fn, ast.BoolOp)):
        return "`or` is content when one of the questions has the answer yes. All of them have to be right here, and that is `and`."
    return open_pattern(fn) if args[0] == "5600011" else ""


check("valid_pin", "d07-pin-code/pin.py", "valid_pin", [
    Case("560001", want=True, tip="Six digits, and the first one is 5: that is a good one."),
    Case(" 560001 ", want=True, tip="The spaces at the two ends come off first. What is left is a good one."),
    Case(" 110001 ", want=True, tip="The spaces at the two ends come off first. What is left is a good one."),
    Case("012345", want=False, tip="The first digit is 0, and no PIN code begins with that."),
    Case("56 0001", want=False, tip="Only the two ends are trimmed. A space in the middle stays, and a space is no digit."),
    Case("56000", want=False, tip="These are five digits, one too few."),
    Case("5600011", want=False, tip="These are seven digits, one too many."),
    Case("56000a", want=False, tip="The a is no digit."),
    Case("900056", want=True, tip="Every digit from 1 to 9 can stand in front, the 9 as well."),
    Case("", want=False, tip="Nothing was typed at all, so there are no six digits."),
    Case("-56001", want=False, tip="The minus is no digit, even if `int(...)` can read it."),
    Case("   400050", want=True, tip="Several spaces in front come off as well."),
    Case("847396", want=True, tip="Six digits, and the first one is 8: that is a good one."),
    Case("0560001", want=False, tip="These are seven digits, and the first one is 0."),
], slips=[
    (good, "The spaces at the two ends are still there when your code counts. Cut them off first."),
    (lambda t: good(t.replace(" ", "")), "That takes out every space, the one in the middle too. Only the two ends are trimmed."),
], look=look, done="Right: trimmed at the ends, six digits, and no 0 in front. A form that says so at once saves a parcel a long way for nothing.")
