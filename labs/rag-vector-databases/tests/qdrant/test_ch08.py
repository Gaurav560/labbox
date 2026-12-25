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
        try:
            client = fb.make_store(chunks, vectors)
        except ValueError as e:
            if "UUID" in str(e):
                return r.failed("make_store", f"Qdrant refused a point: {e}. A point's id is a whole number (or a UUID): use the chunk's position in the list. Its text id stays in the payload.")
            if "dimension" in str(e):
                return r.failed("make_store", f"Qdrant refused the vectors: {e}. This check sends vectors of 16 numbers. Take the size of the collection from the matrix, not from a number you type.")
            raise
        if not isinstance(client, QdrantClient):
            return r.failed("make_store", "Return the client, so that the caller can search in it.", "QdrantClient", type(client).__name__)
        if not client.collection_exists(fb.COLLECTION):
            return r.failed("make_store", f"Create the collection named COLLECTION ({fb.COLLECTION!r}).")
        params = client.get_collection(fb.COLLECTION).config.params.vectors
        if params.size != 16:
            return r.failed("make_store", "The collection's vector size is vectors.shape[1] (here 16), not a fixed 384.", 16, params.size)
        if params.distance != models.Distance.COSINE:
            return r.failed("make_store", "Compare vectors by cosine distance (models.Distance.COSINE).", "Cosine", params.distance)
        count = client.count(fb.COLLECTION).count
        if count != len(chunks):
            return r.failed("make_store", "One point per chunk.", len(chunks), count)
        point = client.retrieve(fb.COLLECTION, ids=[7], with_payload=True, with_vectors=True)
        if not point or point[0].payload != chunks[7]:
            return r.failed("make_store", "Point 7 should carry chunks[7] as its payload, with all its keys: the id is the position in the list, counted from 0.",
                            chunks[7]["id"] + ", keys " + ", ".join(chunks[7]), (str(point[0].payload.get("id")) + ", keys " + ", ".join(point[0].payload)) if point and point[0].payload else "no payload")
        if abs(float(np.dot(np.asarray(point[0].vector), vectors[7])) - 1) > 1e-3:
            return r.failed("make_store", "Point 7 should carry row 7 of the matrix as its vector.")
        r.passed("make_store", "A collection of points: id, vector and payload, the same three things in every vector database.")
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

        def watched(*args, **kwargs):
            answer = plain(*args, **kwargs)
            fetched.extend(point.id for point in answer.points)
            return answer
        client.query_points = watched

        def ref(k, kind=None, zone=None):
            ok = [i for i, c in enumerate(chunks) if (kind is None or c["kind"] == kind) and (zone is None or c["zone"] == zone)]
            return [chunks[i]["id"] for i in sorted(ok, key=lambda i: -scores[i])[:k]]

        for options in ({}, {"kind": "report"}, {"zone": "buffer"}, {"kind": "report", "zone": "core"}):
            call = "filtered_search(client, q, k=4" + "".join(f", {key}={value!r}" for key, value in options.items()) + ")"
            r.trying(f"in the call {call}")
            fetched.clear()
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
                if options and ids == [i for i in nearest if i in ref(len(chunks), **options)]:
                    return r.failed("filtered_search", f"{call} took the 4 nearest chunks of all and dropped the wrong ones afterwards, so {len(ids)} came back and not 4. Give the filter to "
                                    "query_points itself (query_filter=...): then it returns the 4 nearest that match.", want, ids)
                if options and ids == nearest:
                    return r.failed("filtered_search", f"{call} returned the 4 nearest of all chunks: the filter had no effect.", want, ids)
                if len(ids) > 4 and ids[:4] == want:
                    return r.failed("filtered_search", f"{call} returned {len(ids)} chunks. Pass k on to the query as its limit (without one, Qdrant takes 10).", want, ids)
                if len(options) == 2 and ids in (ref(4, kind=options["kind"]), ref(4, zone=options["zone"])):
                    return r.failed("filtered_search", f"In {call} it was enough that one of the two values fits. When both are given, both must hold: put both conditions in the list under must.", want, ids)
                return r.failed("filtered_search", f"{call} must return the 4 nearest chunks whose payload has every given value (both conditions under must).", want, ids)
            wrong = [i for i in fetched if any(chunks[i][key] != value for key, value in options.items())]
            if wrong:
                return r.failed("filtered_search", f"{call} gave the right chunks, but the query had no filter for them: Qdrant sent {len(fetched)} points, and your code threw the wrong ones "
                                "away. With a million points that is a million payloads for 4 results. Give the filter to query_points itself (query_filter=...).",
                                "4 points from Qdrant, all of them matching", f"{len(fetched)} points, {len(wrong)} of them not matching")
            by_id = {c["id"]: i for i, c in enumerate(chunks)}
            for h in got:
                if "score" not in h or abs(h["score"] - float(scores[by_id[h["id"]]])) > 1e-3:
                    return r.failed("filtered_search", "Every result needs its own score under the key \"score\".", round(float(scores[by_id[h["id"]]]), 3), h.get("score", "no key \"score\""))
                if any(h.get(key) != value for key, value in chunks[by_id[h["id"]]].items()):
                    return r.failed("filtered_search", "Every result must keep all the keys of the chunk (id, title, text, kind, zone and so on), with \"score\" added.",
                                    ", ".join(chunks[by_id[h["id"]]]) + ", score", ", ".join(h))
        r.passed("filtered_search", "Search by meaning, but only among the chunks that match: payload filters are what make a vector database more than a matrix.")
    r.task("filtered_search", check)
