import pytest

from codematch.normalizer import normalized_ast
from codematch.parser import parse_python
from codematch.similarity import sequence_similarity, structural_similarity


def items(code):
    parsed = parse_python(code)
    function = parsed.functions[0]
    return function.node_types, normalized_ast(function, parsed.source)


@pytest.mark.parametrize("metric", ["sequence", "structural"])
def test_identity_is_one(metric):
    sequence, tree = items("def f(x):\n return x + 1\n")
    score = sequence_similarity(sequence, sequence) if metric == "sequence" else structural_similarity(tree, tree)
    assert score == 1.0


def test_scores_are_bounded_and_symmetric():
    seq_a, tree_a = items("def f(x):\n return x + 1\n")
    seq_b, tree_b = items("def g(items):\n for x in items:\n  print(x)\n")
    for forward, backward in [
        (sequence_similarity(seq_a, seq_b), sequence_similarity(seq_b, seq_a)),
        (structural_similarity(tree_a, tree_b), structural_similarity(tree_b, tree_a)),
    ]:
        assert 0 <= forward <= 1
        assert forward == pytest.approx(backward)


def test_structural_metric_sees_operator_difference():
    _, plus = items("def f(a, b):\n return a + b\n")
    _, minus = items("def f(a, b):\n return a - b\n")
    assert structural_similarity(plus, minus) < 1.0
