import math

import pytest

from codematch.dataset import QrelRecord
from codematch.evaluation import evaluate_rankings, rank_scores


def qrel(qrel_id, candidate, label, relevance):
    return QrelRecord(
        qrel_id=qrel_id,
        query_id="q1",
        corpus_id=candidate,
        label=label,
        relevance=relevance,
        assumptions="fixture domain",
    )


def test_rank_scores_is_descending_and_ties_are_deterministic():
    assert rank_scores({"b": 0.5, "a": 0.5, "c": 0.9}) == ["c", "a", "b"]
    with pytest.raises(ValueError, match="finite"):
        rank_scores({"a": math.nan})


def test_precision_recall_mrr_and_ndcg_use_graded_relevance():
    qrels = [
        qrel("r1", "a", "equivalent", 2),
        qrel("r2", "b", "functionally_related", 1),
        qrel("r3", "c", "non_equivalent", 0),
    ]
    result = evaluate_rankings({"q1": ["c", "a", "b"]}, qrels, k_values=(1, 3))
    query = result.per_query["q1"]

    assert query.precision_at_k[1] == 0.0
    assert query.precision_at_k[3] == pytest.approx(2 / 3)
    assert query.recall_at_k[1] == 0.0
    assert query.recall_at_k[3] == 1.0
    assert query.reciprocal_rank == 0.5
    assert query.ndcg_at_k[1] == 0.0
    assert 0 < query.ndcg_at_k[3] < 1
    assert result.mrr == 0.5


def test_unknown_and_unjudged_candidates_are_excluded_in_judged_only_mode():
    qrels = [
        qrel("r1", "a", "equivalent", 2),
        qrel("r2", "u", "unknown", None),
        qrel("r3", "n", "non_equivalent", 0),
    ]
    result = evaluate_rankings(
        {"q1": ["u", "not-judged", "a", "n"]}, qrels, k_values=(1, 2)
    )
    query = result.per_query["q1"]

    assert query.filtered_unknown_count == 1
    assert query.filtered_unjudged_count == 1
    assert query.ranked_candidate_count == 2
    assert query.reciprocal_rank == 1.0
    assert query.precision_at_k[1] == 1.0
    assert result.unknown_judgement_count == 1


def test_queries_without_positive_judgements_are_reported_and_skipped():
    qrels = [qrel("r1", "n", "non_equivalent", 0)]
    result = evaluate_rankings({"q1": ["n"]}, qrels, k_values=(1,))
    assert result.query_count == 1
    assert result.evaluated_query_count == 0
    assert result.skipped_no_positive == 1
    assert result.mrr == 0.0


def test_duplicate_candidates_and_qrels_are_rejected():
    qrels = [qrel("r1", "a", "equivalent", 2)]
    with pytest.raises(ValueError, match="duplicate candidates"):
        evaluate_rankings({"q1": ["a", "a"]}, qrels)
    with pytest.raises(ValueError, match="duplicate qrel"):
        evaluate_rankings({"q1": ["a"]}, [qrels[0], qrels[0]])


def test_strict_equivalence_treats_related_as_negative_and_uses_binary_ndcg():
    qrels = [
        qrel("r1", "equivalent", "equivalent", 2),
        qrel("r2", "related", "functionally_related", 1),
        qrel("r3", "negative", "non_equivalent", 0),
    ]
    ranking = {"q1": ["related", "equivalent", "negative"]}
    general = evaluate_rankings(ranking, qrels, k_values=(1, 3))
    strict = evaluate_rankings(
        ranking, qrels, k_values=(1, 3), mode="strict_equivalence"
    )

    assert general.mode == "general_relevance"
    assert general.ndcg_kind == "graded"
    assert general.precision_at_k[1] == 1.0
    assert general.mrr == 1.0
    assert strict.mode == "strict_equivalence"
    assert strict.ndcg_kind == "binary"
    assert strict.precision_at_k[1] == 0.0
    assert strict.mrr == 0.5
    assert strict.top1_false_positive_count == 1
    assert strict.per_query["q1"].false_negatives_at_k[1] == 1


def test_unknown_is_excluded_in_strict_mode_without_consuming_rank():
    qrels = [
        qrel("r1", "u", "unknown", None),
        qrel("r2", "e", "equivalent", 2),
        qrel("r3", "r", "functionally_related", 1),
    ]
    result = evaluate_rankings(
        {"q1": ["u", "r", "e"]},
        qrels,
        k_values=(1, 2),
        judged_only=False,
        mode="strict_equivalence",
    )
    query = result.per_query["q1"]
    assert query.filtered_unknown_count == 1
    assert query.ranked_candidate_count == 2
    assert query.precision_at_k[1] == 0.0
    assert query.reciprocal_rank == 0.5


def test_invalid_evaluation_mode_is_rejected():
    with pytest.raises(ValueError, match="unsupported evaluation mode"):
        evaluate_rankings(
            {"q1": ["a"]}, [qrel("r1", "a", "equivalent", 2)], mode="semantic_magic"
        )
