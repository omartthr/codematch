"""Run full-corpus raw/normalized AST retrieval on Experiment 02 expanded data."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping, Sequence

from .dataset import QrelRecord, load_validated_dataset, validate_dataset, write_jsonl
from .evaluation import EvaluationResult, evaluate_rankings, rank_scores
from .expanded_benchmark import DEFAULT_OUTPUT
from .experiment import run_experiment as run_legacy_experiment
from .normalizer import normalized_ast
from .parser import parse_python
from .similarity import sequence_similarity, structural_similarity


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULTS = ROOT / "results" / "experiment_02_expanded_v1"
METHODS = ("raw_ast", "normalized_ast")
MODES = ("general_relevance", "strict_equivalence")
K_VALUES = (1, 3, 5)


def _round_floats(value: Any, digits: int = 8) -> Any:
    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, dict):
        return {key: _round_floats(item, digits) for key, item in value.items()}
    if isinstance(value, list):
        return [_round_floats(item, digits) for item in value]
    if isinstance(value, tuple):
        return [_round_floats(item, digits) for item in value]
    return value


def _evaluation_dict(result: EvaluationResult) -> dict[str, Any]:
    return _round_floats(asdict(result))


def _write_rankings(
    path: Path,
    rankings: Mapping[str, Sequence[str]],
    scores: Mapping[str, Mapping[str, float]],
    query_functions: Mapping[str, str],
) -> None:
    rows = []
    for query_id in sorted(rankings):
        rows.append(
            {
                "query_id": query_id,
                "query_function_id": query_functions[query_id],
                "candidate_count": len(rankings[query_id]),
                "candidates": [
                    {
                        "rank": rank,
                        "candidate_id": candidate_id,
                        "score": round(float(scores[query_id][candidate_id]), 8),
                    }
                    for rank, candidate_id in enumerate(rankings[query_id], 1)
                ],
            }
        )
    write_jsonl(path, rows)


def _qrel_index(qrels: Sequence[QrelRecord]) -> dict[tuple[str, str], QrelRecord]:
    return {(item.query_id, item.corpus_id): item for item in qrels}


def _error_analysis(
    rankings: Mapping[str, Sequence[str]],
    scores: Mapping[str, Mapping[str, float]],
    qrels: Sequence[QrelRecord],
) -> dict[str, Any]:
    judgements = _qrel_index(qrels)
    false_positives: list[dict[str, Any]] = []
    false_negatives: list[dict[str, Any]] = []
    hard_negative_ranks: list[int] = []
    hard_negative_examples: list[dict[str, Any]] = []
    successful_top1: list[dict[str, Any]] = []
    for query_id, ranking in rankings.items():
        top = ranking[0]
        top_qrel = judgements[(query_id, top)]
        if top_qrel.label == "equivalent":
            successful_top1.append(
                {
                    "query_id": query_id,
                    "candidate_id": top,
                    "score": scores[query_id][top],
                }
            )
        else:
            false_positives.append(
                {
                    "query_id": query_id,
                    "candidate_id": top,
                    "label": top_qrel.label,
                    "score": scores[query_id][top],
                    "hard_negative": bool(top_qrel.metadata.get("hard_negative")),
                    "mismatch_type": top_qrel.metadata.get("mismatch_type"),
                }
            )
        top_five = set(ranking[:5])
        for qrel in qrels:
            if qrel.query_id == query_id and qrel.label == "equivalent" and qrel.corpus_id not in top_five:
                false_negatives.append(
                    {
                        "query_id": query_id,
                        "candidate_id": qrel.corpus_id,
                        "rank": ranking.index(qrel.corpus_id) + 1,
                        "score": scores[query_id][qrel.corpus_id],
                    }
                )
        for rank, candidate_id in enumerate(ranking, 1):
            qrel = judgements[(query_id, candidate_id)]
            if qrel.metadata.get("hard_negative"):
                hard_negative_ranks.append(rank)
                hard_negative_examples.append(
                    {
                        "query_id": query_id,
                        "candidate_id": candidate_id,
                        "rank": rank,
                        "score": scores[query_id][candidate_id],
                        "mismatch_type": qrel.metadata.get("mismatch_type"),
                    }
                )
    hard_negative_examples.sort(key=lambda row: (row["rank"], row["query_id"], row["candidate_id"]))
    return _round_floats(
        {
            "strict_top1_success_count": len(successful_top1),
            "strict_top1_false_positive_count": len(false_positives),
            "equivalent_false_negative_at_5_count": len(false_negatives),
            "successful_top1_examples": successful_top1,
            "top1_false_positives": false_positives,
            "equivalent_false_negatives_at_5": false_negatives,
            "hard_negative_count": len(hard_negative_ranks),
            "hard_negative_mean_rank": statistics.mean(hard_negative_ranks),
            "hard_negative_median_rank": statistics.median(hard_negative_ranks),
            "highest_ranked_hard_negatives": hard_negative_examples[:20],
        }
    )


def _legacy_critical_pairs() -> list[dict[str, Any]]:
    wanted = {
        ("add", "subtract"),
        ("sum_builtin", "sum_loop"),
        ("max_builtin", "max_loop"),
        ("linear_search", "contains_value"),
    }
    return [
        {
            "function_a": row["function_a"],
            "function_b": row["function_b"],
            "expected": row["expected"],
            "raw_ast_similarity": row["raw_ast_similarity"],
            "normalized_ast_similarity": row["normalized_ast_similarity"],
            "assumptions": row["assumptions"],
        }
        for row in run_legacy_experiment()
        if (str(row["function_a"]), str(row["function_b"])) in wanted
    ]


def _write_metrics_csv(path: Path, evaluations: Mapping[str, Mapping[str, EvaluationResult]]) -> None:
    fieldnames = [
        "method", "mode", "ndcg_kind", "query_count", "mrr",
        "precision_at_1", "precision_at_3", "precision_at_5",
        "recall_at_1", "recall_at_3", "recall_at_5",
        "ndcg_at_3", "ndcg_at_5", "top1_false_positive_count",
        "top1_false_positive_rate",
    ]
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for method in METHODS:
            for mode in MODES:
                item = evaluations[method][mode]
                writer.writerow(
                    {
                        "method": method,
                        "mode": mode,
                        "ndcg_kind": item.ndcg_kind,
                        "query_count": item.evaluated_query_count,
                        "mrr": item.mrr,
                        "precision_at_1": item.precision_at_k[1],
                        "precision_at_3": item.precision_at_k[3],
                        "precision_at_5": item.precision_at_k[5],
                        "recall_at_1": item.recall_at_k[1],
                        "recall_at_3": item.recall_at_k[3],
                        "recall_at_5": item.recall_at_k[5],
                        "ndcg_at_3": item.ndcg_at_k[3],
                        "ndcg_at_5": item.ndcg_at_k[5],
                        "top1_false_positive_count": item.top1_false_positive_count,
                        "top1_false_positive_rate": item.top1_false_positive_rate,
                    }
                )


def run_experiment(
    dataset_dir: Path = DEFAULT_OUTPUT,
    results_dir: Path = DEFAULT_RESULTS,
) -> dict[str, Any]:
    overall_started = time.perf_counter()
    validation = validate_dataset(dataset_dir)
    validation.raise_for_errors()
    functions, queries, qrels = load_validated_dataset(dataset_dir)
    by_id = {item.function_id: item for item in functions}

    parse_started = time.perf_counter()
    parsed = {item.function_id: parse_python(item.source_code) for item in functions}
    function_nodes = {
        function_id: module.functions[0] for function_id, module in parsed.items()
    }
    normalized_nodes = {
        function_id: normalized_ast(function_nodes[function_id], module.source)
        for function_id, module in parsed.items()
    }
    parse_seconds = time.perf_counter() - parse_started

    score_maps: dict[str, dict[str, dict[str, float]]] = {
        method: {} for method in METHODS
    }
    ranking_seconds: dict[str, float] = {}
    query_functions = {query.query_id: query.function_id for query in queries}
    for method in METHODS:
        started = time.perf_counter()
        for query in queries:
            left_id = query.function_id
            scores: dict[str, float] = {}
            for candidate in functions:
                right_id = candidate.function_id
                if right_id == left_id:
                    continue
                if method == "raw_ast":
                    score = sequence_similarity(
                        function_nodes[left_id].node_types,
                        function_nodes[right_id].node_types,
                    )
                else:
                    score = structural_similarity(
                        normalized_nodes[left_id], normalized_nodes[right_id]
                    )
                scores[right_id] = score
            score_maps[method][query.query_id] = scores
        ranking_seconds[method] = time.perf_counter() - started

    rankings = {
        method: {
            query_id: rank_scores(scores)
            for query_id, scores in score_maps[method].items()
        }
        for method in METHODS
    }
    for method in METHODS:
        if any(len(items) != len(functions) - 1 for items in rankings[method].values()):
            raise AssertionError("full-corpus ranking is incomplete")

    evaluation_started = time.perf_counter()
    evaluations: dict[str, dict[str, EvaluationResult]] = {
        method: {
            mode: evaluate_rankings(
                rankings[method], qrels, k_values=K_VALUES, judged_only=False, mode=mode
            )
            for mode in MODES
        }
        for method in METHODS
    }
    evaluation_seconds = time.perf_counter() - evaluation_started

    results_dir.mkdir(parents=True, exist_ok=True)
    for method in METHODS:
        _write_rankings(
            results_dir / f"{method}_full_rankings.jsonl",
            rankings[method], score_maps[method], query_functions,
        )
    _write_metrics_csv(results_dir / "metrics.csv", evaluations)

    comparison_count = len(queries) * (len(functions) - 1)
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    result = {
        "experiment_id": "experiment_02_expanded_v1_ast_full_corpus",
        "dataset_id": manifest["dataset_id"],
        "engine": {
            "raw_ast": "codematch.similarity.sequence_similarity",
            "normalized_ast": "codematch.similarity.structural_similarity",
            "parser": "codematch.parser.parse_python (Tree-sitter Python)",
            "embedding_model_used": False,
            "semantic_equivalence_claimed": False,
        },
        "dataset": {
            "function_count": len(functions),
            "query_count": len(queries),
            "qrel_count": len(qrels),
            "candidate_count_per_query": len(functions) - 1,
            "comparison_count_per_method": comparison_count,
            "ranking_coverage": comparison_count,
            "judgement_coverage": len(qrels),
            "fully_ranked": True,
            "fully_labelled_except_self": len(qrels) == comparison_count,
            "validation_counts": validation.counts,
        },
        "evaluation_policy": {
            "general_relevance": "equivalent and functionally_related are positive; graded NDCG",
            "strict_equivalence": "only equivalent is positive; binary NDCG",
            "unknown": "excluded before ranks and metrics are calculated",
            "unjudged": "retained as negative only because judged_only=False; this dataset has none",
            "k_values": list(K_VALUES),
        },
        "evaluations": {
            method: {mode: _evaluation_dict(result) for mode, result in modes.items()}
            for method, modes in evaluations.items()
        },
        "error_analysis": {
            method: _error_analysis(rankings[method], score_maps[method], qrels)
            for method in METHODS
        },
        "legacy_sanity_critical_pairs": _legacy_critical_pairs(),
        "timings": {
            "parse_and_normalize_seconds": parse_seconds,
            "raw_ast_ranking_seconds": ranking_seconds["raw_ast"],
            "normalized_ast_ranking_seconds": ranking_seconds["normalized_ast"],
            "evaluation_seconds": evaluation_seconds,
            "total_seconds": time.perf_counter() - overall_started,
            "raw_seconds_per_comparison": ranking_seconds["raw_ast"] / comparison_count,
            "normalized_seconds_per_comparison": ranking_seconds["normalized_ast"] / comparison_count,
        },
        "artifacts": {
            "raw_rankings": "raw_ast_full_rankings.jsonl",
            "normalized_rankings": "normalized_ast_full_rankings.jsonl",
            "metrics_csv": "metrics.csv",
            "functional_validation": "functional_validation.json",
        },
    }
    result = _round_floats(result)
    output_path = results_dir / "experiment_results.json"
    output_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    args = parser.parse_args(argv)
    result = run_experiment(args.dataset, args.results)
    summary = {
        method: {
            mode: {
                "mrr": result["evaluations"][method][mode]["mrr"],
                "p@1": result["evaluations"][method][mode]["precision_at_k"][1],
                "r@5": result["evaluations"][method][mode]["recall_at_k"][5],
                "ndcg@5": result["evaluations"][method][mode]["ndcg_at_k"][5],
            }
            for mode in MODES
        }
        for method in METHODS
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    print(f"Results: {(args.results / 'experiment_results.json').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
