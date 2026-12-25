"""Checks d14: to_camel(name), snake_case to camelCase."""
from common import Case, check


def words(name):
    return [w for w in name.split("_") if w]


def join(first, rest):
    return first + "".join(w[:1].upper() + w[1:] for w in rest)


def first_only(name):
    at = name.find("_")
    return name if at < 0 else name[:at] + name[at + 1:at + 2].upper() + name[at + 2:]


def look(fn, args, got, want):
    if isinstance(got, str) and "_" in got:
        return "There is still an underscore in it. All of them go."
    if isinstance(got, str) and got[:1].isupper():
        return "It begins with a capital letter, and the first word should stay small."
    return ""


NO_WORD = "There is no word in it, so nothing is left: an empty text."
check("to_camel", "d14-camel/names.py", "to_camel", [
    Case("parcel_tracking_id", want="parcelTrackingId"),
    Case("id", want="id", tip="One word alone stays as it is."),
    Case("a_b_c", want="aBC"),
    Case("__parcel__id", want="parcelId", tip="Extra underscores are ignored. Where two of them meet, `split` finds an empty piece, and that is no word."),
    Case("parcel___id_", want="parcelId", tip="Three underscores in a row are ignored too, and one at the end. An empty piece between them is no word, however "
                                              "many there are."),
    Case("address_line_2", want="addressLine2", tip="A digit has no capital form, but the underscore in front of it goes all the same."),
    Case("expected_delivery_date_time", want="expectedDeliveryDateTime"),
    Case("", want="", tip=NO_WORD),
    Case("___", want="", tip=NO_WORD),
], slips=[
    (lambda n: n, "That is the name just as it came in."),
    (lambda n: join("", n.split("_")), "The first word gets a capital letter as well. It has to stay small."),
    (lambda n: join(n.split("_")[0], n.split("_")[1:]), "With an underscore in front, the first piece is empty, and so the first real word counts as the second one. "
                                                        "Leave out the empty pieces first."),
    (first_only, "Only the first underscore is gone. There can be more of them."),
    (lambda n: "".join(words(n)), "The underscores are gone, but every word stays small. From the second word on, the first letter is a capital."),
    (lambda n: "".join(words(n)[:1]) + "".join(w[0].upper() for w in words(n)[1:]), "Only the first letter of the later words is left. The rest of each word belongs "
                                                                                    "behind it."),
    (lambda n: "".join(words(n)[:1]) + "".join("_" + w.capitalize() for w in words(n)[1:]), "The underscores are still there. camelCase has nothing between the "
                                                                                           "words."),
    (lambda n: " ".join(join("", [w]) if i else w for i, w in enumerate(words(n))), "There are spaces between the words. camelCase has nothing there."),
    (lambda n: "".join(words(n)[:1]) + "".join(w.upper() for w in words(n)[1:]), "The later words are capital letters from end to end. Only their first letter should "
                                                                                "be one."),
    (lambda n: join("", words(n)[1:]), "The first word is missing."),
    (lambda n: join("".join(words(n)[:1]), words(n)[1:2]), "Only the first two words are there. A name can have more of them."),
    (lambda n: join("", words(n)) if len(words(n)) == 1 else join("".join(words(n)[:1]), words(n)[1:]), "One word alone is the first word too, so it stays small."),
], look=look, done="Right: extra underscores do no harm, and the first word stays small. Many APIs change their field names in this way, at the border between two languages.")
