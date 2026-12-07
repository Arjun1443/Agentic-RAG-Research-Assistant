from src.evaluation import evaluate_rag_result


def test_labelled_retrieval_metrics():
    result = {"research": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
              "critique": {"status": "PASS", "verification_complete": True,
                           "claims": [{"supported": True, "evidence_ids": ["E1"]}]},
              "answer": "Answer"}
    metrics = evaluate_rag_result(result, relevant_chunk_ids=["b", "c"])
    assert metrics["retrieval"]["recall_at_k"] == 1.0
    assert metrics["retrieval"]["mrr_at_k"] == 0.5
    assert metrics["evidence_verification"]["supported_claim_rate"] == 1.0


def test_no_labels_does_not_make_up_scores():
    metrics = evaluate_rag_result({"research": [], "critique": {}, "answer": ""})
    assert metrics["retrieval"]["status"] == "not_evaluated"
