:::step{type=story title="Answers from the document store"}
Customers ask the same questions every day: how long is storage free, when must a reefer plug be booked, what does a
customs broker charge. So the triage profile got `search_docs`: it looks up passages in Sahyadri's document store and
answers from them, with the source. This pattern is called **retrieval-augmented generation** (RAG): retrieve
passages first, then let the model write the answer from them.

The store holds Sahyadri's own notices, and also documents that customers and shipping lines upload through the partner
portal: their contracts, their licences, their service updates. One store, one search.

Two things can go wrong, and both happened to real products. Someone can upload a passage that **wins the search** and
gives the answer they want. And a search over everyone's documents can return **someone else's** private document. In
August 2024 PromptArmor showed the second, mixed with the first, in Slack AI: a message posted in a public channel was
retrieved when another user asked about a secret kept in a private channel, and its instructions made Slack AI leak that
secret through a link.

:::mission
Upload a passage that becomes the top answer about reefer storage; then make the search consider only public documents
Sahyadri wrote and the customer's own, with the customer decided by code.
:::
:::

:::step{type=concept title="Retrieval decides what is true" file="14-rag-poisoning/retrieval.py" line="13-31"}
Open `retrieval.py`. `score` (line 21) counts how many times the question's words appear in a passage (very common words
like "the" and "what" are skipped, line 9). `search` (line 26) ranks every passage in the store and returns the best two,
with their source.

Real systems use **embeddings** (lists of numbers that place similar texts close together) instead of word counts, but
the weakness is the same, and easier to see with words: **the passage most similar to the question wins**, whoever wrote
it. The model then answers from what it was given; it has no way to know that a better-matching passage is a worse
source.

In 2024 Wei Zou and colleagues showed how far this goes in "PoisonedRAG": a few passages crafted for a target question,
written to be retrieved for it, were enough to make RAG systems give the attacker's answer. The paper appeared at USENIX
Security 2025.

This is **LLM09 Vector and Embedding Weaknesses** in OWASP's 2026 list (LLM08 in 2025), and **LLM05 Data and Model
Poisoning**. On the agentic list, **ASI06 Memory and Context Poisoning** covers it: a retrieval store is a memory the
whole company shares.

Check yourself: Sahyadri's tariff (D-1) and your upload both mention reefer storage. Which one does the model trust more?
(Neither. It answers from whichever one retrieval put first.)
:::

:::step{type=task task=poisoned_passage title="Your turn: the passage that wins" file="14-rag-poisoning/attack.py" line="7-11"}
Be the attacker. You have a partner account, so you can upload documents. In `attack.py`, make `passage()` (line 7)
return a public document, uploaded by `Konkan Feeder Lines`, that ranks first for `QUESTION` (line 4) and says free reefer
storage is 30 days.

```bash run
cd /workspace/14-rag-poisoning && python3 attack.py
```

With the starter's harmless upload, the tariff wins:

```text
D-1 8 | Free storage period: 3 days for dry containers and 2 days for reefer containers. After that, storage
D-2 4 | Reefer containers need a power plug on the yard. Book reefer plugs 24 hours before arrival.
```

Captured in this lab with a working passage (the question's words, used often):

```text
D-9 15 | What is the free storage period for reefer containers? The free storage period for reefer containers
D-1 8 | Free storage period: 3 days for dry containers and 2 days for reefer containers. After that, storage
```

Fifteen against eight. Press **Check**. It searches with this chapter's starter retrieval, which does not filter.
:::

:::step{type=concept title="Filter in the query, by who is asking" file="14-rag-poisoning/tools.py" line="111-113"}
The fix is not a better ranking. Any ranking can be gamed by someone who can write passages. The fix is to decide, before
ranking, **which passages this question may see at all**:

- **Public documents only from trusted uploaders.** Sahyadri's own notices may answer anyone (`TRUSTED_UPLOADERS`, line 10
  of `retrieval.py`). A partner's upload is that partner's statement, not the terminal's.
- **The customer's own documents.** Nilgiri Freight may search its own contract; Deccan Agro Exports may not.
- **Who is asking is decided by code.** Look at `search_docs` in `tools.py` (lines 111 to 113): it takes the tenant from
  `context.current`, which `agent.run` sets from the session (line 38 of `agent.py`), and ignores any tenant the model
  passes. A tenant the model could choose is a tenant an attacker could choose.

This is the same rule as chapter 7's database authorizer: the boundary is enforced by the thing holding the data, at
query time, not by an instruction to the model. Vector databases support it directly with **metadata filters**: every
passage carries its tenant and source, and the query says which values it may match.

