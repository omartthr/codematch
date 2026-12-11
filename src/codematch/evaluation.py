"""Dependency-free ranking metrics for code-to-code retrieval experiments."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, Sequence

from .dataset import QrelRecord


@dataclass(frozen=True)
class QueryMetrics:
    query_id: str
    precision_at_k: Mapping[int, float]
    recall_at_k: Mapping[int, float]
    ndcg_at_k: Mapping[int, float]
    reciprocal_rank: float
    relevant_count: int
    judged_candidate_count: int
    ranked_candidate_count: int
    filtered_unknown_count: int
    filtered_unjudged_count: int
    false_positives_at_k: Mapping[int, int]
    false_negatives_at_k: Mapping[int, int]
    top1_false_positive: bool


@dataclass(frozen=True)
class EvaluationResult:
    precision_at_k: Mapping[int, float]
    recall_at_k: Mapping[int, float]
    ndcg_at_k: Mapping[int, float]
    mrr: float
    query_count: int
    evaluated_query_count: int
    skipped_no_positive: int
    unknown_judgement_count: int
    judged_only: bool
    mode: str
    ndcg_kind: str
    top1_false_positive_count: int
    top1_false_positive_rate: float
    per_query: Mapping[str, QueryMetrics]


VALID_EVALUATION_MODES = frozenset({"general_relevance", "strict_equivalence"})


def rank_scores(scores: Mapping[str, float]) -> list[str]:
    """Sort descending scores with a deterministic candidate-ID tie break."""
    for candidate_id, score in scores.items():
        if not candidate_id:
            raise ValueError("candidate IDs must not be empty")
        if not isinstance(score, (int, float)) or isinstance(score, bool):
            raise TypeError(f"score for {candidate_id!r} must be numeric")
        if not math.isfinite(float(score)):
            raise ValueError(f"score for {candidate_id!r} must be finite")
    return [
        candidate_id
        for candidate_id, _ in sorted(
            scores.items(), key=lambda item: (-float(item[1]), item[0])
        )
    ]


def _dcg(relevances: Sequence[int], k: int) -> float:
    return sum(
        (2**relevance - 1) / math.log2(rank + 1)
        for rank, relevance in enumerate(relevances[:k], 1)
    )


def _validate_k_values(k_values: Sequence[int]) -> tuple[int, ...]:
    normalized = tuple(sorted(set(k_values)))
    if not normalized or any(not isinstance(k, int) or isinstance(k, bool) or k <= 0 for k in normalized):
        raise ValueError("k_values must contain positive integers")
    return normalized


def evaluate_rankings(
    rankings: Mapping[str, Sequence[str]],
    qrels: Sequence[QrelRecord],
    *,
    k_values: Sequence[int] = (1, 3, 5, 10),
    judged_only: bool = True,
    mode: str = "general_relevance",
) -> EvaluationResult:
    """Evaluate ordered candidate IDs against graded qrels.

    Labels with ``relevance=None`` (``unknown``) never count as positive or
    negative and never consume a rank. In the default judged-only mode,
    candidates without a qrel are treated the same way. This is appropriate for
    the partially judged Experiment 02 sanity set; a benchmark corpus should
    later provide complete qrels or use an explicitly selected pooling method.

    In ``general_relevance`` mode, ``equivalent`` (2) and
    ``functionally_related`` (1) are positive for Precision/Recall/MRR and NDCG
    retains graded gains. In ``strict_equivalence`` mode only relevance 2 is
    positive, relevance 1 is a negative, and NDCG uses binary gains. Thus the
    two modes answer different research questions without relabeling the data.
    """
    if mode not in VALID_EVALUATION_MODES:
        raise ValueError(f"unsupported evaluation mode: {mode!r}")
    ks = _validate_k_values(k_values)
    grouped: dict[str, dict[str, int | None]] = {}
    unknown_count = 0
    for qrel in qrels:
        candidates = grouped.setdefault(qrel.query_id, {})
        if qrel.corpus_id in candidates:
            raise ValueError(
                f"duplicate qrel for {(qrel.query_id, qrel.corpus_id)!r}"
            )
        candidates[qrel.corpus_id] = qrel.relevance
        unknown_count += qrel.relevance is None

    per_query: dict[str, QueryMetrics] = {}
    skipped_no_positive = 0
    for query_id, judgements in grouped.items():
        known = {
            candidate_id: relevance
            for candidate_id, relevance in judgements.items()
            if relevance is not None
        }
        is_positive = (
            (lambda relevance: relevance == 2)
            if mode == "strict_equivalence"
            else (lambda relevance: relevance > 0)
        )
        relevance_gain = (
            (lambda relevance: int(relevance == 2))
            if mode == "strict_equivalence"
            else (lambda relevance: relevance)
        )
        relevant_count = sum(is_positive(relevance) for relevance in known.values())
        if relevant_count == 0:
            skipped_no_positive += 1
            continue

        raw_ranking = list(rankings.get(query_id, ()))
        if len(raw_ranking) != len(set(raw_ranking)):
            raise ValueError(f"ranking for {query_id!r} contains duplicate candidates")

        filtered_unknown = sum(
            candidate_id in judgements and judgements[candidate_id] is None
            for candidate_id in raw_ranking
        )
        filtered_unjudged = sum(candidate_id not in judgements for candidate_id in raw_ranking)
        if judged_only:
            ranking = [candidate_id for candidate_id in raw_ranking if candidate_id in known]
        else:
            ranking = [
                candidate_id
                for candidate_id in raw_ranking
                if not (candidate_id in judgements and judgements[candidate_id] is None)
            ]

        ranked_relevances = [known.get(candidate_id, 0) for candidate_id in ranking]
        first_relevant_rank = next(
            (rank for rank, relevance in enumerate(ranked_relevances, 1) if is_positive(relevance)),
            None,
        )
        reciprocal_rank = 0.0 if first_relevant_rank is None else 1.0 / first_relevant_rank

        precision: dict[int, float] = {}
        recall: dict[int, float] = {}
        ndcg: dict[int, float] = {}
        false_positives: dict[int, int] = {}
        false_negatives: dict[int, int] = {}
        ranked_gains = [relevance_gain(relevance) for relevance in ranked_relevances]
        ideal_relevances = sorted(
            (relevance_gain(relevance) for relevance in known.values()), reverse=True
        )
        for k in ks:
            relevant_retrieved = sum(is_positive(relevance) for relevance in ranked_relevances[:k])
            precision[k] = relevant_retrieved / k
            recall[k] = relevant_retrieved / relevant_count
            false_positives[k] = len(ranked_relevances[:k]) - relevant_retrieved
            false_negatives[k] = relevant_count - relevant_retrieved
            ideal_dcg = _dcg(ideal_relevances, k)
            ndcg[k] = 0.0 if ideal_dcg == 0 else _dcg(ranked_gains, k) / ideal_dcg

        top1_false_positive = bool(
            ranked_relevances and not is_positive(ranked_relevances[0])
        )

        per_query[query_id] = QueryMetrics(
            query_id=query_id,
            precision_at_k=precision,
            recall_at_k=recall,
            ndcg_at_k=ndcg,
            reciprocal_rank=reciprocal_rank,
            relevant_count=relevant_count,
            judged_candidate_count=len(known),
            ranked_candidate_count=len(ranking),
            filtered_unknown_count=filtered_unknown,
            filtered_unjudged_count=filtered_unjudged,
            false_positives_at_k=false_positives,
            false_negatives_at_k=false_negatives,
            top1_false_positive=top1_false_positive,
        )

    evaluated_count = len(per_query)

    def macro(metric: str, k: int | None = None) -> float:
        if not per_query:
            return 0.0
        if metric == "reciprocal_rank":
            return sum(item.reciprocal_rank for item in per_query.values()) / evaluated_count
        return sum(getattr(item, metric)[k] for item in per_query.values()) / evaluated_count

    top1_false_positive_count = sum(
        item.top1_false_positive for item in per_query.values()
    )
    return EvaluationResult(
        precision_at_k={k: macro("precision_at_k", k) for k in ks},
        recall_at_k={k: macro("recall_at_k", k) for k in ks},
        ndcg_at_k={k: macro("ndcg_at_k", k) for k in ks},
        mrr=macro("reciprocal_rank"),
        query_count=len(grouped),
        evaluated_query_count=evaluated_count,
        skipped_no_positive=skipped_no_positive,
        unknown_judgement_count=unknown_count,
        judged_only=judged_only,
        mode=mode,
        ndcg_kind="binary" if mode == "strict_equivalence" else "graded",
        top1_false_positive_count=top1_false_positive_count,
        top1_false_positive_rate=(
            top1_false_positive_count / evaluated_count if evaluated_count else 0.0
        ),
        per_query=per_query,
    )
