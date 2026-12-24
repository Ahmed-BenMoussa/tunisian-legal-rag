"""Evaluation harness.

Reads eval/questions.csv, runs retrieval (and optionally full answers),
writes a report to eval/reports/.
Metrics: recall@1/3/5, MRR, citation accuracy, abstention accuracy.
Break results down by code and category.
"""

def main() -> None:
    raise NotImplementedError

if __name__ == "__main__":
    main()
