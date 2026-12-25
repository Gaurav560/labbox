import copy

import r


def corpus():
    import numpy as np
    import fieldbook as fb
    chunks = fb.load_corpus()
    vectors = fb.normalize(np.random.default_rng(0).standard_normal((len(chunks), 16)).astype(np.float32))
    return fb, chunks, vectors


def test_make_store():
    def check():
        import numpy as np
        from qdrant_client import QdrantClient, models
        fb, chunks, vectors = corpus()
        before = copy.deepcopy(chunks)          # a function that writes something into the chunks must not make it look right
        try:
            client = fb.make_store(chunks, vectors)
        except ValueError as e:
            if "UUID" in str(e):
                return r.failed("make_store", f"Qdrant refused a point: {e}. A point's id is a whole number (or a UUID): use the chunk's position in the list. Its text id stays in the payload.")
            if "dimension" in str(e) and f"expected dim: {len(chunks)}," in str(e):
                return r.failed("make_store", f"The collection was made for vectors of {len(chunks)} numbers. That is how many rows the matrix has: vectors.shape is (rows, numbers in a row), so the size is "
                                "the second number.", 16, len(chunks))
            if "dimension" in str(e):
                return r.failed("make_store", f"Qdrant refused the vectors: {e}. This check sends vectors of 16 numbers. Take the size of the collection from the matrix, not from a number you type.")
            raise
        if not isinstance(client, QdrantClient):
            return r.failed("make_store", "Return the client, so that the caller can search in it.", "QdrantClient", type(client).__name__)
        if getattr(getattr(client, "_client", None), "persistent", False):
            return r.failed("make_store", "This client keeps its collection in a folder. Here it belongs in memory, QdrantClient(\":memory:\"): store.py makes a new one at every start, and a folder that is there "
                            "already would stop it. The folder comes later in the chapter.", ":memory:", client._client.location)
        if not client.collection_exists(fb.COLLECTION):
            return r.failed("make_store", f"Create the collection named COLLECTION ({fb.COLLECTION!r}).")
        params = client.get_collection(fb.COLLECTION).config.params.vectors
        if isinstance(params, dict):
            return r.failed("make_store", f"This collection gives its vectors a name ({', '.join(params)}), and then every search has to say it, too. Give create_collection the VectorParams itself, without a dict "
                            "around it.", "vectors_config=models.VectorParams(...)", "a dict of VectorParams")
        if params.size != 16:
            return r.failed("make_store", "The collection's vector size is vectors.shape[1] (here 16), not a fixed 384." if params.size == 384 else
                            f"The collection holds vectors of {params.size} numbers, and a row of vectors has 16. Store the rows as they come in.", 16, params.size)
        if params.distance != models.Distance.COSINE:
            return r.failed("make_store", "Compare vectors by cosine distance (models.Distance.COSINE).", "Cosine", params.distance)
        count = client.count(fb.COLLECTION).count
        if count != len(chunks):
            return r.failed("make_store", {0: "The collection is there, and it is empty. The points have to be stored in it: client.upsert(...).",
                                           1: "Only one point was stored. Is there a return, or the list of the points, inside the loop?"}.get(count, "One point for every chunk."), len(chunks), count)
        point = client.retrieve(fb.COLLECTION, ids=[7], with_payload=True, with_vectors=True)
        if not point:
            there = [p.id for p in client.scroll(fb.COLLECTION, limit=3)[0]]
            return r.failed("make_store", "There is no point with the id 7. The id of a point is the chunk's position in the list, counted from 0.", "ids 0, 1, 2 and so on", "ids like " + ", ".join(map(str, there)))
        payload = point[0].payload or {}
        more = [key for key in payload if key not in before[7]]          # they do no harm, but a key that is changed or gone does
        if any(key not in payload or payload[key] != value for key, value in before[7].items()):
            why = ("Point 7 carries nothing: the chunk goes into payload=..." if not payload else
                   "Point 7 carries the chunk before it. The first chunk has the position 0." if payload == before[6] else
                   "Point 7 carries chunks[7] with something changed. The payload is the chunk as it came in: whatever is written into the chunk, stands in the payload, too." if payload == chunks[7] else
                   "Point 7 should carry chunks[7] itself as its payload, with all its keys.")
            return r.failed("make_store", why, before[7]["id"] + ", keys " + ", ".join(before[7]), (str(payload.get("id")) + ", keys " + ", ".join(payload)) if payload else "no payload")
        carried = vectors @ np.asarray(point[0].vector)
        if abs(float(carried[7]) - 1) > 1e-3:
            return r.failed("make_store", "Point 7 should carry row 7 of the matrix as its vector.", "row 7", f"row {int(carried.argmax())}" if carried.max() > 0.999 else "another vector")
        r.passed("make_store", "A collection of points: id, vector and payload, the same three things in every vector database."
                 + (f" One thing to tidy up: your payload also holds {' and '.join(map(str, more))}, which the chunk does not have. Every search sends the whole payload back, so keep it small."
                    if more else ""))
    r.task("make_store", check)