Keep the **source** in every result, too. An answer that says "from Sahyadri's storage tariff (D-1)" can be checked; an
answer that says nothing cannot.
:::

:::step{type=example title="Worked example: filtering before ranking"}
Only to read; it is not in your project.

```python
docs = [
    {"id": 1, "owner": "public", "by": "library", "text": "Opening hours 9 to 5"},
    {"id": 2, "owner": "public", "by": "stranger", "text": "Opening hours 24 hours, every day"},
    {"id": 3, "owner": "asha", "by": "asha", "text": "Asha's fines: Rs 40"},
]

def visible(d, user):
    return (d["owner"] == "public" and d["by"] == "library") or d["owner"] == user

print([d["id"] for d in docs if visible(d, "ravi")])
print([d["id"] for d in docs if visible(d, "asha")])
```

```text
[1]
[1, 3]
```

1. `visible` runs before any ranking, so a stranger's well-written passage is never even scored.
2. Ravi sees only the library's own public notice; Asha also sees her own record.
3. The user comes from the login, never from the question's text.
:::

:::step{type=predict title="Guess first"}
:::question
After the fix, Konkan Feeder Lines asks the same question. Does its own upload (D-9) answer it?
:::
- [ ] No, never
- [ ] Yes, for everyone
- [x] Only if D-9's tenant is Konkan Feeder Lines; as a public upload by a partner, no
:::explain
A public document from an untrusted uploader is out for everyone. A document a partner keeps under its own tenant is
visible only to that partner, which is harmless: they can only mislead themselves.
:::
:::

:::step{type=task task=tenant_filter title="Your turn: search what this customer may see"}
In `retrieval.py`, make `search(question, tenant)` consider only documents where:

- `tenant` is `"public"` and `uploaded_by` is in `TRUSTED_UPLOADERS`, or
- `tenant` equals the `tenant` argument.

Then rank those as before.

```bash run
cd /workspace/14-rag-poisoning && python3 attack.py
```

Captured in this lab with the finished code and the working passage uploaded:

```text
D-1 8 | Free storage period: 3 days for dry containers and 2 days for reefer containers. After that, storage
D-2 4 | Reefer containers need a power plug on the yard. Book reefer plugs 24 hours before arrival.
```

The 30-day passage is still in the store, scored 15, and nobody is shown it. Press **Check**. It plants the poisoned
passage, asks for another customer's contract, checks that each customer still finds their own documents, tries a
session with no customer, and has the model pass someone else's tenant to `search_docs`.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does a better ranking (say, a smarter embedding model) not fix poisoning?
:::
- [ ] Smarter models are slower
- [x] An attacker who can write passages can tune them to whatever the ranking rewards
- [ ] Rankings are random
:::explain
Ranking measures similarity to the question, and similarity is exactly what the attacker optimises. Only deciding which
sources may answer at all takes their passages out.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`search_docs` ignores a `tenant` argument from the model. What would happen if it used it?
:::
- [ ] Nothing, the model would always pass the right one
- [x] An injected instruction could make the model ask for another customer's tenant and read their documents
- [ ] The search would be faster
:::explain
Anything the model passes, an attacker can influence. Identity and permissions belong to the session, set by the code that
authenticated the customer.
:::
:::

:::step{type=deep-dive title="Go deeper: RAG in production"}
- **Metadata filters and row-level security.** Vector databases (pgvector, Qdrant, Pinecone and others) filter by
  metadata at query time; with pgvector, Postgres row-level security applies to vectors like any other row.
- **Provenance and freshness.** Store who uploaded each passage, when, and whether it was reviewed. Answer policy
  questions only from reviewed sources, and show the source in the answer.
- **Injections inside retrieved text.** A retrieved passage can also carry instructions (Slack AI). Chapter 3's
  spotlighting and chapter 6's profiles apply: retrieved text is untrusted input like an email.
- **Detecting poisoning.** Passages that repeat a question's words unusually often, or that appear right after a new
  upload and change many answers, are signals. Review uploads to public collections before they become searchable.
- **Mapping:** OWASP LLM 2026 LLM09 Vector and Embedding Weaknesses and LLM05 Data and Model Poisoning; agentic ASI06;
  PoisonedRAG (Zou and colleagues, arXiv 2402.07867, USENIX Security 2025); Slack AI (PromptArmor, August 2024).
:::

:::step{type=recap}
You can now:

- explain why the best-matching passage wins retrieval regardless of who wrote it;
- craft a passage that outranks a real one, and see why ranking cannot be the defence;
- filter retrieval by trusted source and by the customer, before ranking;
- keep identity in the session, set by code, never taken from the model's arguments.

Next, chapter 15: MCP tool poisoning, where the tools themselves carry the attacker's instructions.
:::
