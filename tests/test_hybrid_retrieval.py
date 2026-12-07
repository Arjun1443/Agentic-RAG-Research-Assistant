from src.hybrid_retrieval import _bm25_scores, hybrid_search


class FakeCollection:
    def __init__(self):
        self.items = [
            ("a", "Transformers use self attention for sequence modeling.", {"source": "a.pdf", "page": 1}),
            ("b", "A recurrent neural network processes tokens sequentially.", {"source": "b.pdf", "page": 2}),
            ("c", "Self attention uses query key and value projections.", {"source": "c.pdf", "page": 3}),
        ]
    def count(self):
        return len(self.items)
    def query(self, **kwargs):
        items = self.items
        if kwargs.get("where"):
            items = [item for item in items if item[2]["source"] == kwargs["where"]["source"]]
        return {"ids": [[item[0] for item in items[:2]]],
                "documents": [[item[1] for item in items[:2]]],
                "metadatas": [[item[2] for item in items[:2]]], "distances": [[0.1, 0.2]][:1]}
    def get(self, **kwargs):
        items = self.items
        if kwargs.get("where"):
            items = [item for item in items if item[2]["source"] == kwargs["where"]["source"]]
        return {"ids": [item[0] for item in items], "documents": [item[1] for item in items],
                "metadatas": [item[2] for item in items]}


def test_bm25_prefers_lexical_match():
    scores = _bm25_scores("rare token", [{"text": "rare token"}, {"text": "unrelated terms"}])
    assert scores[0] > scores[1]


def test_hybrid_search_returns_provenance():
    results = hybrid_search(FakeCollection(), "self attention", top_k=2)
    assert len(results) == 2
    assert all(item["id"] and item["source"] and item["page"] for item in results)


def test_hybrid_search_respects_source_filter():
    results = hybrid_search(FakeCollection(), "neural network", top_k=3, source="b.pdf")
    assert results and {item["source"] for item in results} == {"b.pdf"}
