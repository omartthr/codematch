"""Real full-corpus embedding retrieval and AST comparison for Experiment 03."""

from __future__ import annotations

import csv
import hashlib
import json
import statistics
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from .dataset import QrelRecord, load_validated_dataset, read_jsonl, validate_dataset, write_jsonl
from .embedding import EmbeddingAdapter, exact_cosine_scores
from .embedding_cache import EmbeddingCacheKey, load_embedding_cache, save_embedding_cache
from .evaluation import EvaluationResult, evaluate_rankings, rank_scores
from .expanded_benchmark import DEFAULT_OUTPUT as DEFAULT_DATASET
from .normalizer import normalized_ast
from .parser import parse_file, parse_python
from .similarity import sequence_similarity, structural_similarity


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULTS = ROOT / "results" / "experiment_03_embedding_v1"
AST_RESULTS = ROOT / "results" / "experiment_02_expanded_v1"
EXPERIMENT_01 = ROOT / "datasets" / "experiment_01"
K_VALUES = (1, 3, 5)
SCOPES = ("all", "train", "dev", "test")
MODES = ("general_relevance", "strict_equivalence")

# Experiment 03 must use the exact expanded-v1 artifacts accepted at its start.
EXPECTED_DATASET_ARTIFACTS = {
    "contract_cases.jsonl": "cd6a73cd17479c71e65bf3e69b68ea91d189169d41c5972e70ddab8f547815a6",
    "corpus.jsonl": "16f1811531a24919a7339886666fef91f38e7aacda2d66facc728a0c2c838a64",
    "functions.py": "7b2762bf10b6af6b4019f0b6983d8aced16f36925d413bb3355006e0e1d1356e",
    "qrels.jsonl": "382da3e334353fd7c32be1bd374b05b75e4a70b11ca50b9c84e921e48d17001a",
    "queries.jsonl": "60063268b3de6400d0effeb4aa708c0aea65099c781b5f86edafc143c7243f36",
    "split_manifest.json": "0ec0532b4d2ed16313d34e68344947185e3206dca07107c02977e7277c095dc2",
}


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_frozen_dataset(dataset_dir: Path) -> dict[str, Any]:
    report = validate_dataset(dataset_dir)
    report.raise_for_errors()
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("artifacts") != EXPECTED_DATASET_ARTIFACTS:
        raise ValueError("expanded-v1 manifest differs from the Experiment 03 frozen dataset")
    actual = {
        name: _file_sha256(dataset_dir / name) for name in EXPECTED_DATASET_ARTIFACTS
    }
    if actual != EXPECTED_DATASET_ARTIFACTS:
        raise ValueError("expanded-v1 artifact hash mismatch")
    return manifest


def _round(value: Any, digits: int = 8) -> Any:
    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, dict):
        return {key: _round(item, digits) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_round(item, digits) for item in value]
    return value


def _scope_evaluations(
    rankings: Mapping[str, Sequence[str]],
    qrels: Sequence[QrelRecord],
    query_splits: Mapping[str, str],
) -> dict[str, dict[str, EvaluationResult]]:
    result: dict[str, dict[str, EvaluationResult]] = {}
    for scope in SCOPES:
        query_ids = {
            query_id for query_id, split in query_splits.items() if scope == "all" or split == scope
        }
        scoped_rankings = {key: value for key, value in rankings.items() if key in query_ids}
        scoped_qrels = [item for item in qrels if item.query_id in query_ids]
        result[scope] = {
            mode: evaluate_rankings(
                scoped_rankings,
                scoped_qrels,
                k_values=K_VALUES,
                judged_only=False,
                mode=mode,
            )
            for mode in MODES
        }
    return result


def _load_ast_rankings(method: str) -> dict[str, list[str]]:
    path = AST_RESULTS / f"{method}_full_rankings.jsonl"
    rows = [row for _, row in read_jsonl(path)]
    return {
        row["query_id"]: [candidate["candidate_id"] for candidate in row["candidates"]]
        for row in rows
    }


