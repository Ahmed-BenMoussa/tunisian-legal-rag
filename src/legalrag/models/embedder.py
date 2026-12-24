"""Embedding interface + implementation(s). Swappable via config/models.yaml."""

class Embedder:
    def encode(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError
