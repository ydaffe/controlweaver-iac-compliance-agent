"""Rerank with what the catalog knows about itself.

Two facts help. A control and its enhancements share vocabulary, so narrow enhancements crowd
out the parent that a report should cite first. And controls outside every baseline are rarely
the right answer for a general finding.
"""

from __future__ import annotations

from ..catalog import Catalog

PARENT_SHARE = 0.6
BASELINE_BONUS = {0: 0.6, 1: 0.9, 2: 1.1, 3: 1.2}  # by number of baselines that include it


def rerank(ranked: list[tuple[str, float]], catalog: Catalog) -> list[tuple[str, float]]:
    original = dict(ranked)
    scores = dict(ranked)
    for control_id, score in ranked:
        parent = control_id.partition(".")[0]
        if parent != control_id and parent in catalog.controls:
            boosted = original.get(parent, 0.0) + PARENT_SHARE * score
            scores[parent] = max(scores.get(parent, 0.0), boosted)
    weighted = {
        i: s * BASELINE_BONUS[len(catalog.controls[i].baselines)] for i, s in scores.items()
    }
    return sorted(weighted.items(), key=lambda pair: (-pair[1], pair[0]))
