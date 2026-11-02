from __future__ import annotations

from types import SimpleNamespace

import pytest

from codematch.dataset import QrelRecord
from codematch.hybrid_retrieval import (
    bootstrap_metric_ci,
    candidate_recall,
    reciprocal_rank_fusion,
    select_weights_on_dev,
    weighted_rerank,
)
from codematch.source_transform import transform_source
from codematch.static_features import extract_static_features, static_similarity


def _function(source: str):
    namespace = {}
    exec(source, namespace)
    return next(value for key, value in namespace.items() if not key.startswith("__"))


def _qrel(query: str, candidate: str, label: str) -> QrelRecord:
    relevance = {"equivalent": 2, "functionally_related": 1, "non_equivalent": 0}[label]
    return QrelRecord(
        qrel_id=f"{query}:{candidate}", query_id=query, corpus_id=candidate,
        label=label, assumptions="controlled test", relevance=relevance,
    )


def test_name_and_parameter_normalization_preserves_controlled_behavior():
    source = "def add_numbers(left, right):\n    return left + right\n"
    transformed = transform_source(source, "function_and_parameters_normalized")
    assert transformed.transformed_name == "FUNC"
    assert transformed.parameter_mapping == {"left": "ARG_0", "right": "ARG_1"}
    assert _function(source)(2, 3) == _function(transformed.source)(2, 3) == 5


def test_misleading_name_updates_recursive_self_reference():
    source = "def factorial(n):\n    return 1 if n == 0 else n * factorial(n - 1)\n"
    transformed = transform_source(source, "misleading_function_name", misleading_name="validate_email_001")
    assert "factorial(" not in transformed.source
    assert _function(transformed.source)(5) == 120


def test_comment_and_docstring_removal_reparses():
    source = 'def documented(value):\n    """documentation"""\n    # comment\n    return value\n'
    transformed = transform_source(source, "comments_docstrings_removed")
    assert "documentation" not in transformed.source
    assert "# comment" not in transformed.source
    assert _function(transformed.source)(7) == 7


def test_static_features_capture_operator_api_mutation_exception_and_unknown():
    source = "def update(values, item):\n    if item is None:\n        raise ValueError('item')\n    values.append(item)\n    return len(values)\n"
    features = extract_static_features(source)
    assert "Is" in features.operators
    assert "values.append" in features.calls
    assert "call:append" in features.mutations
    assert features.exceptions == ("ValueError",)
    assert features.return_types is None  # len(...) cannot be proven from syntax alone
    assert features.branch_count == 1


def test_static_similarity_reports_unknown_without_treating_it_as_proof():
    left = extract_static_features("def a(x):\n    return helper(x)\n")
    right = extract_static_features("def b(y):\n    return other(y)\n")
    evidence = static_similarity(left, right)
    assert "return_type" in evidence.unknown_components
    assert 0.0 <= evidence.full_static_score <= 1.0


def test_candidate_recall_is_separate_from_reranking_precision():
    rankings = {"q": ["negative", "equivalent", "related"]}
    qrels = [_qrel("q", "negative", "non_equivalent"), _qrel("q", "equivalent", "equivalent"), _qrel("q", "related", "functionally_related")]
    strict = candidate_recall(rankings, qrels, k_values=(1, 2), mode="strict_equivalence")
    assert strict[0]["macro_candidate_recall"] == 0.0
    assert strict[1]["macro_candidate_recall"] == 1.0


def test_weighted_and_rrf_rerank_only_candidate_head():
    base = {"q": ["a", "b", "c"]}
    embedding = {"q": {"a": 0.9, "b": 0.8, "c": 0.1}}
    static = {"q": {"a": 0.0, "b": 1.0, "c": 1.0}}
    weighted = weighted_rerank(base, {"embedding": embedding, "static": static}, {"embedding": 0.5, "static": 0.5}, candidate_k=2)
    rrf = reciprocal_rank_fusion(base, {"embedding": embedding, "static": static}, candidate_k=2)
    assert weighted.rankings["q"] == ["b", "a", "c"]
    assert set(rrf.rankings["q"][:2]) == {"a", "b"}
    assert rrf.rankings["q"][2] == "c"


def test_weight_selection_reads_dev_qrels_only():
    base = {"dev_q": ["a", "b"], "test_q": ["a", "b"]}
    embedding = {query: {"a": 1.0, "b": 0.0} for query in base}
    static = {query: {"a": 0.0, "b": 1.0} for query in base}
    qrels = [
        _qrel("dev_q", "a", "non_equivalent"), _qrel("dev_q", "b", "equivalent"),
        _qrel("test_q", "a", "equivalent"), _qrel("test_q", "b", "non_equivalent"),
    ]
    best, _ = select_weights_on_dev(
        base, {"embedding": embedding, "static": static},
        {"embedding_heavy": {"embedding": .9, "static": .1}, "static_heavy": {"embedding": .1, "static": .9}},
        qrels, {"dev_q": "dev", "test_q": "test"}, candidate_k=2,
    )
    assert best == "static_heavy"


def test_bootstrap_is_deterministic_and_bounded():
    first = bootstrap_metric_ci({"a": 0.0, "b": 1.0}, samples=100, seed=3)
    second = bootstrap_metric_ci({"a": 0.0, "b": 1.0}, samples=100, seed=3)
    assert first == second
    assert 0 <= first["lower"] <= first["estimate"] <= first["upper"] <= 1
