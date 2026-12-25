import r


def test_count_tokens():
    def check():
        from tokens import ENCODING, count_tokens
        for text, want in [("What is the onion rate today?", 7), ("आज कांद्याचा भाव काय आहे?", 8), ("Pimpalgaon", 4), ("", 0)]:
            got = count_tokens(text)
            if type(got) is int and got == want:
                continue
            why = f"{text!r} is {want} tokens, and your function returned {got!r}."
            if got is None:
                why += " None means that the return is missing."
            elif isinstance(got, (list, tuple)):
                why += " That is the list of token numbers. The answer is how many there are."
            elif isinstance(got, str):
                why += " That is a text, not a number."
            elif got == len(text) and text:
                why += " That is the number of characters."
            elif got == len(text.split()) and text:
                why += " That is the number of words."
            else:
                why += " Let ENCODING turn the text into its token numbers, and count those."
            return r.failed("count_tokens", why, want, repr(got))
        r.passed("count_tokens", "7 tokens for an English question, 8 for the same question in Marathi. main.py shows where the cuts are.")
    r.task("count_tokens", check)


def test_fit_window():
    def check():
        from tokens import ENCODING, count_tokens, fit_window
        size = lambda messages: sum(len(ENCODING.encode(m)) for m in messages)  # noqa: E731
        chat = ["Hello, I am Ravi from Lasalgaon.", "I grow onions on 3 acres.", "My cold storage booking is 40 crates.",
                "Can I add 20 more crates next week?"]
        gap = ["Yes.", "My cold storage booking is 40 crates and it ends on Friday.", "Can I add 20 more crates next week?"]
        for messages, budget, keep in [(chat, 25, 2), (chat, 27, 3), (chat, 1000, 4), (chat, 5, 0), (gap, 15, 1), ([], 10, 0)]:
            got, want = fit_window(list(messages), budget), messages[len(messages) - keep:]
            if got == want:
                continue
            why = f"fit_window({'chat' if messages is chat else messages}, {budget}) does not give the right messages."
            if any(count_tokens(m) != size([m]) for m in chat):
                why += " It counts with count_tokens, and that is not right yet. Repair the first task first, then press Check again."
            elif budget != 25 and fit_window(list(chat), 25) != chat[2:]:
                why += " Called a second time, your function does not give the same answer as before. A list or a total that lives outside the function keeps what the last call left in it: make both inside."
            elif got is None and budget == 1000:
                why += " Here every message fits, so the loop goes on to its end, and behind it no return follows. None is the result."
            elif got is None:
                why += " None means that the return is missing, or that it gives back None itself: kept.reverse() turns the list around and returns nothing."
            elif isinstance(got, str):
                why += " That is one text. Give back a list, with each message as one item."
            elif not isinstance(got, list):
                why += " That is not a list yet: put list(...) around it."
            elif want and got == want[::-1]:
                why += " These are the right messages, newest first. Turn them back into their original order."
            elif budget == 27 and got == chat[2:]:
                why += " Three messages are exactly 27 tokens. A budget may be used up completely: stop only when the total would be more than the budget."
            elif messages is gap and got == [gap[0], gap[2]]:
                why += " The middle message does not fit, and your function went on to an older one. That leaves a gap in the conversation: stop there."
            elif budget == 25 and got == chat:
                why += f" The whole conversation came back, {size(got)} tokens. Keep a running total of the tokens: it starts at 0, grows with every message you keep, and must not pass the budget."
            elif got and size(got) > budget:
                why += f" Those messages are {size(got)} tokens, more than the budget. Ask whether a message still fits before you take it, not after."
            elif got and got == messages[:len(got)]:
                why += " Those are the oldest messages. Start at the end of the list."
            elif want and not got:
                why += f" Nothing was kept, although the newest message has only {size(messages[-1:])} tokens. The budget is a number of tokens, not of characters or words."
            return r.failed("fit_window", why, want, got)
        r.passed("fit_window", "With a budget of 25 tokens the two newest messages stay, 19 tokens. The oldest messages fall out first.")
    r.task("fit_window", check)
