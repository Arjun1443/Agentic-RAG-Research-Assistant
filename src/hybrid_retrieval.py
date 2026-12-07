"""Hybrid dense + BM25 retrieval with Reciprocal Rank Fusion."""
import math
import os
import re
from collections import Counter

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")
_RRF_K = 60


def _tokens(text):
    return [token.lower() for token in _TOKEN_RE.findall(text or "")]


def _bm25_scores(query, documents, k1=1.5, b=0.75):
    tokenized = [_tokens(doc.get("text", "")) for doc in documents]
    if not tokenized:
        return []
    terms = set(_tokens(query))
    lengths = [len(tokens) for tokens in tokenized]
    avg_len = sum(lengths) / max(1, len(lengths))
    frequencies = [Counter(tokens) for tokens in tokenized]
    scores = [0.0] * len(documents)
    n_docs = len(documents)
    for term in terms:
        df = sum(term in freq for freq in frequencies)
        if not df:
            continue
        idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
        for index, freq in enumerate(frequencies):
            tf = freq.get(term, 0)
            if tf:
                norm = tf + k1 * (1 - b + b * lengths[index] / max(avg_len, 1))
                scores[index] += idf * tf * (k1 + 1) / norm
    return scores


def _format_chroma_query(payload):
    ids = (payload.get("ids") or [[]])[0]
    docs = (payload.get("documents") or [[]])[0]
    metas = (payload.get("metadatas") or [[]])[0]
    distances = (payload.get("distances") or [[]])[0]
    output = []
    for i, (chunk_id, text, metadata) in enumerate(zip(ids, docs, metas)):
        item = dict(metadata or {})
        item.update({"id": chunk_id, "text": text or ""})
        if i < len(distances):
            item["distance"] = distances[i]
        output.append(item)
    return output


def hybrid_search(collection, query, top_k=5, source=None):
    """Search dense and sparse indexes independently, then fuse their ranks."""
    top_k = max(1, int(top_k))
    count = collection.count()
    if not count:
        return []
    where = {"source": source} if source else None
    candidate_k = min(count, max(top_k * 8, 40))
    query_args = {
        "query_texts": [query], "n_results": candidate_k,
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        query_args["where"] = where
    dense = _format_chroma_query(collection.query(**query_args))

    get_args = {"include": ["documents", "metadatas"]}
    if where:
        get_args["where"] = where
    corpus = collection.get(**get_args)
    sparse = []
    for chunk_id, text, metadata in zip(
        corpus.get("ids") or [], corpus.get("documents") or [], corpus.get("metadatas") or []
    ):
        item = dict(metadata or {})
        item.update({"id": chunk_id, "text": text or ""})
        sparse.append(item)
    if not sparse:
        return []

    sparse_scores = _bm25_scores(query, sparse)
    sparse_ranked = [item for _, item in sorted(
        zip(sparse_scores, sparse), key=lambda pair: pair[0], reverse=True
    )]
    fused = {}
    for ranking in (dense, sparse_ranked):
        for rank, item in enumerate(ranking, 1):
            key = str(item.get("id"))
            fused.setdefault(key, dict(item))
            fused[key]["_rrf"] = fused[key].get("_rrf", 0.0) + 1.0 / (_RRF_K + rank)
            if ranking is dense:
                fused[key]["dense_rank"] = rank
            else:
                fused[key]["bm25_rank"] = rank
    ranked = sorted(fused.values(), key=lambda item: item.get("_rrf", 0), reverse=True)

    # Optional cross-encoder reranking; disabled unless explicitly configured.
    reranker_name = os.getenv("RAG_RERANKER_MODEL", "").strip()
    if reranker_name and ranked:
        try:
            from sentence_transformers import CrossEncoder
            model = CrossEncoder(reranker_name)
            candidates = ranked[:candidate_k]
            scores = model.predict([(query, item.get("text", "")) for item in candidates])
            ranked = [item for _, item in sorted(
                zip(scores, candidates), key=lambda pair: float(pair[0]), reverse=True
            )] + ranked[candidate_k:]
        except Exception:
            pass

    return [{
        "id": item.get("id"), "text": item.get("text", ""),
        "source": item.get("source", "Unknown"), "page": item.get("page", "Unknown"),
        "retrieval_score": round(float(item.get("_rrf", 0.0)), 8),
        "dense_rank": item.get("dense_rank"), "bm25_rank": item.get("bm25_rank"),
        "section": item.get("section", ""), "chunk_index": item.get("chunk_index"),
    } for item in ranked[:top_k]]
