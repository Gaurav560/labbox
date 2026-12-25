import r


WORDS = {"photos": ["photo"], "status": ["status", "update", "where is"], "new_claim": ["new claim"],
         "documents": ["attach", "rc", "invoice", "estimate", "pan"],
         "complaint": ["complaint", "escalat", "unhappy", "disappointed", "poor service"]}


def email(subject, body=""):
    return {"subject": subject, "body": body, "minutes": "5"}


def why(classify, e, want, got):
    """The reason for a wrong kind, found by trying the same words in another form."""
    text = f"{e['subject']} {e['body']}"
    if got is None:
        return " Your function gave back nothing. Its answer needs a `return`" + (", also when no word matches." if want == "other" else ".")
    if got not in WORDS and got != "other":
        return " The names of the kinds are the ones in the table, letter by letter."
    if classify(email(e["subject"].lower(), e["body"].lower())) == want:
        return " The same email in small letters comes out right, so your function still sees a difference between PHOTO and photo."
    if e["body"] and classify(email(text)) == want:
        return " Here the word that decides is in the body."
    if classify(email("", text)) == want:
        return " Here the word that decides is in the subject."
    if got in WORDS and not any(word in text.lower() for word in WORDS[got]):
        return (f" No word of {got!r} is in this email, so the condition for {got!r} is always true. Python reads `if \"a\" or \"b\" in text` as "
                "`if \"a\"`, and a text that is not empty counts as true: every word needs its own `in text`.")
    if want == "photos" and got == "documents":
        return " Check \"photo\" first: a photo email often says \"attached\" too, and it belongs with photos."
    if want == "new_claim" and got == "documents":
        return " Check \"new claim\" before the document words: a new claim often has an attachment."
    if want in WORDS and got in WORDS and list(WORDS).index(got) > list(WORDS).index(want):
        return f" Words of both kinds are in it, and {want!r} stands further up in the table than {got!r}. So it is asked first."
    word = next((word for word in WORDS.get(want, []) if word in text.lower()), "")
    if word and classify(email(word)) == want:
        return (f" The word {word!r} is only a part of a longer word here. Ask whether the text contains it. After `.split()` there is a list, and in a "
                "list Python looks for the whole word.")
    if word:
        return f" The table's word {word!r} is in this email. Is it in your rule for {want!r}?"
    return ""


def test_classify_email():
    def check():
        from discovery import classify
        cases = [
            (email("Photos for claim DS-26-10014", "attached"), "photos"),
            (email("Re: PHOTO needed"), "photos"),
            (email("Where is my claim?"), "status"),
            (email("Any update?", "It has been two weeks."), "status"),
            (email("Status of claim DS-26-10052"), "status"),
            (email("Hello", "Where is my claim now?"), "status"),
            (email("New claim - scooter theft", "FIR attached"), "new_claim"),
            (email("Invoice from garage"), "documents"),
            (email("Garage estimate"), "documents"),
            (email("Documents", "Sending PAN and cancelled cheque for the payout."), "documents"),
            (email("RC and licence"), "documents"),
            (email("My driving licence", "Please find it attached."), "documents"),
            (email("Escalation", "pending for a month"), "complaint"),
            (email("Two weeks and no reply", "Very DISAPPOINTED."), "complaint"),
            (email("Service", "Very poor service."), "complaint"),
            (email("Complaint about delay", "Nobody has called me back."), "complaint"),
            (email("Two weeks", "I am very unhappy with this."), "complaint"),
            (email("Hello", "Thank you for the help."), "other"),
            (email("New claim DS-26-10120", "Any update on it?"), "status"),
            (email("Complaint", "The invoice of the garage was refused."), "documents"),
        ]
        for e, want in cases:
            got = classify(e)
            if got != want:
                return r.failed("classify_email", f"For the subject {e['subject']!r} and the body {e['body']!r} the kind should be {want!r}. "
                                f"Look in the subject and the body together, whatever the case of the letters, and test the kinds in the "
                                f"order of the task's table.{why(classify, e, want, got)}", want, got)
        r.passed("classify_email", "Simple rules, in a careful order, sorted 40 real emails. Discovery starts with counting, not with a model.")
    r.task("classify_email", check)


def test_costliest_kind():
    def check():
        from discovery import costliest, load_inbox
        got = costliest(load_inbox())
        got = tuple(got) if isinstance(got, list) else got
        if got != ("photos", 44.6):
            if got == "photos":
                return r.failed("costliest_kind", "Photos is right. Give back two things: the kind, and its share of all the minutes in percent.",
                                ("photos", 44.6), got)
            if isinstance(got, tuple) and len(got) == 2 and got[1] == "photos":
                return r.failed("costliest_kind", "Your two answers have changed places. First comes the kind, and then its share.", ("photos", 44.6), got)
            if isinstance(got, tuple) and got and got[0] == "photos":
                text = " The share is a number, without a percent sign and without quotes." if isinstance(got[-1], str) else ""
                return r.failed("costliest_kind", "Photos is right. Its share is 207 of 464 minutes (the minutes of all 40 emails, also of the kind "
                                f"`other`): 207 / 464 * 100, rounded to 1 decimal.{text}", ("photos", 44.6), got)
            if isinstance(got, tuple) and got and got[0] == "status":
                return r.failed("costliest_kind", "Status has the most emails, not the most minutes. It is also the last name in the alphabet, and that is "
                                "what `max(minutes)` compares when nobody tells it to compare the minutes.", ("photos", 44.6), got)
            return r.failed("costliest_kind", "Add up the minutes per kind (minutes_by_kind does that), take the kind with the most minutes, "
                            "not the most emails, and its share of all minutes.", ("photos", 44.6), got)
        small = [{"subject": "status?", "body": "", "minutes": "2"}, {"subject": "status", "body": "", "minutes": "2"},
                 {"subject": "photo", "body": "", "minutes": "10"}]
        if tuple(costliest(small)) != ("photos", 71.4):
            return r.failed("costliest_kind", "Two quick status emails (4 minutes) cost less than one photo email (10 minutes): rank by "
                            "minutes, not by count.", ("photos", 71.4), costliest(small))
        other = [{"subject": "Photo", "body": "", "minutes": "10"}, {"subject": "New claim", "body": "", "minutes": "24"},
                 {"subject": "Status?", "body": "", "minutes": "6"}]
        if tuple(costliest(other)) != ("new_claim", 60.0):
            return r.failed("costliest_kind", "In another inbox another kind can win: one photo email of 10 minutes, one new claim of 24 and one status email "
                            "of 6. Is the word \"photos\" written into your function?", ("new_claim", 60.0), costliest(other))
        r.passed("costliest_kind", "Status emails are many but quick; photo emails cost 44.6% of the time. That is the problem to solve first.")
    r.task("costliest_kind", check, after=("classify_email", "classify"))