def _metric_row(
    method: str, scope: str, mode: str, result: EvaluationResult
) -> dict[str, Any]:
    return {
        "method": method,
        "scope": scope,
        "mode": mode,
        "ndcg_kind": result.ndcg_kind,
        "query_count": result.evaluated_query_count,
        "precision_at_1": result.precision_at_k[1],
        "precision_at_3": result.precision_at_k[3],
        "precision_at_5": result.precision_at_k[5],
        "recall_at_1": result.recall_at_k[1],
        "recall_at_3": result.recall_at_k[3],
        "recall_at_5": result.recall_at_k[5],
        "mrr": result.mrr,
        "ndcg_at_3": result.ndcg_at_k[3],
        "ndcg_at_5": result.ndcg_at_k[5],
        "strict_top1_success": (
            result.evaluated_query_count - result.top1_false_positive_count
            if mode == "strict_equivalence" else ""
        ),
        "top1_false_positive_count": result.top1_false_positive_count,
        "top1_false_positive_rate": result.top1_false_positive_rate,
    }


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _error_analysis(
    rankings: Mapping[str, Sequence[str]],
    score_maps: Mapping[str, Mapping[str, float]],
    qrels: Sequence[QrelRecord],
) -> dict[str, Any]:
    judgements = {(item.query_id, item.corpus_id): item for item in qrels}
    top1_successes: list[dict[str, Any]] = []
    top1_false_positives: list[dict[str, Any]] = []
    false_negatives_at_5: list[dict[str, Any]] = []
    for query_id, ranking in rankings.items():
        top = ranking[0]
        qrel = judgements[(query_id, top)]
        row = {
            "query_id": query_id,
            "candidate_id": top,
            "label": qrel.label,
            "score": score_maps[query_id][top],
            "hard_negative": bool(qrel.metadata.get("hard_negative")),
            "mismatch_type": qrel.metadata.get("mismatch_type"),
        }
        if qrel.label == "equivalent":
            top1_successes.append(row)
        else:
            top1_false_positives.append(row)
        top_five = set(ranking[:5])
        for candidate_qrel in qrels:
            if (
                candidate_qrel.query_id == query_id
                and candidate_qrel.label == "equivalent"
                and candidate_qrel.corpus_id not in top_five
            ):
                false_negatives_at_5.append(
                    {
                        "query_id": query_id,
                        "candidate_id": candidate_qrel.corpus_id,
                        "rank": ranking.index(candidate_qrel.corpus_id) + 1,
                        "score": score_maps[query_id][candidate_qrel.corpus_id],
                    }
                )
    return _round(
        {
            "strict_top1_success_count": len(top1_successes),
            "strict_top1_false_positive_count": len(top1_false_positives),
            "equivalent_false_negative_at_5_count": len(false_negatives_at_5),
            "strict_top1_successes": top1_successes,
            "strict_top1_false_positives": top1_false_positives,
            "equivalent_false_negatives_at_5": false_negatives_at_5,
        }
    )


def _pair_ast_scores(left_source: str, right_source: str) -> tuple[float, float]:
    left = parse_python(left_source)
    right = parse_python(right_source)
    left_function, right_function = left.functions[0], right.functions[0]
    return (
        sequence_similarity(left_function.node_types, right_function.node_types),
        structural_similarity(
            normalized_ast(left_function, left.source),
            normalized_ast(right_function, right.source),
        ),
    )


