"""Feature extraction helpers."""

from __future__ import annotations

from collections import Counter

from .parser import FunctionInfo


def extract_features(function: FunctionInfo) -> dict[str, object]:
    counts = Counter(function.node_types)
    return {
        "parameters": len(function.parameters),
        "loops": function.loops,
        "conditionals": function.conditionals,
        "returns": function.returns,
        "calls": counts["call"],
        "assignments": counts["assignment"] + counts["augmented_assignment"],
        "ast_nodes": len(function.node_types),
    }
