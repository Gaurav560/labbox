import r
from fake_openai import Reply

NOTHING = "No rule found for that question."


def test_rules_tool(fake):
    def check():
        import rag
        from store import search
        fake.reset()
        rag.rule_store.cache_clear()
        query = "a member sells grapes"  # finds three pieces from three files, so each needs its own name in front
        got = rag.search_rules.invoke({"query": query})
        pieces = [(d.metadata["source"], d.page_content) for d, _ in search(rag.rule_store(), query)]
        if got is None:
            return r.failed("rules_tool", "search_rules gives back None: the return is missing.")
        if not isinstance(got, str):
            return r.failed("rules_tool", "search_rules gives back the search results themselves. A model reads text, so build one text from the pieces.", "a text", type(got).__name__)
        if not got.strip():
            return r.failed("rules_tool", f"search_rules gives back an empty text for {query!r}. The rule book has pieces about that.", f"{len(pieces)} pieces", repr(got))
        if got.strip() == NOTHING:
            return r.failed("rules_tool", f"search_rules says that there is no rule for {query!r}, but search finds {len(pieces)} pieces.", f"{len(pieces)} pieces", got)
        if "Document(" in got:
            return r.failed("rules_tool", "this is how Python prints the list of results, with ids and brackets. Build a text from the pieces: the name of the file and the rule.", f"[{pieces[0][0]}] {pieces[0][1][:40]}...", got[:80])
        if r.without_f(got):
            return r.failed("rules_tool", r.NO_F, f"[{pieces[0][0]}] {pieces[0][1][:40]}...", got[:80])
        missing = [text for _, text in pieces if text not in got]
        if missing:
            what = ("only one of them is in your text. (A return inside a loop ends it after the first piece.)" if len(missing) == len(pieces) - 1 else
                    "your text does not hold all of them as they are.")
            return r.failed("rules_tool", f"search finds {len(pieces)} pieces for {query!r}, and {what}", repr(missing[0][:80]), got[:200])
        for source, text in pieces:
            if f"[{source}] {text}" not in got:
                before = got[:got.index(text)][-30:]
                return r.failed("rules_tool", "in front of every piece stands the name of its file, in square brackets, then a space.", f"[{source}] {text[:40]}...", f"{before}{text[:40]}...")
        if "\n\n[" not in got:
            return r.failed("rules_tool", "put an empty line between two pieces, so that the model sees where one ends.", "...\\n\\n[storage.txt] ...", repr(got[:200]))
        nothing = rag.search_rules.invoke({"query": "the capital of France"})
        if nothing != NOTHING:
            if nothing and str(nothing).strip():
                why = "a question about the capital of France still brings rules. Use chapter 18's search: it leaves out what scores too low." if "[" in str(nothing) else "the sentence for an empty search is another one."
            else:
                why = "when search finds nothing, the model gets an empty text, and cannot know what that means. Look first whether the list is empty, and say so."
            return r.failed("rules_tool", why, NOTHING, repr(nothing)[:120])
        r.passed("rules_tool", "The model asks for rules, and gets a text with the pieces that match, each behind the name of its file.")
    r.task("rules_tool", check)


def test_rag_agent(fake):
    def check():
        import rag
        fake.reset()
        rag.rule_store.cache_clear()
        agent = rag.rag_agent()
        if agent is None:
            return r.failed("rag_agent", "rag_agent() gives back None. Build the agent with create_agent, and do not forget return.")
        fake.script = lambda b: Reply("Hello.")  # no tool call: this task does not wait for the other one
        agent.invoke({"messages": [{"role": "user", "content": "Can I store 80 crates of onions?"}]})
        first = fake.chat_requests[0]
        names = sorted(fake.tool_names(first))
        if "search_rules" not in names:
            return r.failed("rag_agent", "Navin cannot look into the rule book: search_rules is not among its tools.", "['mandi_price', 'search_rules', 'storage_cost']", names)
        if names != ["mandi_price", "search_rules", "storage_cost"]:
            return r.failed("rag_agent", "Navin still needs both tools of the co-op beside the new one, for rates and charges.", "['mandi_price', 'search_rules', 'storage_cost']", names)
        if first.get("model") != "ai-chat":
            return r.failed("rag_agent", "the request asks for a model the lab does not have. The name is openai:ai-chat.", "ai-chat", first.get("model"))
        if not any(rag.SYSTEM in text for text in fake.texts(first, "system")):
            return r.failed("rag_agent", "Navin does not get its instructions. Give SYSTEM to the agent as its system prompt: it says to search first, and to name the file.",
                            rag.SYSTEM[:60] + "...", (fake.texts(first, "system") or ["no system message"])[0][:60])
        r.passed("rag_agent", "The rule book is one of Navin's tools now: the model decides when to look, and answers from what it found.")
    r.task("rag_agent", check)
