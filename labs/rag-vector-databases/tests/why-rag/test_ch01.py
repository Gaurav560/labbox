import re
import types

import r

QUESTIONS = [("How often do we change the camera trap batteries?", 3), ("tiger leopard gaur bear snake elephant", 5), ("drone permit form", 2),
             ("fire season towers", 4), ("monsoon closure", 3), ("snakebite", 3), ("safari guide", 3), ("big cat", 3)]


def ranked(score, sections, k):
    """The ids of the sections with a score above 0, the highest first; equal scores keep the order of the list."""
    rows = [(score(s), s["id"]) for s in sections]
    return [i for n, i in sorted((row for row in rows if row[0] > 0), key=lambda row: -row[0])][:k]


def slips(words):
    """What the usual slips would give, each with the sentence that names it: [(ids for (question, k, sections), sentence)]."""
    def both(s):
        return s["title"] + " " + s["text"]

    def by(count):
        return lambda q, k, sections: ranked(lambda s: count(words(q), s), sections, k)

    def cut_first(q, k, sections):
        shared = [s for s in sections if words(q) & words(both(s))][:k]
        return ranked(lambda s: len(words(q) & words(both(s))), shared, k)

    return [
        (by(lambda q, s: len(q & words(s["title"] + s["text"]))),
         "Something is missing between the title and the text. Without a space there, the last word of the title and the first word of the text become "
         "one long word, \"SnakebiteRussell\", and no question ever finds it."),
        (by(lambda q, s: len(q & words(s["text"]))),
         "Your result fits a search in the text alone. The words of the title count too: \"monsoon\" and \"closure\" stand in the title of FM-6.5, and "
         "neither is in its text."),
        (by(lambda q, s: len(q & words(s["title"]))), "Your result fits a search in the titles alone. The words of the section's text count too."),
        (by(lambda q, s: len(q & words(s["title"])) + len(q & words(s["text"]))),
         "A word that is in the title and in the text counts once, not twice. Take the words of title and text together first, then compare them with "
         "the words of the question."),
        (by(lambda q, s: max(len(q & words(s["title"])), len(q & words(s["text"])))),
         "Title and text have to be counted together. Of \"safari guide\", one word is in the title of FM-6.1 and the other in its text: that makes 2."),
        (by(lambda q, s: len(q | words(both(s)))),
         "a | b gives all the words of two sets. You need only the words that are in both of them, and for that Python has another sign."),
        (by(lambda q, s: sum(both(s).lower().count(w) for w in q)),
         "Your score counts how often a section uses the words of the question. Count how many different words of the question it has, each one once."),
        (by(lambda q, s: sum(w in both(s).lower() for w in q)),
         "Only whole words count. Your search also finds a word inside a longer one, like \"snake\" in \"snakebite\". Compare the words that words(...) "
         "gives you for the question and for the section."),
        (lambda q, k, sections: ranked(lambda s: len(set(q.lower().split()) & set(both(s).lower().split())), sections, k),
         "Get the words with words(...), for the question and for the section. split() leaves full stops and commas on them, and it keeps words like \"the\"."),
        (lambda q, k, sections: ranked(lambda s: len(words(q) & set(both(s).lower().split())), sections, k),
         "Get the words of the section with words(...), too. split() leaves full stops and commas on them, so \"trap,\" is not \"trap\"."),
        (by(lambda q, s: len(q & words(both(s))) / len(words(both(s)))),
         "The score is the number of shared words itself. Do not divide it by the number of words in the section."),
        (lambda q, k, sections: ranked(lambda s: 1 if words(q) & words(both(s)) else 0, sections, k),
         "These are the first sections of the manual that share a word, not the ones that share the most. Sort them by their score, the highest first, before "
         "you cut the list to k. (sorted(...) gives you a new list: does your code keep it?)"),
        (cut_first, "You cut the list to k first and sorted it afterwards. Better sections further down in the manual were gone by then. Sort all of them, then cut."),
        (lambda q, k, sections: ranked(lambda s: len(words(q) & words(both(s))), sections[:1], k),
         "Your function looks at the first section only. Is the return inside the loop? It has to stand after the loop, as far to the left as the for."),
        (lambda q, k, sections: ranked(lambda s: len(words(q) & words(both(s))), sections, 3),
         "You return 3 sections whatever k is. Cut the list at k, the number that the function was given."),
    ]


