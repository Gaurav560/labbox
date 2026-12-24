"""Chapter 11: run with  python agent.py  or  python agent.py "your question"
Agentic RAG: search is a tool, and the model decides whether to search, with which words, and when it has enough."""
import json
import sys
import textwrap

from openai import OpenAI

from fieldbook import Index, answer, load_corpus, two_stage

RULES = ("You are Fieldbook, the assistant for rangers of the Vanrai Hills Wildlife Sanctuary. For a question about the "
         "sanctuary, search first, and search again when something is still missing. Do not search for thanks or greetings. "
         "Answer only from what the searches found, in at most four sentences, and give the id of the chunk after each "
         "fact, like [FM-4.2]. If the searches do not find the answer, say so.")

# All that the model knows about your search: its name, what it does, and what it needs.
SEARCH = {"type": "function", "function": {
    "name": "search",
    "description": "Searches the field manual and the patrol reports, and returns the three best chunks.",
    "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}}

index = Index(load_corpus())
client = OpenAI()


def show(text):
    print(textwrap.fill(text, 110, initial_indent="  ", subsequent_indent="  "))


def search(query):
    """The two-stage search of chapter 10: its three best chunks, as one text for the model."""
    hits = two_stage(query, index, final=3)
    show(f"search: {query!r} finds {', '.join(hit['id'] for hit in hits)}")
    return "\n\n".join(f"[{hit['id']}] {hit['title']}\n{hit['text']}" for hit in hits)


def ask(question, most_calls=5):
    """Calls the model until it replies with an answer in place of a wish to search."""
    messages = [{"role": "system", "content": RULES}, {"role": "user", "content": question}]
    for call in range(1, most_calls + 1):
        reply = client.chat.completions.create(model="lab-chat", temperature=0, messages=messages, tools=[SEARCH])
        message = reply.choices[0].message
        if not message.tool_calls:
            show(f"calls to the model: {call}")
            return message.content
        messages.append(message)
        for wish in message.tool_calls:
            query = json.loads(wish.function.arguments)["query"]
            messages.append({"role": "tool", "tool_call_id": wish.id, "content": search(query)})
    return "I stopped after too many searches."


for question in sys.argv[1:] or ["What do I do if I meet the animal that CT-112 photographed?", "Thank you, that was all."]:
    print(question)
    sources = two_stage(question, index)
    print("One search, one call:")
    show("the search finds " + ", ".join(source["id"] for source in sources))
    show(answer(question, sources, client)["answer"])
    print("The model decides:")
    show(ask(question))
    print()
