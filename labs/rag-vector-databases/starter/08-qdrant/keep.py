"""Chapter 8: run with  python keep.py  or  python keep.py new-manual.md
Keeps the collection on disk, and embeds only the chunks that are new or changed."""
import hashlib
import json
import sys
import time
import uuid

from qdrant_client import QdrantClient, models

from fieldbook import COLLECTION, chunk_text, embed, filtered_search, load_corpus, model, normalize


def point_id(chunk):
    """The same UUID for the same chunk in every run, made from its text id."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "fieldbook/" + chunk["id"]))


def fingerprint(chunk):
    """64 characters made from the whole chunk. They stay the same as long as the chunk does."""
    return hashlib.sha256(json.dumps(chunk, sort_keys=True).encode()).hexdigest()


def bring_up_to_date(client, chunks):
    """Makes the collection hold exactly these chunks. Returns how many it stored and how many it deleted."""
    if not client.collection_exists(COLLECTION):
        client.create_collection(COLLECTION, vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE))
    points, _ = client.scroll(COLLECTION, limit=100_000, with_payload=["fingerprint"])
    on_disk = {point.id: point.payload["fingerprint"] for point in points}
    new = [chunk for chunk in chunks if on_disk.get(point_id(chunk)) != fingerprint(chunk)]
    gone = list(set(on_disk) - {point_id(chunk) for chunk in chunks})
    if new:
        vectors = normalize(embed([chunk_text(chunk) for chunk in new]))
        client.upsert(COLLECTION, points=[
            models.PointStruct(id=point_id(chunk), vector=vector.tolist(), payload=dict(chunk, fingerprint=fingerprint(chunk)))
            for chunk, vector in zip(new, vectors)])
    if gone:
        client.delete(COLLECTION, points_selector=models.PointIdsList(points=gone))
    return len(new), len(gone)


client = QdrantClient(path="qdrant_data")
chunks = load_corpus(sys.argv[1] if sys.argv[1:] else "data/manual.md")
model()                                          # load the embedding model first, so that its time does not count
start = time.perf_counter()
stored, deleted = bring_up_to_date(client, chunks)
print(f"embedded and stored: {stored}, deleted: {deleted}, time: {time.perf_counter() - start:.2f} seconds")
print("points in the collection:", client.count(COLLECTION).count)
for question in ("How often do we change the camera trap batteries?", "Can I fly a drone over the forest?"):
    best = filtered_search(client, normalize(embed([question])[0]), k=1)[0]
    print(f"{question}\n  {best['score']:.3f}  [{best['id']}] {best['text'][:80]}...")
client.close()