def what_is_wrong(question, k, ids, sections, words):
    """One exact sentence about the first thing that differs from the right answer, when none of the usual slips explains every result."""
    points = {s["id"]: len(words(question) & words(s["title"] + " " + s["text"])) for s in sections}
    best = ranked(lambda s: points[s["id"]], sections, k)
    zero = [i for i in ids if not points.get(i)]
    if zero:
        return f"{zero[0]} shares no word with the question {question!r}, so it does not belong in the result. Leave out every section that scores 0."
    if len(ids) > k:
        return f"Return at most k sections: for k={k} you returned {len(ids)}."
    got = [points[i] for i in ids]
    if got == [points[i] for i in best]:
        want, instead = next((a, b) for a, b in zip(best, ids) if a != b)
        return (f"{want} and {instead} share the same number of words with the question ({points[want]}), and {want} comes first in the "
                "manual, so it comes first here too. Sort by the score alone, with key=: sorted keeps the order of equal items. "
                "And count each word of the question once, however often a section repeats it.")
    if sorted(ids) == sorted(best):
        return "The right sections, in the wrong order. The section that shares the most words comes first."
    if len(ids) == len(best) and got == sorted(got) and got[0] == min(n for n in points.values() if n):
        return ("Your list starts with the sections that share the fewest words. Sort the other way round: the highest score "
                "first. Then cut the list to k.")
    if len(ids) < len(best):
        return f"For {question!r} with k={k} there are {len(best)} sections to return, and you returned {len(ids)}."
    return ("Score each section by how many different words of the question, words(question), are also in the words of its title "
            "and text.")


def not_a_list_of_sections(got, question):
    """What to say when the function gave back something else than a list of section dicts, or None when all is well."""
    if got is None:
        return "keyword_search returned None. End the function with a return of the list of sections.", "a list of sections"
    if isinstance(got, (tuple, types.GeneratorType, filter, map)):
        return f"Return a list. This is a {type(got).__name__}: put list(...) around it, or build it with square brackets.", "a list of sections"
    if not isinstance(got, list) or any(not isinstance(s, dict) or "id" not in s for s in got):
        return "Return a list of the section dicts themselves (with id, title and text), not their ids or scores.", "[{'id': 'FM-3.2', ...}, ...]"
    return None


def test_keyword_search():
    def check():
        import fieldbook as fb
        sections, manual = fb.load_sections(), fb.load_sections()
        results = []
        for question, k in QUESTIONS:
            r.trying(f"in the call keyword_search({question!r}, sections, k={k})" + (", where no section shares a word with the question" if question == "big cat" else ""))
            got = fb.keyword_search(question, sections, k=k) if k != 3 else fb.keyword_search(question, sections)
            wrong = not_a_list_of_sections(got, question)
            if wrong and got is None and results:
                return r.failed("keyword_search", f"For {question!r} your function gave back None. No section shares a word with it, so give back the empty list there: [].", [], None)
            if wrong:
                return r.failed("keyword_search", wrong[0], wrong[1], repr(got)[:80])
            results.append([s["id"] for s in got])
            now = [s["id"] for s in sections]
            if now != [s["id"] for s in manual]:
                did = "took sections out of" if len(now) < len(manual) else "put into another order"
                return r.failed("keyword_search", f"Your function {did} the list that it was given. The next question then no longer finds the whole manual in its own "
                                "order. Leave that list as it is: sorted(...) makes a new one, and so do square brackets with a for inside.")
        want = [ranked(lambda s: len(fb.words(question) & fb.words(s["title"] + " " + s["text"])), manual, k) for question, k in QUESTIONS]
        if results != want:
            n = next(n for n in range(len(want)) if results[n] != want[n])
            slip = next((sentence for ids, sentence in slips(fb.words) if [ids(q, k, manual) for q, k in QUESTIONS] == results), None)
            message = slip or what_is_wrong(*QUESTIONS[n], results[n], manual, fb.words)
            return r.failed("keyword_search", message + (f"   The question was {QUESTIONS[n][0]!r}, with k={QUESTIONS[n][1]}." if slip else ""), want[n], results[n])
        r.passed("keyword_search", "Your first search: the sections that share the most words with the question. Fast, "
                 "simple, and blind to meaning, as \"big cat\" shows.")
    r.task("keyword_search", check)


def pieces_of(text):
    return [p.strip() for p in re.split(r"\n[ \t]*\n", text.strip()) if p.strip()]


def gap(text):
    """The most empty lines that stand side by side in the text."""
    return max((g.count("\n") - 1 for g in re.findall(r"\n[ \t\n]*\n", text)), default=0)


def shown(text, n=120):
    return repr(text[:n] + ("..." if len(text) > n else ""))


