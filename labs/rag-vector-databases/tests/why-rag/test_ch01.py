import re

import r


def scored(question, sections):
    """Every section that shares a word with the question, best first: (shared words, place in the manual, id)."""
    import fieldbook as fb
    asked = fb.words(question)
    rows = [(len(asked & fb.words(s["title"] + " " + s["text"])), n, s["id"]) for n, s in enumerate(sections)]
    return sorted((row for row in rows if row[0] > 0), key=lambda row: (-row[0], row[1]))


def what_is_wrong(question, k, ids, sections):
    """One exact sentence about the first thing that differs from the right answer."""
    rows = scored(question, sections)
    points = {i: n for n, _, i in rows}
    best = [i for _, _, i in rows[:k]]
    zero = [i for i in ids if i not in points]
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
    if len(ids) == len(best) and got == sorted(got) and got[0] == min(points.values()):
        return ("Your list starts with the sections that share the fewest words. Sort the other way round: the highest score "
                "first. Then cut the list to k.")
    if len(ids) < len(best):
        return f"For {question!r} with k={k} there are {len(best)} sections to return, and you returned {len(ids)}."
    return ("Score each section by how many different words of the question, words(question), are also in the words of its title "
            "and text.")


def test_keyword_search():
    def check():
        import fieldbook as fb
        sections = fb.load_sections()
        q = "How often do we change the camera trap batteries?"
        got = fb.keyword_search(q, sections)
        if got is None:
            return r.failed("keyword_search", "keyword_search returned None. End the function with a return of the list of sections.")
        if not isinstance(got, list) or (got and not isinstance(got[0], dict)):
            return r.failed("keyword_search", "Return a list of the section dicts themselves (with id, title and text), not "
                            "their ids or scores.", "[{'id': 'FM-3.2', ...}, ...]", repr(got)[:80])
        for question, k in [(q, 3), ("tiger leopard gaur bear snake elephant", 5), ("drone permit form", 2), ("fire season towers", 4)]:
            r.trying(f"in the call keyword_search({question!r}, sections, k={k})")
            ids = [s["id"] for s in fb.keyword_search(question, sections, k=k)]
            want = [i for _, _, i in scored(question, sections)[:k]]
            if ids != want:
                return r.failed("keyword_search", what_is_wrong(question, k, ids, sections), want, ids)
        r.trying("in the call keyword_search('monsoon closure', sections)")
        title_only = [s["id"] for s in fb.keyword_search("monsoon closure", sections)]
        if title_only != ["FM-6.5"]:
            return r.failed("keyword_search", what_is_wrong("monsoon closure", 3, title_only, sections) if "FM-6.5" in title_only else
                            "\"monsoon closure\" should find FM-6.5. Both words are in its title, \"The monsoon closure\", and "
                            "neither is in its text: compare the question with the title and the text together.",
                            ["FM-6.5"], title_only)
        r.trying("in the call keyword_search('big cat', sections), where no section shares a word with the question")
        nothing = fb.keyword_search("big cat", sections)
        if nothing != []:
            return r.failed("keyword_search", "Sections that share no word with the question must be left out: \"big cat\" "
                            "appears nowhere in the manual, so the answer is [].", [], [s["id"] for s in nothing or []])
        r.passed("keyword_search", "Your first search: the sections that share the most words with the question. Fast, "
                 "simple, and blind to meaning, as \"big cat\" shows.")
    r.task("keyword_search", check)


def test_context_prompt():
    def check():
        import fieldbook as fb
        sections = fb.load_sections()[9:11]
        q = "What do I do if I meet a tiger?"
        got = fb.build_prompt(q, sections)
        if not isinstance(got, list) or len(got) != 2 or not all(isinstance(m, dict) for m in got):
            return r.failed("context_prompt", "Return a list of two messages, each a dict: the system message and one user message.", 2,
                            len(got) if isinstance(got, list) else type(got).__name__)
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
        if not text.startswith("Manual sections:"):
            return r.failed("context_prompt", "Start the user message with \"Manual sections:\".", "Manual sections:", text[:30])
        for s in sections:
            if f"[{s['id']}] {s['title']}\n{s['text']}" not in text:
                return r.failed("context_prompt", "Write each section as \"[FM-4.2] Meeting a tiger\" on one line and its text "
                                "on the next, so the model can name the section it used.",
                                f"[{s['id']}] {s['title']}\\n{s['text'][:30]}...", repr(text[:120]))
        if not text.rstrip().endswith(f"Question: {q}"):
            return r.failed("context_prompt", "End the user message with \"Question: \" and the question.", f"Question: {q}", text[-60:])
        pieces = [p.strip() for p in re.split(r"\n[ \t]*\n", text.strip()) if p.strip()]
        want = ["Manual sections:", *(f"[{s['id']}] {s['title']}\n{s['text']}" for s in sections), f"Question: {q}"]
        if pieces != want:
            return r.failed("context_prompt", "Put one empty line between all the pieces: the line \"Manual sections:\", each section "
                            "in the order it was given, and the question. Two line breaks, \"\\n\\n\", make one empty line.",
                            f"{len(want)} pieces with an empty line between them", f"{len(pieces)} pieces: " + repr([p[:24] for p in pieces]))
        try:
            empty = fb.build_prompt(q, [])
        except Exception as e:  # noqa: BLE001
            return r.failed("context_prompt", "build_prompt must also work when the search found nothing, that is with an empty list "
                            f"of sections. It stopped with {type(e).__name__}: {e}.")
        if len(empty) != 2 or not empty[1]["content"].rstrip().endswith(f"Question: {q}"):
            return r.failed("context_prompt", "With an empty list of sections the user message still ends with \"Question: \" and the question.",
                            f"Question: {q}", repr(empty)[-80:])
        r.passed("context_prompt", "Retrieval plus generation: the model now reads the manual's sections before it answers. "
                 "That is RAG, in two functions.")
    r.task("context_prompt", check)
