"""Experiment 04: embedding robustness and hybrid functional reranking."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import statistics
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_HF_CACHE = ROOT / ".runtime_cache" / "huggingface"
RUNTIME_HF_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("HF_HOME", str(RUNTIME_HF_CACHE))
os.environ.setdefault("HF_MODULES_CACHE", str(RUNTIME_HF_CACHE / "modules"))

import numpy as np

from .codet5p_adapter import CodeT5P110MEmbeddingAdapter, run_real_smoke_test
from .dataset import QrelRecord, load_validated_dataset, read_jsonl, validate_dataset, write_jsonl
from .embedding import exact_cosine_scores
from .embedding_experiment import EXPECTED_DATASET_ARTIFACTS, assert_frozen_dataset
from .evaluation import EvaluationResult, evaluate_rankings, rank_scores
from .expanded_benchmark import DEFAULT_OUTPUT as DEFAULT_DATASET
from .hybrid_retrieval import (
    bootstrap_metric_ci,
    candidate_recall,
    reciprocal_rank_fusion,
    select_weights_on_dev,
    weighted_rerank,
)
from .model_assets import CODET5P_REVISION, build_model_manifest, ensure_pinned_snapshot
from .source_transform import transform_source
from .static_features import extract_static_features, static_similarity


DEFAULT_RESULTS = ROOT / "results" / "experiment_04_hybrid_v1"
DEFAULT_MODEL_DIR = ROOT / "models" / "codet5p-110m-embedding" / CODET5P_REVISION
EXPERIMENT03_RESULTS = ROOT / "results" / "experiment_03_embedding_v1"
AST_RESULTS = ROOT / "results" / "experiment_02_expanded_v1"
SCOPES = ("all", "train", "dev", "test")
MODES = ("general_relevance", "strict_equivalence")
K_VALUES = (1, 3, 5)
CANDIDATE_K = 20
EXPECTED_EXPERIMENT03_HASHES = {
    "ast_vs_embedding_comparison.csv": "69b0ec0352bad5988d914bb6c302263a0ccc332ada6546b9279d5340396cc87a",
    "embedding_experiment_results.json": "ebb255a1de887b398e053ba9f5022042ea05fd00e9b04eef5d8a9dd3dcbb1837",
    "embedding_metrics.csv": "c0e80b4973bf42f537ec09127db633e54182377d468198bb5ce61ddf32aece6b",
    "embedding_pipeline_run.json": "d9a58a1a29710607e07bcb37771e30019ca861291b18d13521d77e669aecd7b0",
    "embedding_rankings.jsonl": "4e843e40e5f5f463c48b64d1433bdd5e73437eada5ee2f9833f9757a0c0ed9a2",
    "model_manifest.json": "1a125a5d6868dc45d114481cb61a276a1325915488413ece2d2d2e19633b933f",
    "real_model_smoke_test.json": "b376343c030b77f7a707cb26dc71fe8e0b787b5e18fd881fe28c2c17f62f40d9",
    "special_pair_analysis.json": "2332f4a63eaa605a7de4a52e9dc85e6696c3b51b4d5c82f1848b50b79539613d",
    "cache/embeddings.npz": "abdecca8632288c06f42359ab50aef2bddd4cc5e53e5fb264c370a9742f85789",
    "cache/embedding_cache_manifest.json": "0fb7e9f44d54e89c20422381ba82a39156282dfdc4c6aaa335137b35a7b77baa",
}
EXPECTED_AST_RESULT_HASHES = {
    "experiment_results.json": "ae9fb86761d43794ab52691bb87e89530a5a1c562ddf9c633a84cc32f700f70c",
    "functional_validation.json": "5dde37f14bb943eb034ab6771d5093db917b92357f57161b68bcd9656064f68d",
    "metrics.csv": "b0ce112c4bf19856530cfc942dab74a402e8dfcc728fdcc4a1a53fb812e03b2f",
    "normalized_ast_full_rankings.jsonl": "4ce3cc2fa2efc166333fa90d456572f6796a544374bd0c038a43b80c4fc2fd9a",
    "pipeline_run.json": "de169a3af876299806e8c40718a79a81e907e0e74ac574e83f11bb8fb7c45f0d",
    "raw_ast_full_rankings.jsonl": "1400e62915f1fa076683c771693b81642eb9c0bffa3254f99e22075ddcb57b59",
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_frozen_experiment03() -> dict[str, str]:
    actual = {name: _sha(EXPERIMENT03_RESULTS / name) for name in EXPECTED_EXPERIMENT03_HASHES}
    if actual != EXPECTED_EXPERIMENT03_HASHES:
        differences = {name: value for name, value in actual.items() if value != EXPECTED_EXPERIMENT03_HASHES[name]}
        raise ValueError(f"Experiment 03 frozen artifact mismatch: {differences}")
    return actual


def assert_frozen_ast_results() -> dict[str, str]:
    actual = {name: _sha(AST_RESULTS / name) for name in EXPECTED_AST_RESULT_HASHES}
    if actual != EXPECTED_AST_RESULT_HASHES:
        raise ValueError("Experiment 02 AST result artifact mismatch")
    return actual


def _json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError("cannot write empty CSV")
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _round(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 8)
    if isinstance(value, dict):
        return {key: _round(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_round(item) for item in value]
    return value


def _load_ranking_scores(path: Path) -> tuple[dict[str, list[str]], dict[str, dict[str, float]]]:
    rankings: dict[str, list[str]] = {}
    scores: dict[str, dict[str, float]] = {}
    for _, row in read_jsonl(path):
        rankings[row["query_id"]] = [item["candidate_id"] for item in row["candidates"]]
        scores[row["query_id"]] = {item["candidate_id"]: float(item["score"]) for item in row["candidates"]}
    return rankings, scores


def _scope_evaluations(rankings: Mapping[str, Sequence[str]], qrels: Sequence[QrelRecord], splits: Mapping[str, str]) -> dict[str, dict[str, EvaluationResult]]:
    output: dict[str, dict[str, EvaluationResult]] = {}
    for scope in SCOPES:
        ids = {query_id for query_id, split in splits.items() if scope == "all" or split == scope}
        scoped_rankings = {query_id: ranking for query_id, ranking in rankings.items() if query_id in ids}
        scoped_qrels = [item for item in qrels if item.query_id in ids]
        output[scope] = {
            mode: evaluate_rankings(scoped_rankings, scoped_qrels, k_values=K_VALUES, judged_only=False, mode=mode)
            for mode in MODES
        }
    return output


def _metric_rows(methods: Mapping[str, Mapping[str, Mapping[str, EvaluationResult]]]) -> list[dict[str, Any]]:
    rows = []
    for method, scopes in methods.items():
        for scope, modes in scopes.items():
            for mode, result in modes.items():
                rows.append({
                    "method": method, "scope": scope, "mode": mode,
                    "query_count": result.evaluated_query_count,
                    "precision_at_1": result.precision_at_k[1], "precision_at_3": result.precision_at_k[3], "precision_at_5": result.precision_at_k[5],
                    "recall_at_1": result.recall_at_k[1], "recall_at_3": result.recall_at_k[3], "recall_at_5": result.recall_at_k[5],
                    "mrr": result.mrr, "ndcg_at_3": result.ndcg_at_k[3], "ndcg_at_5": result.ndcg_at_k[5],
                    "top1_false_positive_count": result.top1_false_positive_count,
                })
    return rows


def _rank_vectors(vectors: np.ndarray, function_ids: Sequence[str], queries: Sequence[Any]) -> tuple[dict[str, list[str]], dict[str, dict[str, float]]]:
    by_id = dict(zip(function_ids, vectors))
    rankings: dict[str, list[str]] = {}
    scores: dict[str, dict[str, float]] = {}
    for query in queries:
        candidate_ids = [item for item in function_ids if item != query.function_id]
        matrix = np.stack([by_id[item] for item in candidate_ids])
        query_scores = exact_cosine_scores(by_id[query.function_id], candidate_ids, matrix)
        rankings[query.query_id] = rank_scores(query_scores)
        scores[query.query_id] = query_scores
    return rankings, scores


def _load_original_vectors(function_ids: Sequence[str]) -> np.ndarray:
    with np.load(EXPERIMENT03_RESULTS / "cache" / "embeddings.npz", allow_pickle=False) as payload:
        cached_ids = payload["function_ids"].tolist()
        vectors = payload["vectors"].astype(np.float32)
    if cached_ids != list(function_ids):
        raise ValueError("Experiment 03 cache function order differs from frozen corpus")
    return vectors


def _variant_sources(functions: Sequence[Any], variant: str) -> tuple[list[str], list[dict[str, Any]]]:
    category_stems = {
        "numeric_operations": "validate_email",
        "min_max": "merge_dictionaries",
        "filtering": "factorial",
        "search": "normalize_text",
        "sorting": "count_characters",
        "set_list": "average_values",
        "dictionary": "palindrome",
        "text": "sort_values",
        "validation": "sum_values",
        "algorithms": "find_item",
    }
    sources, records = [], []
    for index, function in enumerate(functions):
        category = str(function.metadata.get("category", "unknown"))
        misleading = f"{category_stems.get(category, 'unrelated_operation')}_{index:03d}"
        transformed = transform_source(function.source_code, variant, misleading_name=misleading if variant == "misleading_function_name" else None)
        sources.append(transformed.source)
        records.append({
            "function_id": function.function_id, "variant": variant,
            "source_sha256": hashlib.sha256(transformed.source.encode()).hexdigest(),
            "changed": transformed.changed, "original_name": transformed.original_name,
            "transformed_name": transformed.transformed_name,
            "parameter_mapping": transformed.parameter_mapping, "edit_count": transformed.edit_count,
            "source_code": transformed.source,
        })
    return sources, records


def _ablation_analysis(rankings: Mapping[str, Sequence[str]], qrels: Sequence[QrelRecord]) -> dict[str, Any]:
    index = {(item.query_id, item.corpus_id): item for item in qrels}
    equivalent_ranks, hard_negative_ranks = [], []
    for query_id, ranking in rankings.items():
        for rank, candidate_id in enumerate(ranking, 1):
            item = index[(query_id, candidate_id)]
            if item.label == "equivalent":
                equivalent_ranks.append(rank)
            if item.metadata.get("hard_negative"):
                hard_negative_ranks.append(rank)
    return {
        "equivalent_count": len(equivalent_ranks), "equivalent_mean_rank": statistics.mean(equivalent_ranks),
        "equivalent_median_rank": statistics.median(equivalent_ranks), "equivalent_max_rank": max(equivalent_ranks),
        "hard_negative_count": len(hard_negative_ranks), "hard_negative_mean_rank": statistics.mean(hard_negative_ranks),
        "hard_negative_median_rank": statistics.median(hard_negative_ranks), "hard_negative_top5_count": sum(rank <= 5 for rank in hard_negative_ranks),
    }


def _static_score_maps(functions: Sequence[Any], queries: Sequence[Any], results_dir: Path) -> tuple[dict[str, dict[str, dict[str, float]]], dict[str, Any]]:
    started = time.perf_counter()
    features = {item.function_id: extract_static_features(item.source_code) for item in functions}
    write_jsonl(results_dir / "static_feature_manifest.jsonl", [
        {"function_id": item.function_id, "features": features[item.function_id].to_dict()} for item in functions
    ])
    channels = {name: {} for name in ("operator_api", "io_side_effect", "control_flow", "full_static")}
    unknown_total = 0
    comparison_count = 0
    for query in queries:
        for name in channels:
            channels[name][query.query_id] = {}
        for candidate in functions:
            if candidate.function_id == query.function_id:
                continue
            evidence = static_similarity(features[query.function_id], features[candidate.function_id])
            channels["operator_api"][query.query_id][candidate.function_id] = evidence.operator_api_score
            channels["io_side_effect"][query.query_id][candidate.function_id] = evidence.io_side_effect_score
            channels["control_flow"][query.query_id][candidate.function_id] = evidence.control_flow_score
            channels["full_static"][query.query_id][candidate.function_id] = evidence.full_static_score
            unknown_total += len(evidence.unknown_components)
            comparison_count += 1
    return channels, {
        "extraction_and_pair_scoring_seconds": time.perf_counter() - started,
        "function_count": len(functions), "comparison_count": comparison_count,
        "unknown_component_count": unknown_total,
        "claim": "ranking evidence only; not an equivalence proof",
    }


def _hard_negative_and_deltas(method_rankings: Mapping[str, Mapping[str, Sequence[str]]], qrels: Sequence[QrelRecord]) -> dict[str, Any]:
    qrel_index = {(item.query_id, item.corpus_id): item for item in qrels}
    baseline = method_rankings["embedding_only"]
    output: dict[str, Any] = {}
    for method, rankings in method_rankings.items():
        hard_ranks = []
        deltas = []
        for query_id, ranking in rankings.items():
            equivalent = {item.corpus_id for item in qrels if item.query_id == query_id and item.label == "equivalent"}
            first = min(ranking.index(item) + 1 for item in equivalent)
            base_first = min(baseline[query_id].index(item) + 1 for item in equivalent)
            delta = (1 / first) - (1 / base_first)
            deltas.append({"query_id": query_id, "baseline_first_equivalent_rank": base_first, "method_first_equivalent_rank": first, "reciprocal_rank_delta": delta})
            hard_ranks.extend(rank for rank, candidate in enumerate(ranking, 1) if qrel_index[(query_id, candidate)].metadata.get("hard_negative"))
        output[method] = {
            "hard_negative_mean_rank": statistics.mean(hard_ranks), "hard_negative_median_rank": statistics.median(hard_ranks),
            "hard_negative_top5_count": sum(rank <= 5 for rank in hard_ranks),
            "improved_query_count": sum(item["reciprocal_rank_delta"] > 0 for item in deltas),
            "regressed_query_count": sum(item["reciprocal_rank_delta"] < 0 for item in deltas),
            "unchanged_query_count": sum(item["reciprocal_rank_delta"] == 0 for item in deltas),
            "per_query": deltas,
        }
    return _round(output)


def _bootstrap(evaluations: Mapping[str, Mapping[str, Mapping[str, EvaluationResult]]]) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for method, scopes in evaluations.items():
        output[method] = {}
        for scope in ("all", "test"):
            strict = scopes[scope]["strict_equivalence"]
            output[method][scope] = {
                "strict_precision_at_1": bootstrap_metric_ci({qid: value.precision_at_k[1] for qid, value in strict.per_query.items()}),
                "strict_mrr": bootstrap_metric_ci({qid: value.reciprocal_rank for qid, value in strict.per_query.items()}),
                "strict_ndcg_at_5": bootstrap_metric_ci({qid: value.ndcg_at_k[5] for qid, value in strict.per_query.items()}),
            }
    return _round(output)


def run_pipeline(
    *, dataset_dir: Path = DEFAULT_DATASET, results_dir: Path = DEFAULT_RESULTS,
    model_dir: Path = DEFAULT_MODEL_DIR, batch_size: int = 8,
) -> dict[str, Any]:
    overall = time.perf_counter()
    results_dir.mkdir(parents=True, exist_ok=True)
    validation = validate_dataset(dataset_dir)
    validation.raise_for_errors()
    dataset_manifest = assert_frozen_dataset(dataset_dir)
    frozen_ast = assert_frozen_ast_results()
    frozen03 = assert_frozen_experiment03()
    functions, queries, qrels = load_validated_dataset(dataset_dir)
    function_ids = [item.function_id for item in functions]
    splits = {item.query_id: item.split for item in queries}
    freeze = {
        "dataset_artifacts": EXPECTED_DATASET_ARTIFACTS,
        "experiment02_ast_artifacts": frozen_ast,
        "experiment03_artifacts": frozen03,
        "model_revision": CODET5P_REVISION,
        "experiment01_02_03_modified": False,
    }
    _json(results_dir / "baseline_freeze_manifest.json", freeze)

    ensure_pinned_snapshot(model_dir, allow_download=False)
    model_manifest = build_model_manifest(model_dir)
    adapter = CodeT5P110MEmbeddingAdapter(model_dir, batch_size=batch_size, max_length=360, device="cpu")
    smoke = run_real_smoke_test(adapter)
    _json(results_dir / "real_model_smoke_test.json", smoke)

    original_vectors = _load_original_vectors(function_ids)
    variants = ("original", "function_name_normalized", "function_and_parameters_normalized", "misleading_function_name", "comments_docstrings_removed")
    ablation_rankings: dict[str, dict[str, list[str]]] = {}
    ablation_scores: dict[str, dict[str, dict[str, float]]] = {}
    ablation_evaluations: dict[str, dict[str, dict[str, EvaluationResult]]] = {}
    transformation_manifest: dict[str, Any] = {}
    encoding_costs: dict[str, Any] = {}
    original_rankings, original_scores = _rank_vectors(original_vectors, function_ids, queries)
    frozen_ranking, _ = _load_ranking_scores(EXPERIMENT03_RESULTS / "embedding_rankings.jsonl")
    if original_rankings != frozen_ranking:
        raise AssertionError("recomputed original embedding ranking differs from Experiment 03")
    for variant in variants:
        sources, records = _variant_sources(functions, variant)
        write_jsonl(results_dir / "transformed_sources" / f"{variant}.jsonl", records)
        corpus_hash = hashlib.sha256("\n".join(sources).encode()).hexdigest()
        if variant in {"original", "comments_docstrings_removed"} and sources == [item.source_code for item in functions]:
            vectors = original_vectors
            encode_seconds = 0.0
            original_encode_seconds = float(json.loads((EXPERIMENT03_RESULTS / "cache" / "embedding_cache_manifest.json").read_text(encoding="utf-8"))["extra"]["encode_seconds"])
            reused = True
            stats = {"source": "Experiment 03 frozen cache"}
        else:
            cache_dir = results_dir / "cache" / variant
            cache_dir.mkdir(parents=True, exist_ok=True)
            vector_path, manifest_path = cache_dir / "embeddings.npz", cache_dir / "manifest.json"
            cached_manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
            cache_valid = (
                vector_path.exists()
                and cached_manifest.get("corpus_sha256") == corpus_hash
                and cached_manifest.get("model_revision") == CODET5P_REVISION
                and cached_manifest.get("vector_sha256") == _sha(vector_path)
                and cached_manifest.get("cache_schema_version") == 2
            )
            if cache_valid:
                with np.load(vector_path, allow_pickle=False) as payload:
                    cached_ids = payload["function_ids"].tolist()
                    vectors = payload["vectors"].astype(np.float32)
                if cached_ids != list(function_ids) or vectors.shape != (len(function_ids), 256):
                    raise ValueError(f"invalid Experiment 04 cache contents for {variant}")
                encode_seconds = 0.0
                original_encode_seconds = float(cached_manifest["original_encode_seconds"])
                reused = True
                stats = dict(cached_manifest["encoding_stats"])
                stats["source"] = "Experiment 04 hash-validated cache"
            else:
                started = time.perf_counter()
                vectors = adapter.encode_batch(sources)
                encode_seconds = time.perf_counter() - started
                original_encode_seconds = encode_seconds
                reused = False
                stats = dict(adapter.last_run_stats)
                np.savez_compressed(vector_path, function_ids=np.asarray(function_ids, dtype=np.str_), vectors=vectors)
                _json(manifest_path, {
                    "cache_schema_version": 2,
                    "variant": variant, "corpus_sha256": corpus_hash, "model_revision": CODET5P_REVISION,
                    "vector_sha256": _sha(vector_path), "function_count": len(function_ids), "dimension": int(vectors.shape[1]),
                    "preprocessing": variant, "batch_size": batch_size, "max_length": 360,
                    "original_encode_seconds": encode_seconds, "encoding_stats": stats,
                })
        rankings, scores = _rank_vectors(vectors, function_ids, queries)
        ablation_rankings[variant], ablation_scores[variant] = rankings, scores
        ablation_evaluations[variant] = _scope_evaluations(rankings, qrels, splits)
        behavior_claim = (
            "unchanged source"
            if variant == "original"
            else "comments/docstrings removed and syntax checked; __doc__ introspection is outside the behavior claim"
            if variant == "comments_docstrings_removed"
            else "identifier-only transformation with recursive self-reference updates; syntax checked, not a general semantic proof"
        )
        transformation_manifest[variant] = {
            "changed_function_count": sum(record["changed"] for record in records),
            "corpus_sha256": corpus_hash, "behavior_claim": behavior_claim,
        }
        encoding_costs[variant] = {
            "current_run_encode_seconds": encode_seconds,
            "original_cache_miss_encode_seconds": original_encode_seconds,
            "cache_reused": reused,
            "stats": stats,
        }
    _json(results_dir / "transformation_manifest.json", transformation_manifest)
    _csv(results_dir / "name_ablation_metrics.csv", _metric_rows(ablation_evaluations))
    _json(results_dir / "name_ablation_analysis.json", {name: _ablation_analysis(ranking, qrels) for name, ranking in ablation_rankings.items()})
    write_jsonl(results_dir / "name_ablation_rankings.jsonl", [
        {
            "variant": variant, "query_id": query_id, "split": splits[query_id],
            "candidates": [
                {"rank": rank, "candidate_id": candidate, "score": ablation_scores[variant][query_id][candidate]}
                for rank, candidate in enumerate(ranking, 1)
            ],
        }
        for variant, rankings in ablation_rankings.items()
        for query_id, ranking in rankings.items()
    ])

    static_channels, static_stats = _static_score_maps(functions, queries, results_dir)
    raw_rankings, raw_scores = _load_ranking_scores(AST_RESULTS / "raw_ast_full_rankings.jsonl")
    normalized_rankings, normalized_scores = _load_ranking_scores(AST_RESULTS / "normalized_ast_full_rankings.jsonl")
    embedding_scores = {query_id: {candidate: (score + 1.0) / 2.0 for candidate, score in scores.items()} for query_id, scores in original_scores.items()}
    ast_scores = {query_id: {candidate: (raw_scores[query_id][candidate] + normalized_scores[query_id][candidate]) / 2.0 for candidate in raw_scores[query_id]} for query_id in raw_scores}
    channel_sets = {
        "embedding_ast_weighted": {"embedding": embedding_scores, "ast": ast_scores},
        "embedding_operator_api_weighted": {"embedding": embedding_scores, "operator_api": static_channels["operator_api"]},
        "embedding_io_side_effect_weighted": {"embedding": embedding_scores, "io_side_effect": static_channels["io_side_effect"]},
        "full_hybrid_weighted": {"embedding": embedding_scores, "ast": ast_scores, "operator_api": static_channels["operator_api"], "io_side_effect": static_channels["io_side_effect"]},
    }
    config_sets = {
        name: {
            f"embedding_{alpha}": {channel: (alpha if channel == "embedding" else (1.0 - alpha) / (len(channels) - 1)) for channel in channels}
            for alpha in (0.5, 0.65, 0.8, 0.9)
        }
        for name, channels in channel_sets.items()
    }
    selected: dict[str, Any] = {}
    hybrid_rankings: dict[str, dict[str, list[str]]] = {
        "embedding_only": original_rankings, "raw_ast_only": raw_rankings, "normalized_ast_only": normalized_rankings,
    }
    latencies: dict[str, Any] = {}
    for method, channels in channel_sets.items():
        best, trials = select_weights_on_dev(original_rankings, channels, config_sets[method], qrels, splits, candidate_k=CANDIDATE_K)
        result = weighted_rerank(original_rankings, channels, config_sets[method][best], candidate_k=CANDIDATE_K)
        hybrid_rankings[method] = result.rankings
        selected[method] = {"selected_configuration": best, "weights": config_sets[method][best], "dev_trials": trials, "test_used_for_selection": False}
        latencies[method] = {"mean_seconds": statistics.mean(result.latency_seconds), "p95_seconds": sorted(result.latency_seconds)[int(.95 * len(result.latency_seconds)) - 1]}
        rrf_method = method.replace("_weighted", "_rrf")
        rrf = reciprocal_rank_fusion(original_rankings, channels, candidate_k=CANDIDATE_K, rrf_k=60)
        hybrid_rankings[rrf_method] = rrf.rankings
        latencies[rrf_method] = {"mean_seconds": statistics.mean(rrf.latency_seconds), "p95_seconds": sorted(rrf.latency_seconds)[int(.95 * len(rrf.latency_seconds)) - 1]}
    _json(results_dir / "dev_weight_selection.json", selected)

    evaluations = {method: _scope_evaluations(rankings, qrels, splits) for method, rankings in hybrid_rankings.items()}
    _csv(results_dir / "hybrid_metrics.csv", _metric_rows(evaluations))
    recall_rows = []
    for mode in MODES:
        recall_rows.extend(candidate_recall(original_rankings, qrels, mode=mode))
    _csv(results_dir / "candidate_recall.csv", recall_rows)
    analyses = _hard_negative_and_deltas(hybrid_rankings, qrels)
    _json(results_dir / "hybrid_error_analysis.json", analyses)
    bootstrap = _bootstrap(evaluations)
    _json(results_dir / "bootstrap_confidence_intervals.json", bootstrap)
    write_jsonl(results_dir / "hybrid_rankings.jsonl", [
        {"method": method, "query_id": query_id, "split": splits[query_id], "candidates": [{"rank": rank, "candidate_id": candidate} for rank, candidate in enumerate(ranking, 1)]}
        for method, rankings in hybrid_rankings.items() for query_id, ranking in rankings.items()
    ])

    result = _round({
        "experiment_id": "experiment_04_hybrid_v1", "status": "passed", "real_model_executed": True,
        "fake_adapter_used_for_results": False, "dataset": {"function_count": len(functions), "query_count": len(queries), "qrel_count": len(qrels), "manifest": dataset_manifest},
        "model": {"revision": CODET5P_REVISION, "manifest": model_manifest, "smoke": smoke, "cache_environment": {"HF_HOME": os.environ["HF_HOME"], "HF_MODULES_CACHE": os.environ["HF_MODULES_CACHE"]}},
        "ablation_encoding_costs": encoding_costs, "static_feature_stats": static_stats,
        "retrieval_policy": {"retriever": "frozen CodeT5+ exact cosine", "candidate_k": CANDIDATE_K, "candidate_recall_k": [5, 10, 20, 50], "full_corpus_size_excluding_self": 119},
        "selection_policy": {"weights": "development split only", "test_used_for_tuning": False, "primary": "strict MRR", "tie_breakers": ["strict P@1", "general NDCG@5", "configuration ID"]},
        "reranking_latency": latencies, "evaluations": {method: {scope: {mode: asdict(value) for mode, value in modes.items()} for scope, modes in scopes.items()} for method, scopes in evaluations.items()},
        "hard_negative_and_query_deltas": analyses, "bootstrap": bootstrap,
        "real_holdout": {"executed": False, "reason": "No independently sourced, license-verified and human-annotated holdout was available; no metric was invented."},
        "limitations": ["Static evidence is heuristic and cannot prove equivalence.", "Synthetic expanded-v1 remains the only evaluated corpus.", "Reranking cannot recover an equivalent function absent from the embedding Top-20 candidate set."],
        "total_duration_seconds": time.perf_counter() - overall,
    })
    _json(results_dir / "experiment_results.json", result)
    pipeline = {
        "pipeline": "Frozen Dataset/Artifacts -> Pinned CodeT5+ Smoke -> Name Ablations -> Embedding Top-K Retrieval -> Static Evidence -> Dev-only Weighted/RRF Reranking -> Evaluation/Bootstrap",
        "status": "passed", "results_dir": str(results_dir.resolve()), "total_duration_seconds": result["total_duration_seconds"],
        "result_files": sorted(str(path.resolve()) for path in results_dir.rglob("*") if path.is_file()),
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
    }
    _json(results_dir / "pipeline_run.json", pipeline)
    print(json.dumps(_round(pipeline), ensure_ascii=False, indent=2, sort_keys=True))
    print(f"Pipeline result: {(results_dir / 'pipeline_run.json').resolve()}")
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args(argv)
    run_pipeline(dataset_dir=args.dataset, results_dir=args.results, model_dir=args.model_dir, batch_size=args.batch_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
