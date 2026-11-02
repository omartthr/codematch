"""Candidate retrieval and deterministic hybrid reranking primitives."""

from __future__ import annotations

import random
import statistics
import time
from dataclasses import dataclass
from typing import Callable, Mapping, Sequence

from .dataset import QrelRecord
from .evaluation import evaluate_rankings, rank_scores


ScoreMap = Mapping[str, Mapping[str, float]]


@dataclass(frozen=True)
class RerankResult:
    rankings: dict[str, list[str]]
    scores: dict[str, dict[str, float]]
    latency_seconds: tuple[float, ...]


def candidate_recall(
    rankings: Mapping[str, Sequence[str]],
    qrels: Sequence[QrelRecord],
    *,
    k_values: Sequence[int] = (5, 10, 20, 50),
    mode: str = "strict_equivalence",
) -> list[dict[str, float | int | str]]:
    positives: dict[str, set[str]] = {}
    for item in qrels:
        positive = item.label == "equivalent" if mode == "strict_equivalence" else item.relevance is not None and item.relevance > 0
        if positive:
            positives.setdefault(item.query_id, set()).add(item.corpus_id)
    rows = []
    for k in k_values:
        recalls = []
        hit_queries = 0
        for query_id, expected in positives.items():
            retrieved = set(rankings[query_id][:k])
            found = len(expected & retrieved)
            recalls.append(found / len(expected))
            hit_queries += found > 0
        rows.append(
            {
                "mode": mode,
                "k": k,
                "query_count": len(recalls),
                "macro_candidate_recall": sum(recalls) / len(recalls),
                "queries_with_positive_rate": hit_queries / len(recalls),
            }
        )
    return rows


def weighted_rerank(
    embedding_rankings: Mapping[str, Sequence[str]],
    channels: Mapping[str, ScoreMap],
    weights: Mapping[str, float],
    *,
    candidate_k: int = 20,
) -> RerankResult:
    if set(channels) != set(weights):
        raise ValueError("channel and weight names must match")
    if candidate_k <= 0 or any(weight < 0 for weight in weights.values()):
        raise ValueError("candidate_k and weights must be non-negative")
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("at least one weight must be positive")
    normalized = {name: weight / total for name, weight in weights.items()}
    rankings: dict[str, list[str]] = {}
    scores: dict[str, dict[str, float]] = {}
    latencies: list[float] = []
    for query_id, original in embedding_rankings.items():
        started = time.perf_counter()
        candidates = list(original[:candidate_k])
        combined = {
            candidate: sum(
                normalized[name] * float(channel[query_id][candidate])
                for name, channel in channels.items()
            )
            for candidate in candidates
        }
        head = rank_scores(combined)
        rankings[query_id] = head + list(original[candidate_k:])
        scores[query_id] = combined
        latencies.append(time.perf_counter() - started)
    return RerankResult(rankings, scores, tuple(latencies))


def reciprocal_rank_fusion(
    embedding_rankings: Mapping[str, Sequence[str]],
    channel_scores: Mapping[str, ScoreMap],
    *,
    candidate_k: int = 20,
    rrf_k: int = 60,
) -> RerankResult:
    if candidate_k <= 0 or rrf_k <= 0:
        raise ValueError("candidate_k and rrf_k must be positive")
    rankings: dict[str, list[str]] = {}
    scores: dict[str, dict[str, float]] = {}
    latencies: list[float] = []
    for query_id, original in embedding_rankings.items():
        started = time.perf_counter()
        candidates = list(original[:candidate_k])
        channel_ranks: list[dict[str, int]] = []
        for channel in channel_scores.values():
            ranked = rank_scores({candidate: channel[query_id][candidate] for candidate in candidates})
            channel_ranks.append({candidate: rank for rank, candidate in enumerate(ranked, 1)})
        fused = {
            candidate: sum(1.0 / (rrf_k + ranks[candidate]) for ranks in channel_ranks)
            for candidate in candidates
        }
        head = rank_scores(fused)
        rankings[query_id] = head + list(original[candidate_k:])
        scores[query_id] = fused
        latencies.append(time.perf_counter() - started)
    return RerankResult(rankings, scores, tuple(latencies))


def select_weights_on_dev(
    embedding_rankings: Mapping[str, Sequence[str]],
    channels: Mapping[str, ScoreMap],
    configurations: Mapping[str, Mapping[str, float]],
    qrels: Sequence[QrelRecord],
    query_splits: Mapping[str, str],
    *,
    candidate_k: int = 20,
) -> tuple[str, list[dict[str, float | str]]]:
    dev_ids = {query_id for query_id, split in query_splits.items() if split == "dev"}
    if not dev_ids:
        raise ValueError("development split is empty")
    dev_qrels = [item for item in qrels if item.query_id in dev_ids]
    trials: list[dict[str, float | str]] = []
    for config_id in sorted(configurations):
        result = weighted_rerank(embedding_rankings, channels, configurations[config_id], candidate_k=candidate_k)
        dev_rankings = {query_id: result.rankings[query_id] for query_id in dev_ids}
        strict = evaluate_rankings(dev_rankings, dev_qrels, k_values=(1, 3, 5), judged_only=False, mode="strict_equivalence")
        general = evaluate_rankings(dev_rankings, dev_qrels, k_values=(1, 3, 5), judged_only=False, mode="general_relevance")
        trials.append(
            {
                "configuration_id": config_id,
                "strict_mrr": strict.mrr,
                "strict_precision_at_1": strict.precision_at_k[1],
                "general_ndcg_at_5": general.ndcg_at_k[5],
            }
        )
    best = min(
        trials,
        key=lambda row: (
            -float(row["strict_mrr"]),
            -float(row["strict_precision_at_1"]),
            -float(row["general_ndcg_at_5"]),
            str(row["configuration_id"]),
        ),
    )
    return str(best["configuration_id"]), trials


def bootstrap_metric_ci(
    per_query_values: Mapping[str, float],
    *,
    samples: int = 2000,
    seed: int = 20261101,
    confidence: float = 0.95,
) -> dict[str, float | int]:
    if not per_query_values or samples <= 0:
        raise ValueError("bootstrap requires values and a positive sample count")
    values = list(per_query_values.values())
    generator = random.Random(seed)
    means = sorted(
        statistics.mean(generator.choices(values, k=len(values))) for _ in range(samples)
    )
    alpha = (1.0 - confidence) / 2.0
    low_index = max(0, int(alpha * samples))
    high_index = min(samples - 1, int((1.0 - alpha) * samples) - 1)
    return {
        "estimate": statistics.mean(values),
        "lower": means[low_index],
        "upper": means[high_index],
        "confidence": confidence,
        "samples": samples,
        "seed": seed,
        "query_count": len(values),
    }
