"""Frozen R1 decision. Only observations available before localization."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Evidence:
    index_ready: bool
    anchor_matches: int
    relationship_confidence: float
    unresolved_symbol: bool
    text_top_tie: bool

    def available(self):
        return self.index_ready and self.anchor_matches > 0


def expand(evidence: Evidence, threshold: float) -> bool:
    return (evidence.available()
            and evidence.anchor_matches == 1
            and threshold <= evidence.relationship_confidence <= 1.0
            and (evidence.unresolved_symbol or evidence.text_top_tie))
