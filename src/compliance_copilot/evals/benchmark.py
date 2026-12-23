"""Compare retrieval configurations: `python -m compliance_copilot.evals.benchmark [split]`."""

from __future__ import annotations

import sys

from ..catalog import load_catalog
from ..retrieval.chunks import Strategy
from ..retrieval.retriever import Mode, Retriever
from .retrieval import load_cases, score


def main(split: str = "dev") -> None:
    print("| chunks | mode | hit@5 | recall@10 | MRR | nDCG@10 |")
    print("|---|---|---|---|---|---|")
    for strategy in Strategy:
        for mode in Mode:
            retriever = Retriever(load_catalog(), strategy, mode)
            s = score(lambda q, r=retriever: [i for i, _ in r.rank(q)], load_cases(split))  # type: ignore[misc]
            print(
                f"| {strategy} | {mode} | {s.hit_at_5:.2f} | {s.recall_at_10:.2f} "
                f"| {s.mrr:.2f} | {s.ndcg_at_10:.2f} |"
            )


if __name__ == "__main__":
    main(*sys.argv[1:])