def _special_pair_analysis(
    adapter: EmbeddingAdapter,
    functions: Sequence[Any],
    vector_by_id: Mapping[str, np.ndarray],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    by_name = {item.name: item for item in functions}
    expanded_pairs = (
        ("filter_even_comprehension", "filter_odd_values", "even vs odd predicate"),
        ("ascending_copy_sorted", "ascending_in_place", "copy vs in-place side effect"),
        ("find_first_index_for", "find_last_index", "first vs last duplicate index"),
        ("sum_values_builtin", "sum_values_fast", "misleading sum name but product body"),
        ("sum_values_builtin", "any_truthy", "same simple AST, different call"),
        ("average_values_builtin", "average_values_or_zero", "empty-input exception difference"),
        ("factorial_for", "factorial_positive_only", "zero boundary difference"),
    )
    rows: list[dict[str, Any]] = []
    for left_name, right_name, case in expanded_pairs:
        left, right = by_name[left_name], by_name[right_name]
        raw, normalized = _pair_ast_scores(left.source_code, right.source_code)
        rows.append(
            {
                "source": "expanded_v1",
                "case": case,
                "function_a": left_name,
                "function_b": right_name,
                "embedding_cosine": float(vector_by_id[left.function_id] @ vector_by_id[right.function_id]),
                "raw_ast_similarity": raw,
                "normalized_ast_similarity": normalized,
            }
        )

    parsed_legacy = parse_file(str(EXPERIMENT_01 / "functions.py"))
    legacy_by_name = {item.name: item for item in parsed_legacy.functions}
    legacy_names = [item.name for item in parsed_legacy.functions]
    legacy_started = time.perf_counter()
    legacy_vectors = adapter.encode_batch([item.source for item in parsed_legacy.functions])
    legacy_stats = {
        "function_count": len(legacy_names),
        "inference_seconds": time.perf_counter() - legacy_started,
        "adapter_stats": dict(getattr(adapter, "last_run_stats", {})),
    }
    legacy_vector_by_name = dict(zip(legacy_names, legacy_vectors))
    legacy_pairs = (
        ("add", "subtract", "addition vs subtraction"),
        ("sum_builtin", "sum_loop", "sum builtin vs loop"),
        ("max_builtin", "max_loop", "max builtin vs loop"),
        ("add", "add_renamed", "same behavior, different names"),
        ("linear_search", "contains_value", "index return vs boolean return"),
    )
    for left_name, right_name, case in legacy_pairs:
        left, right = legacy_by_name[left_name], legacy_by_name[right_name]
        raw = sequence_similarity(left.node_types, right.node_types)
        normalized = structural_similarity(
            normalized_ast(left, parsed_legacy.source),
            normalized_ast(right, parsed_legacy.source),
        )
        rows.append(
            {
                "source": "experiment_01_probe",
                "case": case,
                "function_a": left_name,
                "function_b": right_name,
                "embedding_cosine": float(
                    legacy_vector_by_name[left_name] @ legacy_vector_by_name[right_name]
                ),
                "raw_ast_similarity": raw,
                "normalized_ast_similarity": normalized,
            }
        )
    return _round(rows), _round(legacy_stats)


def run_embedding_experiment(
    adapter: EmbeddingAdapter,
    *,
    dataset_dir: Path = DEFAULT_DATASET,
    results_dir: Path = DEFAULT_RESULTS,
    model_manifest: Mapping[str, Any],
    smoke_test: Mapping[str, Any],
) -> dict[str, Any]:
    overall_started = time.perf_counter()
    if not smoke_test.get("passed") or not smoke_test.get("real_model"):
        raise RuntimeError("real-model smoke test must pass before full-corpus inference")
    dataset_manifest = assert_frozen_dataset(dataset_dir)
    functions, queries, qrels = load_validated_dataset(dataset_dir)
    function_ids = [item.function_id for item in functions]
    query_splits = {item.query_id: item.split for item in queries}
    results_dir.mkdir(parents=True, exist_ok=True)

    cache_key = EmbeddingCacheKey.create(
        dataset_id=dataset_manifest["dataset_id"],
        corpus_sha256=dataset_manifest["artifacts"]["corpus.jsonl"],
        function_ids=function_ids,
        model_info=adapter.info,
    )
    cache_dir = results_dir / "cache"
    cache_started = time.perf_counter()
    cached = load_embedding_cache(
        cache_dir,
        expected_key=cache_key,
        expected_function_ids=function_ids,
        expected_dimension=adapter.info.dimension,
    )
    cache_hit = cached is not None
    if cached is None:
        encode_started = time.perf_counter()
        vectors = adapter.encode_batch([item.source_code for item in functions])
        encode_seconds = time.perf_counter() - encode_started
        encoding_stats = dict(getattr(adapter, "last_run_stats", {}))
        cache_manifest = save_embedding_cache(
            cache_dir,
            key=cache_key,
            function_ids=function_ids,
            vectors=vectors,
            model_info=adapter.info,
            extra={
                "real_model": True,
                "fake_adapter_used": False,
                "encode_seconds": encode_seconds,
                "encoding_stats": encoding_stats,
            },
        )
    else:
        vectors, cache_manifest = cached
        encode_seconds = float(cache_manifest.get("extra", {}).get("encode_seconds", 0.0))
        encoding_stats = dict(cache_manifest.get("extra", {}).get("encoding_stats", {}))
    cache_seconds = time.perf_counter() - cache_started
    vector_by_id = dict(zip(function_ids, vectors))

    score_maps: dict[str, dict[str, float]] = {}
    rankings: dict[str, list[str]] = {}
    search_latencies: list[float] = []
    for query in queries:
        candidate_ids = [item for item in function_ids if item != query.function_id]
        candidate_matrix = np.stack([vector_by_id[item] for item in candidate_ids])
        started = time.perf_counter()
        scores = exact_cosine_scores(
            vector_by_id[query.function_id], candidate_ids, candidate_matrix
        )
        ranking = rank_scores(scores)
        search_latencies.append(time.perf_counter() - started)
        score_maps[query.query_id] = scores
        rankings[query.query_id] = ranking
    if any(len(ranking) != 119 for ranking in rankings.values()):
        raise AssertionError("embedding ranking must contain all 119 non-self candidates")

    ranking_rows = [
        {
            "query_id": query.query_id,
            "query_function_id": query.function_id,
            "split": query.split,
            "candidate_count": len(rankings[query.query_id]),
            "candidates": [
                {
                    "rank": rank,
                    "candidate_id": candidate_id,
                    "score": round(score_maps[query.query_id][candidate_id], 8),
                }
                for rank, candidate_id in enumerate(rankings[query.query_id], 1)
            ],
        }
        for query in queries
    ]
    write_jsonl(results_dir / "embedding_rankings.jsonl", ranking_rows)

    embedding_evaluations = _scope_evaluations(rankings, qrels, query_splits)
    ast_rankings = {
        "raw_ast": _load_ast_rankings("raw_ast"),
        "normalized_ast": _load_ast_rankings("normalized_ast"),
    }
    all_evaluations: dict[str, dict[str, dict[str, EvaluationResult]]] = {
        "raw_ast": _scope_evaluations(ast_rankings["raw_ast"], qrels, query_splits),
        "normalized_ast": _scope_evaluations(
            ast_rankings["normalized_ast"], qrels, query_splits
        ),
        "codet5p_embedding": embedding_evaluations,
    }
    comparison_rows = [
        _metric_row(method, scope, mode, all_evaluations[method][scope][mode])
        for method in ("raw_ast", "normalized_ast", "codet5p_embedding")
        for scope in SCOPES
        for mode in MODES
    ]
    _write_csv(results_dir / "ast_vs_embedding_comparison.csv", comparison_rows)
    embedding_rows = [row for row in comparison_rows if row["method"] == "codet5p_embedding"]
    _write_csv(results_dir / "embedding_metrics.csv", embedding_rows)

    special_pairs, legacy_probe_stats = _special_pair_analysis(
        adapter, functions, vector_by_id
    )
    (results_dir / "special_pair_analysis.json").write_text(
        json.dumps(special_pairs, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    sorted_latency = sorted(search_latencies)
    p95_index = min(len(sorted_latency) - 1, int(np.ceil(0.95 * len(sorted_latency))) - 1)
    result = {
        "experiment_id": "experiment_03_embedding_v1",
        "real_model_executed": True,
        "fake_adapter_used_for_results": False,
        "dataset": {
            "dataset_id": dataset_manifest["dataset_id"],
            "artifact_hashes": dataset_manifest["artifacts"],
            "function_count": len(functions),
            "query_count": len(queries),
            "qrel_count": len(qrels),
            "candidates_per_query": 119,
            "comparisons": len(queries) * 119,
        },
        "model_info": adapter.info.to_dict(),
        "model_artifact_revision": model_manifest["revision"],
        "smoke_test": dict(smoke_test),
        "cache": {
            "hit": cache_hit,
            "lookup_and_materialization_seconds": cache_seconds,
            "key": cache_key.to_dict(),
            "manifest": cache_manifest,
        },
        "encoding": {
            "encode_seconds_original_run": encode_seconds,
            "stats": encoding_stats,
            "vector_shape": list(vectors.shape),
            "norm_min": float(np.linalg.norm(vectors, axis=1).min()),
            "norm_max": float(np.linalg.norm(vectors, axis=1).max()),
            "all_finite": bool(np.isfinite(vectors).all()),
        },
        "search_latency_seconds": {
            "query_count": len(search_latencies),
            "mean": statistics.mean(search_latencies),
            "median": statistics.median(search_latencies),
            "p95": sorted_latency[p95_index],
            "min": min(search_latencies),
            "max": max(search_latencies),
        },
        "evaluation_policy": {
            "general_relevance": "equivalent + functionally_related positive; graded NDCG",
            "strict_equivalence": "only equivalent positive; binary NDCG",
            "test_tuning": False,
            "threshold_tuning": "not used; ranking metrics require no threshold",
        },
        "evaluations": {
            method: {
                scope: {mode: asdict(value) for mode, value in modes.items()}
                for scope, modes in scopes.items()
            }
            for method, scopes in all_evaluations.items()
        },
        "embedding_error_analysis": _error_analysis(rankings, score_maps, qrels),
        "special_pair_analysis": special_pairs,
        "legacy_probe_inference": legacy_probe_stats,
        "timings": {
            "total_experiment_seconds": time.perf_counter() - overall_started,
        },
        "artifacts": {
            "rankings": "embedding_rankings.jsonl",
            "embedding_metrics": "embedding_metrics.csv",
            "comparison": "ast_vs_embedding_comparison.csv",
            "special_pairs": "special_pair_analysis.json",
            "cache_manifest": "cache/embedding_cache_manifest.json",
            "cache_vectors": "cache/embeddings.npz",
        },
    }
    result = _round(result)
    (results_dir / "embedding_experiment_results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return result
