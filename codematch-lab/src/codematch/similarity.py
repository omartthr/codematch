"""Two deliberately small, interpretable AST similarity metrics."""

from __future__ import annotations

from difflib import SequenceMatcher

from .normalizer import ASTNode


def sequence_similarity(left: tuple[str, ...], right: tuple[str, ...]) -> float:
    """Method A: order-sensitive similarity of AST node-type sequences."""
    return SequenceMatcher(None, left, right, autojunk=False).ratio()


def _size(node: ASTNode) -> int:
    return 1 + sum(_size(child) for child in node.children)


def _matched_weight(left: ASTNode, right: ASTNode) -> int:
    """Ordered tree alignment; a mismatched parent cannot match its descendants."""
    if left.label != right.label:
        return 0
    a, b = left.children, right.children
    dp = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i, child_a in enumerate(a, 1):
        for j, child_b in enumerate(b, 1):
            dp[i][j] = max(
                dp[i - 1][j],
                dp[i][j - 1],
                dp[i - 1][j - 1] + _matched_weight(child_a, child_b),
            )
    return 1 + dp[-1][-1]


def structural_similarity(left: ASTNode, right: ASTNode) -> float:
    """Method B: symmetric Dice score over an ordered, hierarchy-aware match."""
    return 2.0 * _matched_weight(left, right) / (_size(left) + _size(right))
