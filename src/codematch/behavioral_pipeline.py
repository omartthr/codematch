"""Experiment 05 Phase 1 behavioral compatibility pipeline."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping, Sequence

from .behavioral_cases import BehavioralCaseFactory
from .behavioral_comparison import BehavioralCompatibilityEngine, ComparisonPolicy
from .behavioral_contracts import deterministic_json
from .behavioral_registry import FixtureRegistry
from .behavioral_runner import BehavioralExecutionPolicy, BehavioralRunner
from .dataset import load_validated_dataset, read_jsonl, validate_dataset, write_jsonl
from .embedding_experiment import assert_frozen_dataset
from .experiment04_hybrid_pipeline import assert_frozen_ast_results, assert_frozen_experiment03
from .expanded_benchmark import DEFAULT_OUTPUT as DEFAULT_DATASET


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULTS = ROOT / "results" / "experiment_05_behavioral_v1"
EMBEDDING_RANKINGS = ROOT / "results" / "experiment_03_embedding_v1" / "embedding_rankings.jsonl"
TOP_K = 10


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _snapshot_previous_artifacts(results_dir: Path) -> dict[str, str]:
    roots = (ROOT / "datasets" / "experiment_01", ROOT / "datasets" / "experiment_02", ROOT / "results")
    snapshot: dict[str, str] = {}
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or results_dir in path.parents:
                continue
            relative = path.relative_to(ROOT).as_posix()
            snapshot[relative] = _sha(path)
    return dict(sorted(snapshot.items()))


def _load_top10() -> tuple[dict[str, list[str]], dict[str, dict[str, float]]]:
    rankings: dict[str, list[str]] = {}
    scores: dict[str, dict[str, float]] = {}
    for _, row in read_jsonl(EMBEDDING_RANKINGS):
        candidates = row["candidates"][:TOP_K]
        rankings[row["query_id"]] = [item["candidate_id"] for item in candidates]
        scores[row["query_id"]] = {
            item["candidate_id"]: float(item["score"]) for item in candidates
        }
    return rankings, scores


def _strict_top10_recall(rankings: Mapping[str, Sequence[str]], qrels: Sequence[Any]) -> float:
    positives: dict[str, set[str]] = {}
    for item in qrels:
        if item.label == "equivalent":
            positives.setdefault(item.query_id, set()).add(item.corpus_id)
    recalls = [
        len(set(rankings[query_id]) & expected) / len(expected)
        for query_id, expected in positives.items()
    ]
    return sum(recalls) / len(recalls)


def _metrics(
    pair_rows: Sequence[Mapping[str, Any]],
    qrels: Sequence[Any],
    *,
    query_count: int,
) -> dict[str, Any]:
    qrel_index = {(item.query_id, item.corpus_id): item for item in qrels}
    statuses: dict[str, int] = {}
    for row in pair_rows:
        statuses[row["behavioral_status"]] = statuses.get(row["behavioral_status"], 0) + 1
    executed_statuses = {"compatible_on_tested_inputs", "incompatible", "execution_error"}
    executed = [row for row in pair_rows if row["behavioral_status"] in executed_statuses]
    reliable = [
        row for row in pair_rows
        if row["behavioral_status"] in {"compatible_on_tested_inputs", "incompatible"}
    ]
    predicted_compatible = [
        row for row in reliable if row["behavioral_status"] == "compatible_on_tested_inputs"
    ]
    false_acceptance = []
    false_rejection = []
    true_acceptance = []
    incompatible_ground_truth = []
    detected_counterexamples = []
    hard_negative_ground_truth = []
    hard_negative_detected = []
    for row in reliable:
        qrel = qrel_index[(row["query_id"], row["candidate_id"])]
        truth_compatible = qrel.label == "equivalent"
        predicted = row["behavioral_status"] == "compatible_on_tested_inputs"
        if predicted and truth_compatible:
            true_acceptance.append(row)
        elif predicted and not truth_compatible:
            false_acceptance.append(row)
        elif not predicted and truth_compatible:
            false_rejection.append(row)
        if not truth_compatible:
            incompatible_ground_truth.append(row)
            if not predicted:
                detected_counterexamples.append(row)
        if qrel.metadata.get("hard_negative"):
            hard_negative_ground_truth.append(row)
            if not predicted:
                hard_negative_detected.append(row)
    retrieved = len(pair_rows)
    eligible = sum(bool(row["eligible"]) for row in pair_rows)
    precision = len(true_acceptance) / len(predicted_compatible) if predicted_compatible else 0.0
    return {
        "definitions": {
            "top10_candidate_recall": "macro fraction of strict-equivalent qrels present in frozen embedding Top-10",
            "execution_eligibility_rate": "trusted and v1 domain/arity-compatible candidates divided by all retrieved candidates",
            "counterexample_detection_rate": "reliably classified non-equivalent retrieved pairs marked incompatible",
            "false_acceptance": "non-equivalent qrel classified compatible_on_tested_inputs",
            "false_rejection": "equivalent qrel classified incompatible",
            "behavioral_precision_on_tested_cases": "equivalent qrels among reliable compatible_on_tested_inputs predictions",
            "exclusions": "blocked, insufficient-evidence, and execution-error results are not compatibility negatives and are excluded from precision/error denominators",
        },
        "query_count": query_count,
        "retrieved_candidate_count": retrieved,
        "retrieved_candidates_per_query": TOP_K,
        "execution_eligible_candidate_count": eligible,
        "execution_eligibility_rate": eligible / retrieved if retrieved else 0.0,
        "executed_candidate_count": len(executed),
        "reliable_classified_candidate_count": len(reliable),
        "compatible_candidate_count": statuses.get("compatible_on_tested_inputs", 0),
        "incompatible_candidate_count": statuses.get("incompatible", 0),
        "blocked_candidate_count": statuses.get("execution_blocked", 0),
        "insufficient_evidence_count": statuses.get("insufficient_evidence", 0),
        "execution_error_count": statuses.get("execution_error", 0),
        "behavioral_comparison_case_count": sum(int(row["tested_case_count"]) for row in pair_rows),
        "failed_behavioral_case_count": sum(int(row["failed_case_count"]) for row in pair_rows),
        "counterexample_count": sum(int(row["counterexample_count"]) for row in pair_rows),
        "incompatible_ground_truth_reliable_count": len(incompatible_ground_truth),
        "counterexample_detection_count": len(detected_counterexamples),
        "counterexample_detection_rate": (
            len(detected_counterexamples) / len(incompatible_ground_truth)
            if incompatible_ground_truth else 0.0
        ),
        "hard_negative_reliable_count": len(hard_negative_ground_truth),
        "hard_negative_detection_count": len(hard_negative_detected),
        "hard_negative_detection_rate": (
            len(hard_negative_detected) / len(hard_negative_ground_truth)
            if hard_negative_ground_truth else 0.0
        ),
        "false_acceptance_count": len(false_acceptance),
        "false_rejection_count": len(false_rejection),
        "true_acceptance_count": len(true_acceptance),
        "behavioral_precision_on_tested_cases": precision,
        "status_counts": dict(sorted(statuses.items())),
        "false_acceptance_pairs": [
            {"query_id": row["query_id"], "candidate_id": row["candidate_id"]}
            for row in false_acceptance
        ],
        "false_rejection_pairs": [
            {"query_id": row["query_id"], "candidate_id": row["candidate_id"]}
            for row in false_rejection
        ],
    }


def run_pipeline(
    *,
    dataset_dir: Path = DEFAULT_DATASET,
    results_dir: Path = DEFAULT_RESULTS,
    timeout_seconds: float = 2.0,
) -> dict[str, Any]:
    results_dir = results_dir.resolve()
    before = _snapshot_previous_artifacts(results_dir)
    validation = validate_dataset(dataset_dir)
    validation.raise_for_errors()
    dataset_manifest = assert_frozen_dataset(dataset_dir)
    ast_hashes = assert_frozen_ast_results()
    experiment03_hashes = assert_frozen_experiment03()
    functions, queries, qrels = load_validated_dataset(dataset_dir)
    by_id = {item.function_id: item for item in functions}
    query_by_id = {item.query_id: item for item in queries}
    rankings, scores = _load_top10()
    if set(rankings) != set(query_by_id):
        raise ValueError("frozen embedding rankings do not match query set")

    registry = FixtureRegistry(dataset_dir)
    execution_policy = BehavioralExecutionPolicy(timeout_seconds=timeout_seconds)
    comparison_policy = ComparisonPolicy()
    runner = BehavioralRunner(registry=registry, policy=execution_policy)
    engine = BehavioralCompatibilityEngine(runner=runner, policy=comparison_policy)
    factory = BehavioralCaseFactory(functions, dataset_dir=dataset_dir)

    case_rows: list[dict[str, Any]] = []
    pair_rows: list[dict[str, Any]] = []
    execution_rows: list[dict[str, Any]] = []
    counterexamples: list[dict[str, Any]] = []
    for query_id in sorted(rankings):
        query = query_by_id[query_id]
        for rank, candidate_id in enumerate(rankings[query_id], 1):
            trusted = registry.is_allowed(query.function_id) and registry.is_allowed(candidate_id)
            contract_eligible, eligibility_reason = factory.eligibility(query.function_id, candidate_id)
            eligible = trusted and contract_eligible
            cases = factory.make_cases(query.function_id, candidate_id) if eligible else ()
            case_rows.extend(case.to_dict() for case in cases)
            result = engine.compare_pair(query.function_id, candidate_id, cases)
            pair_counterexamples = [
                comparison.counterexample
                for comparison in result.comparisons
                if comparison.counterexample is not None
            ]
            for comparison in result.comparisons:
                execution_rows.append({
                    "query_id": query_id,
                    "candidate_id": candidate_id,
                    "case_id": comparison.case_id,
                    "case_status": comparison.status,
                    "differences": list(comparison.differences),
                    "query_result": comparison.query_result.to_dict(),
                    "candidate_result": comparison.candidate_result.to_dict(),
                })
            for item in pair_counterexamples:
                counterexamples.append({
                    "query_id": query_id,
                    "query_function_id": query.function_id,
                    "candidate_id": candidate_id,
                    "embedding_rank": rank,
                    "embedding_similarity": scores[query_id][candidate_id],
                    **dict(item),
                })
            candidate = by_id[candidate_id]
            pair_rows.append({
                "query_id": query_id,
                "query_function_id": query.function_id,
                "candidate_id": candidate_id,
                "embedding_rank": rank,
                "embedding_similarity": scores[query_id][candidate_id],
                "retrieval_method": "frozen_experiment03_codet5p_exact_cosine",
                "trusted": trusted,
                "eligible": eligible,
                "eligibility_reason": eligibility_reason if trusted else "registry_default_deny",
                "query_family_id": by_id[query.function_id].family_id,
                "candidate_family_id": candidate.family_id,
                "behavioral_status": result.classification,
                "tested_case_count": result.tested_case_count,
                "failed_case_count": result.failed_case_count,
                "counterexample_count": len(pair_counterexamples),
                "behavioral_result": result.to_dict(),
            })

    metrics = _metrics(pair_rows, qrels, query_count=len(queries))
    metrics["top10_strict_candidate_recall"] = _strict_top10_recall(rankings, qrels)
    if metrics["reliable_classified_candidate_count"] == 0:
        raise RuntimeError(
            "behavioral pipeline produced no reliable compatible/incompatible classifications"
        )
    results_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(results_dir / "behavioral_cases.jsonl", case_rows)
    write_jsonl(results_dir / "execution_results.jsonl", execution_rows)
    write_jsonl(results_dir / "behavioral_results.jsonl", pair_rows)
    write_jsonl(results_dir / "counterexamples.jsonl", counterexamples)
    _json(results_dir / "metrics.json", metrics)
    security_policy = {
        "default_deny": True,
        "trusted_sources": ["one fixed expanded-v1 local fixture artifact", "code-defined unit fixtures"],
        "untrusted_execution": False,
        "registry_entry_count": len(registry.entries()),
        "production_fixture_count": len(functions),
        "worker": "CodeMatch-owned short-lived Python process with JSON stdin/stdout",
        "timeout_seconds_per_case_pair": timeout_seconds,
        "source_or_module_path_from_json": False,
        "pickle_or_eval_for_inputs": False,
        "fixed_fixture_loading": (
            "The worker compiles only the exact SHA-pinned local functions.py after AST checks "
            "with restricted builtins. No caller-controlled source/path reaches compilation."
        ),
        "sandbox_claim": False,
        "limitations": [
            "A process boundary and timeout are not an OS/container sandbox.",
            "Filesystem, network, child-process and CPU/RAM restrictions are not implemented.",
            "Therefore personal, adaptive and external repository code remains blocked.",
        ],
        "execution_policy": asdict(execution_policy),
        "comparison_policy": comparison_policy.to_dict(),
    }
    _json(results_dir / "security_policy.json", security_policy)

    after = _snapshot_previous_artifacts(results_dir)
    if before != after:
        changed = sorted(set(before) | set(after))
        changed = [name for name in changed if before.get(name) != after.get(name)]
        raise AssertionError(f"previous experiment artifacts changed: {changed}")
    freeze = {
        "dataset_manifest": dataset_manifest,
        "experiment02_ast_hashes": ast_hashes,
        "experiment03_hashes": experiment03_hashes,
        "previous_artifact_count": len(before),
        "previous_artifacts_unchanged_after_run": True,
        "previous_artifact_hashes": before,
    }
    _json(results_dir / "baseline_freeze_manifest.json", freeze)
    result = {
        "experiment_id": "experiment_05_behavioral_v1",
        "phase": "Behavioral Compatibility Engine v1",
        "status": "passed",
        "performance_benchmark_engine_implemented": False,
        "model_inference_executed": False,
        "embedding_source": "frozen Experiment 03 ranking and similarity artifact",
        "codematch_runtime_generated_results": True,
        "dataset": {
            "dataset_id": dataset_manifest["dataset_id"],
            "function_count": len(functions),
            "query_count": len(queries),
            "top_k": TOP_K,
        },
        "case_generation": factory.coverage_summary(),
        "security_policy": security_policy,
        "metrics": metrics,
        "environment": {
            "python": platform.python_version(),
            "platform_system": platform.system(),
        },
        "methodological_limitations": [
            "Finite passing cases establish compatibility only on tested inputs.",
            "Curated family counterexamples make this a diagnostic benchmark, not blind evaluation.",
            "Qrels are used only after prediction for metrics, never copied into behavioral status.",
            "Candidates outside the explicit v1 input-domain map receive insufficient_evidence.",
        ],
        "artifacts": {
            "cases": "behavioral_cases.jsonl",
            "executions": "execution_results.jsonl",
            "pair_results": "behavioral_results.jsonl",
            "counterexamples": "counterexamples.jsonl",
            "metrics": "metrics.json",
            "security": "security_policy.json",
            "freeze": "baseline_freeze_manifest.json",
        },
    }
    _json(results_dir / "experiment_results.json", result)
    pipeline = {
        "status": "passed",
        "pipeline": (
            "Frozen CodeT5+ Top-10 -> Trust/Domain Eligibility -> CodeMatch JSON Worker -> "
            "Return/Type/Exception/Mutation Comparison -> Classification -> JSONL/Metrics"
        ),
        "results_dir": str(results_dir),
        "result_files": sorted(
            str(path.resolve()) for path in results_dir.rglob("*") if path.is_file()
        ),
        "performance_timing_intentionally_omitted": True,
    }
    _json(results_dir / "pipeline_run.json", pipeline)
    print(json.dumps(pipeline, ensure_ascii=False, indent=2, sort_keys=True))
    print(f"Pipeline result: {(results_dir / 'pipeline_run.json').resolve()}")
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--timeout-seconds", type=float, default=2.0)
    args = parser.parse_args(argv)
    run_pipeline(
        dataset_dir=args.dataset,
        results_dir=args.results,
        timeout_seconds=args.timeout_seconds,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