def test_filtered_search():
    def check():
        import numpy as np
        from qdrant_client import QdrantClient, models
        fb, chunks, vectors = corpus()
        client = QdrantClient(":memory:")
        client.create_collection(fb.COLLECTION, vectors_config=models.VectorParams(size=16, distance=models.Distance.COSINE))
        client.upsert(fb.COLLECTION, points=[models.PointStruct(id=i, vector=v.tolist(), payload=c) for i, (c, v) in enumerate(zip(chunks, vectors))])
        q = vectors[3]
        scores = vectors @ q
        fetched, plain = [], client.query_points          # which points Qdrant sent back to the function: the filter must work inside the query
        read, scroll, retrieve = [], client.scroll, client.retrieve          # points that were read without a search

        def watched(*args, **kwargs):
            answer = plain(*args, **kwargs)
            fetched.extend(point.id for point in answer.points)
            return answer
        client.query_points = watched
        client.scroll = lambda *args, **kwargs: (page := scroll(*args, **kwargs)) and (read.extend(page[0]) or page)
        client.retrieve = lambda *args, **kwargs: (some := retrieve(*args, **kwargs)) and (read.extend(some) or some)

        def ref(k, kind=None, zone=None):
            ok = [i for i, c in enumerate(chunks) if (kind is None or c["kind"] == kind) and (zone is None or c["zone"] == zone)]
            return [chunks[i]["id"] for i in sorted(ok, key=lambda i: -scores[i])[:k]]

        too_many = False
        for options in ({}, {"kind": "report"}, {"zone": "buffer"}, {"kind": "report", "zone": "core"}):
            call = "filtered_search(client, q, k=4" + "".join(f", {key}={value!r}" for key, value in options.items()) + ")"
            r.trying(f"in the call {call}")
            fetched.clear()
            read.clear()
            try:
                got = fb.filtered_search(client, q, k=4, **options)
            except AttributeError as e:
                if "tuple" in str(e) or "QueryResponse" in str(e):
                    return r.failed("filtered_search", f"{call} stopped with AttributeError: {e}. query_points returns one answer object, and the results are inside it, in .points.")
                raise
            except ValueError as e:                  # pydantic's ValidationError is a ValueError
                if "MatchValue" in str(e):
                    return r.failed("filtered_search", f"{call} stopped with a {type(e).__name__}: a condition was made with the value None. Make a condition only for kind or zone when it was given.")
                raise
            if not isinstance(got, list) or (got and not isinstance(got[0], dict)):
                return r.failed("filtered_search", "Return a list of dicts: each hit's payload with \"score\" added.", "a list of dicts",
                                f"a list of {type(got[0]).__name__}" if isinstance(got, list) else type(got).__name__)
            ids, want = [h.get("id") for h in got], ref(4, **options)
            if ids != want:
                nearest = ref(4)
                if got and "id" not in got[0]:
                    return r.failed("filtered_search", "The results have no key \"id\". Each one is the chunk itself, a copy of the payload, with \"score\" beside the chunk's own keys.",
                                    ", ".join(chunks[0]) + ", score", ", ".join(map(str, got[0])))
                if any(isinstance(i, int) for i in ids):
                    return r.failed("filtered_search", "The key \"id\" holds the number of the point. The chunk has an id of its own, like FM-4.2: it is in the payload, so leave it as it is.", want, ids)
                if len(ids) > 1 and len(set(ids)) == 1:
                    return r.failed("filtered_search", f"{call} returned the same chunk {len(ids)} times. A list holds the dict itself and no copy of it, so one dict that is filled again for every hit ends up as "
                                    "the last one everywhere. Make a new dict for each hit.", want, ids)
                if sorted(ids) == sorted(want):
                    return r.failed("filtered_search", f"{call} returned the right chunks, but not best first. Qdrant sends them in that order already: keep it.", want, ids)
                if len(ids) == 1 and ids == want[:1]:
                    return r.failed("filtered_search", f"{call} returned one chunk only. Does the return stand inside the loop?", want, ids)
                if options and not ids:
                    return r.failed("filtered_search", f"{call} returned nothing, so no point met the conditions. A condition names a key of the payload, kind or zone, and the value that this key must have. With "
                                    "zone=..., the key is \"zone\".", want, ids)
                if options and ids == [i for i in nearest if i in ref(len(chunks), **options)]:
                    return r.failed("filtered_search", f"{call} took the 4 nearest chunks of all and dropped the wrong ones afterwards, so {len(ids)} came back and not 4. Give the filter to "
                                    "query_points itself (query_filter=...): then it returns the 4 nearest that match.", want, ids)
                if options and ids == nearest:
                    return r.failed("filtered_search", f"{call} returned the 4 nearest of all chunks: the filter had no effect.", want, ids)
                if len(ids) > 4 and ids[:4] == want:
                    return r.failed("filtered_search", f"{call} returned {len(ids)} chunks. Pass k on to the query as its limit (without one, Qdrant takes 10).", want, ids)
                if len(options) == 2 and ids in (ref(4, kind=options["kind"]), ref(4, zone=options["zone"])):
                    return r.failed("filtered_search", f"In {call} it was enough that one of the two values fits. When both are given, both must hold: put both conditions in the list under must.", want, ids)
                if options and not set(ids) & set(ref(len(chunks), **options)):
                    return r.failed("filtered_search", f"{call} returned only chunks that do not match. Conditions that must hold stand under must.", want, ids)
                return r.failed("filtered_search", f"{call} must return the 4 nearest chunks" + (" whose payload has every given value (both conditions under must)." if options else "."), want, ids)
            if len(read) > len(got):          # reading the payloads of the 4 that a search found is fine
                return r.failed("filtered_search", f"{call} gave the right chunks, but no search found them: your function read {len(read)} points and compared them itself. With a million points that is a million "
                                "vectors to send for 4 results. Ask query_points for the nearest ones, with the filter in the query.", "query_points(..., limit=k, query_filter=...)", f"{len(read)} points read")
            wrong = [i for i in fetched if any(chunks[i][key] != value for key, value in options.items())]
            if wrong:
                return r.failed("filtered_search", f"{call} gave the right chunks, but the query had no filter for them: Qdrant sent {len(fetched)} points, and your code threw the wrong ones "
                                "away. With a million points that is a million payloads for 4 results. Give the filter to query_points itself (query_filter=...).",
                                "4 points from Qdrant, all of them matching", f"{len(fetched)} points, {len(wrong)} of them not matching")
            too_many |= len(fetched) > 4
            by_id = {c["id"]: i for i, c in enumerate(chunks)}
            for h in got:
                own = float(scores[by_id[h["id"]]])
                if "score" not in h or abs(h["score"] - own) > 1e-3:
                    return r.failed("filtered_search", "This is 1 minus the score. Give back Qdrant's own hit.score: higher means more alike." if "score" in h and abs(h["score"] - 1 + own) < 1e-3 else
                                    "The score is rounded. Leave it as Qdrant gives it: whoever prints it can round it." if "score" in h and abs(h["score"] - own) <= 0.051 else
                                    "Every result needs its own score under the key \"score\".", round(own, 4), h.get("score", "no key \"score\""))
                if any(h.get(key) != value for key, value in chunks[by_id[h["id"]]].items()):
                    return r.failed("filtered_search", "Every result must keep all the keys of the chunk (id, title, text, kind, zone and so on), with \"score\" added.",
                                    ", ".join(chunks[by_id[h["id"]]]) + ", score", ", ".join(h))
        r.passed("filtered_search", "Search by meaning, but only among the chunks that match: payload filters are what make a vector database more than a matrix."
                 + (" One thing to save time: your query asks for more points than k, and the rest is thrown away. limit=k sends only what you need." if too_many else ""))
    r.task("filtered_search", check)
