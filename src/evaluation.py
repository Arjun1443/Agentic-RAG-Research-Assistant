"""RAG evaluation helpers; labelled retrieval metrics require human ground truth."""
import math


def _retrieval_metrics(retrieved_ids, relevant_ids):
    relevant = {str(value) for value in relevant_ids}
    ranked = [str(value) for value in retrieved_ids]
    if not relevant:
        return {"status": "not_evaluated", "reason": "No relevant_chunk_ids labels supplied."}
    hits = [value for value in ranked if value in relevant]
    rr = next((1.0 / rank for rank, value in enumerate(ranked, 1) if value in relevant), 0.0)
    dcg = sum(1.0 / math.log2(rank + 1) for rank, value in enumerate(ranked, 1) if value in relevant)
    ideal = min(len(relevant), len(ranked))
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal + 1))
    return {
        "status": "evaluated", "precision_at_k": round(len(hits) / max(1, len(ranked)), 4),
        "recall_at_k": round(len(hits) / len(relevant), 4), "mrr_at_k": round(rr, 4),
        "ndcg_at_k": round(dcg / idcg, 4) if idcg else 0.0,
        "relevant_chunks_found": len(hits), "relevant_chunks_labelled": len(relevant), "k": len(ranked),
    }


def evaluate_rag_result(result, relevant_chunk_ids=None):
    research = result.get("research") or []
    critique = result.get("critique") or {}
    claims = [item for item in (critique.get("claims") or []) if isinstance(item, dict)]
    supported = [item for item in claims if item.get("supported") is True and item.get("evidence_ids")]
    return {
        "retrieval": _retrieval_metrics(
            [item.get("id") for item in research if item.get("id")], relevant_chunk_ids or []
        ),
        "evidence_verification": {
            "status": "evaluated" if critique.get("verification_complete") else "not_evaluated",
            "critic_status": critique.get("status", "UNKNOWN"), "claims_checked": len(claims),
            "supported_claims": len(supported),
            "unsupported_or_unverified_claims": len(claims) - len(supported),
            "supported_claim_rate": round(len(supported) / len(claims), 4) if claims else None,
        },
        "retrieval_count": len(research),
        "unique_sources": len({(item.get("source"), item.get("page")) for item in research}),
        "answer_length": len(str(result.get("answer", ""))),
        "limitations": [
            "Recall, MRR and nDCG require human-labelled relevant_chunk_ids.",
            "Automated critic judgments are not a substitute for blinded human review.",
        ],
    }
