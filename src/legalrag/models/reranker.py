"""Cross-encoder reranker interface."""

class Reranker:
    def score(self, query: str, passages: list[str]) -> list[float]:
        raise NotImplementedError