def what_is_wrong_in_the_text(text, q, sections):
    """(message, expected, actual) for the user message, or None when it is laid out as the lesson says."""
    if not text.startswith("Manual sections:"):
        return "Start the user message with \"Manual sections:\".", "Manual sections:", text[:30]
    if sections and re.search(r"\{\w+(\[|\.|\})", text):
        return ("The curly braces came through as they are, so Python put no value in. The text needs an f before its opening quote.",
                f"[{sections[0]['id']}] {sections[0]['title']}", shown(text[text.index("{"):], 60))
    blocks = [f"[{s['id']}] {s['title']}\n{s['text']}" for s in sections]
    there = [b in text for b in blocks]
    if any(there) and not all(there):
        s = sections[there.index(False)]
        return (f"{s['id']} is missing. Every section that was given belongs in the text, not only one of them. Is a return inside the loop, or does each round of the "
                "loop write over the text of the round before?", f"[{s['id']}] {s['title']}", shown(text))
    if sections and not there[0]:
        s = sections[0]
        return ("Write each section as \"[FM-4.2] Meeting a tiger\" on one line and its text on the next, so the model can name the section it used.",
                f"[{s['id']}] {s['title']}\\n{s['text'][:30]}...", shown(text))
    if not text.rstrip().endswith(f"Question: {q}"):
        return "End the user message with \"Question: \" and the question.", f"Question: {q}", text[-60:]
    pieces, want = pieces_of(text), ["Manual sections:", *blocks, f"Question: {q}"]
    if pieces != want and sorted(pieces) == sorted(want):
        return ("The sections stand in another order than they were given. The best one comes first, so keep their order.",
                ", ".join(p[1:7] for p in want[1:-1]), ", ".join(p[1:7] for p in pieces[1:-1]))
    if not sections and pieces != want:
        return ("With an empty list of sections the text has only the line \"Manual sections:\" and the question.", " / ".join(want), " / ".join(pieces))
    if pieces != want:
        return ("Put one empty line between all the pieces: the line \"Manual sections:\", each section in the order it was given, and the question. Two line "
                "breaks, \"\\n\\n\", make one empty line.", f"{len(want)} pieces with an empty line between them", f"{len(pieces)} pieces: " + repr([p[:24] for p in pieces]))
    if sections and gap(text) > 1:      # without sections, the line breaks around their empty place may stay: the course's own version leaves them
        return (f"Between two pieces there are {gap(text)} empty lines, and one is enough. Two line breaks, \"\\n\\n\", make one empty line.", "1 empty line", f"{gap(text)} empty lines")
    return None


def test_context_prompt():
    def check():
        import fieldbook as fb
        sections = fb.load_sections()[9:11]
        q = "What do I do if I meet a tiger?"
        r.trying("in a call with two sections")
        got = fb.build_prompt(q, sections)
        if not isinstance(got, list) or len(got) != 2 or not all(isinstance(m, dict) for m in got):
            what = f"a list of {len(got)}" if isinstance(got, list) else "None" if got is None else f"a {type(got).__name__}"
            return r.failed("context_prompt", "Return a list of two messages, each a dict: the system message and one user message."
                            + (" Two values with a comma between them are a tuple; square brackets around them make a list." if isinstance(got, tuple) else ""), "a list of 2 messages", what)
        if got[0] != {"role": "system", "content": fb.SYSTEM}:
            return r.failed("context_prompt", "The first message is the system message: role \"system\", content SYSTEM.",
                            {"role": "system", "content": fb.SYSTEM[:40] + "..."}, repr(got[0])[:80])
        user = got[1]
        if user.get("role") != "user":
            return r.failed("context_prompt", "The second message has the role \"user\".", "user", user.get("role"))
        text = user.get("content", "")
        if not isinstance(text, str):
            return r.failed("context_prompt", "The content of the user message is one text (a string), not a list. Join the pieces first.",
                            "str", type(text).__name__)
        wrong = what_is_wrong_in_the_text(text, q, sections)
        if wrong:
            return r.failed("context_prompt", *wrong)
        try:
            empty = fb.build_prompt(q, [])
        except Exception as e:  # noqa: BLE001
            return r.failed("context_prompt", "build_prompt must also work when the search found nothing, that is with an empty list "
                            f"of sections. It stopped with {type(e).__name__}: {e}.")
        if not isinstance(empty, list) or len(empty) != 2 or not isinstance(empty[1], dict) or not isinstance(empty[1].get("content"), str):
            return r.failed("context_prompt", "With an empty list of sections, build_prompt still returns two messages. The user message then has only the line "
                            "\"Manual sections:\" and the question.", "a list of 2 messages", repr(empty)[:80])
        wrong = what_is_wrong_in_the_text(empty[1]["content"], q, [])
        if wrong:
            return r.failed("context_prompt", ("" if "empty list" in wrong[0] else "This was the call with an empty list of sections. ") + wrong[0], *wrong[1:])
        r.passed("context_prompt", "Retrieval plus generation: the model now reads the manual's sections before it answers. "
                 "That is RAG, in two functions.")
    r.task("context_prompt", check)
