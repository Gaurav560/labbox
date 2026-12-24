"""Chapter 19's short question once more, with plain and with titled chunks. Run with  python short_question.py"""
from pathlib import Path

from langchain.agents import create_agent
from langchain.tools import tool

from loader import load_rules, split
from quality import titled_chunks
from store import build_store, search

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Answer in at most three short sentences, in simple words. Always call search_rules first, answer only from what it returns, and name the rule file in brackets, like [storage.txt]."
QUESTION = "Can I store 80 crates of onions?"


def ask(chunks) -> str:
    """Navin with these chunks as the rule book: prints what the search finds, then the answer."""
    store = build_store(chunks)
    for place, (document, score) in enumerate(store.similarity_search_with_score(QUESTION, k=4), start=1):
        rule = "   <- the manager's approval" if "manager's approval" in document.page_content else ""
        print(f"  {place}. {score:.3f} {document.page_content[:45]!r}{rule}")

    @tool
    def search_rules(query: str) -> str:
        """Search the co-op's rule book and return the matching rules. query: the member's whole question, in full."""
        return "\n\n".join(f"[{d.metadata['source']}] {d.page_content}" for d, _ in search(store, query)) or "No rule found."

    agent = create_agent("openai:ai-chat", tools=[search_rules], system_prompt=SYSTEM)
    return agent.invoke({"messages": [{"role": "user", "content": QUESTION}]})["messages"][-1].content


docs = load_rules(Path("rules"))
titles = {d.metadata["source"]: d.page_content.splitlines()[0] for d in docs}
print(QUESTION)
print("plain chunks, the best four (search gives the first three to the model):")
print("  Navin:", ask(split(docs)))
print("titled chunks, the best four:")
print("  Navin:", ask(titled_chunks(split(docs), titles)))
