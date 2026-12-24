"""LLM interface. One method; backends implement it."""

class LLM:
    def generate(self, system: str, user: str) -> str:
        raise NotImplementedError
