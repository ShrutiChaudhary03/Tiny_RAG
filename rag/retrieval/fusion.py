from collections import defaultdict


def weighted_rrf(qdrant_res, es_res, weights, k=60, limit=10):
    scores = defaultdict(float)
    content = {}
    meta = {}

    wq = weights.get("qdrant", 0.5)
    for rank, point in enumerate(qdrant_res):
        did = point.id
        scores[did] += wq * (1 / (rank + k))
        content[did] = point.payload.get("text", "")
        meta[did] = point.payload

    wes = weights.get("es", 0.5)
    for rank, hit in enumerate(es_res["hits"]["hits"]):
        did = hit["_id"]
        scores[did] += wes * (1 / (rank + k))
        if did not in content:
            content[did] = hit["_source"].get("text", "")
            meta[did] = hit["_source"]

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    return ranked[:limit], content, meta
