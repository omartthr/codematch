"""Run Experiment 06A using real registered functions and worker processes."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from .behavioral_cases import BehavioralCaseFactory
from .behavioral_comparison import BehavioralCompatibilityEngine
from .behavioral_label_validator import validate_label
from .behavioral_registry import FixtureRegistry
from .behavioral_runner import BehavioralExecutionPolicy, BehavioralRunner
from .behavioral_test_generator import generate_cases
from .contrastive_dataset_exporter import export_triplets
from .dataset import load_validated_dataset, write_jsonl
from .expanded_benchmark import DEFAULT_OUTPUT


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULTS = ROOT / "results" / "experiment_06a_behavioral_reliability_v1"
PAIRS = (
    ("max_values_for", "min_values_for"),
    ("max_values_for", "max_values_sorted"),
    ("sum_values_builtin", "average_values_builtin"),
    ("sum_values_builtin", "sum_values_for"),
    ("unique_order_membership", "unique_sorted"),
    ("max_values_builtin", "min_instead_of_max"),
    ("min_values_builtin", "max_instead_of_min"),
    ("count_occurrences_builtin", "first_occurrence_index"),
)


def _json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*, output: Path = DEFAULT_RESULTS, seed: int = 1506, timeout_seconds: float = 2.0) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    functions, queries, qrels = load_validated_dataset(DEFAULT_OUTPUT)
    by_name = {item.name: item for item in functions}
    query_ids = {item.function_id: item.query_id for item in queries}
    qrel_lookup = {(item.query_id, item.corpus_id): item.label for item in qrels}
    registry = FixtureRegistry(DEFAULT_OUTPUT)
    factory = BehavioralCaseFactory(functions, dataset_dir=DEFAULT_OUTPUT)
    engine = BehavioralCompatibilityEngine(runner=BehavioralRunner(registry=registry, policy=BehavioralExecutionPolicy(timeout_seconds=timeout_seconds)))
    case_rows: list[dict[str, Any]] = []
    evidence_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    start = time.perf_counter()
    for query_name, candidate_name in PAIRS:
        query, candidate = by_name[query_name], by_name[candidate_name]
        if not registry.is_allowed(query.function_id) or not registry.is_allowed(candidate.function_id):
            excluded.append({"pair": [query.function_id, candidate.function_id], "reason": "registry_default_deny"})
            continue
        cases = generate_cases(factory, query, candidate, seed=seed)
        case_rows.extend(case.to_dict() for case in cases)
        result = engine.compare_pair(query.function_id, candidate.function_id, cases)
        label = qrel_lookup.get((query_ids.get(query.function_id), candidate.function_id))
        audit = validate_label(query, candidate, cases, result, label)
        audit["query_name"] = query_name
        audit["candidate_name"] = candidate_name
        audit["query_family_id"] = query.family_id
        audit["candidate_family_id"] = candidate.family_id
        audit["query_split"] = query.split
        audit["candidate_split"] = candidate.split
        audit_rows.append(audit)
        if audit["training_eligibility"] not in {"positive_verified_for_training", "negative_counterexample_verified"}:
            excluded.append({"pair": [query.function_id, candidate.function_id], "reason": audit["training_eligibility"], "details": audit["reasons"]})
        for comparison in result.comparisons:
            evidence_rows.append({
                "query_function_id": query.function_id,
                "candidate_function_id": candidate.function_id,
                "case_id": comparison.case_id,
                "case_status": comparison.status,
                "differences": list(comparison.differences),
                "query_result": comparison.query_result.to_dict(),
                "candidate_result": comparison.candidate_result.to_dict(),
                "counterexample": comparison.counterexample,
            })
    duration = time.perf_counter() - start
    train, dev, leakage = export_triplets(functions, audit_rows)
    for audit in audit_rows:
        if audit["training_eligibility"] == "negative_counterexample_verified":
            reason = (
                "cross_split_pair" if audit["query_split"] != audit["candidate_split"]
                else "global_normalized_source_leakage" if leakage["violation_count"]
                else "no_verified_positive_for_anchor"
            )
            excluded.append({"pair": [audit["query_function_id"], audit["candidate_function_id"]], "reason": reason,
                             "counterexample_evidence_ids": [item["evidence_id"] for item in audit["counterexamples"]]})
    write_jsonl(output / "generated_test_cases.jsonl", case_rows)
    write_jsonl(output / "behavioral_evidence.jsonl", evidence_rows)
    write_jsonl(output / "label_audit.jsonl", audit_rows)
    write_jsonl(output / "contrastive_train.jsonl", train)
    write_jsonl(output / "contrastive_dev.jsonl", dev)
    write_jsonl(output / "excluded_pairs.jsonl", excluded)
    _json(output / "leakage_report.json", leakage)
    shared = sum(row["metadata"]["input_domain_status"] == "valid_shared_domain" for row in case_rows)
    counterexamples = sum(len(row["counterexamples"]) for row in audit_rows)
    metrics = {
        "pair_count": len(PAIRS),
        "execution_eligible_pair_count": len(audit_rows),
        "generated_case_count": len(case_rows),
        "executed_case_count": sum(row["case_status"] not in {"ignored_out_of_domain", "execution_blocked"} for row in evidence_rows),
        "valid_shared_domain_case_count": shared,
        "outside_shared_domain_case_count": len(case_rows) - shared,
        "counterexample_count": counterexamples,
        "negative_pair_count": sum(row["training_eligibility"] == "negative_counterexample_verified" for row in audit_rows),
        "positive_training_pair_count": sum(row["training_eligibility"] == "positive_verified_for_training" for row in audit_rows),
        "manual_review_pair_count": sum(row["training_eligibility"] == "needs_manual_review" for row in audit_rows),
        "insufficient_evidence_pair_count": sum(row["training_eligibility"] == "insufficient_evidence" for row in audit_rows),
        "declared_domain_difference_count": sum(row["declared_domain_relation"] == "different_declared_domains" for row in audit_rows),
        "suspected_label_issue_count": sum(row["suspected_labeling_issue"] for row in audit_rows),
        "split_leakage_count": leakage["violation_count"],
        "exported_train_triplet_count": len(train),
        "exported_dev_triplet_count": len(dev),
        "exported_unique_family_count": len({row["family_id"] for row in train}),
        "exported_unique_anchor_count": len({row["anchor_function_id"] for row in train}),
        "exported_unique_positive_count": len({row["positive_function_id"] for row in train}),
        "exported_unique_hard_negative_count": len({row["hard_negative_function_id"] for row in train}),
        "export_rate_per_reviewed_pair": len(train) / len(audit_rows) if audit_rows else 0.0,
        "generation_and_execution_seconds": round(duration, 3),
        "denominators": {"export_rate_per_reviewed_pair": "eligible examined pairs; triplets may exceed pairs in larger runs", "case_counts": "generated pair-specific cases"},
    }
    _json(output / "metrics.json", metrics)
    try:
        pytest_version = version("pytest")
    except PackageNotFoundError:
        pytest_version = None
    manifest = {
        "experiment_id": "experiment_06a_behavioral_reliability_v1",
        "dataset_revision": "expanded_v1",
        "seed": seed,
        "timeout_seconds": timeout_seconds,
        "python_version": platform.python_version(),
        "pytest_version": pytest_version,
        "dataset_hashes": {name: _hash(DEFAULT_OUTPUT / name) for name in ("corpus.jsonl", "queries.jsonl", "qrels.jsonl", "contract_cases.jsonl", "split_manifest.json", "functions.py")},
        "source_hashes": {name: _hash(ROOT / "src" / "codematch" / name) for name in (
            "behavioral_test_generator.py", "behavioral_label_validator.py",
            "contrastive_dataset_exporter.py", "behavioral_worker.py",
            "behavioral_runner.py", "behavioral_comparison.py",
        )},
        "artifact_hashes": {path.name: _hash(path) for path in sorted(output.iterdir()) if path.is_file() and path.name not in {"experiment_manifest.json", "pipeline_run.json"}},
        "registry_default_deny": True,
        "worker_is_os_sandbox": False,
    }
    _json(output / "experiment_manifest.json", manifest)
    pipeline = {"status": "completed", "results_dir": str(output.resolve()), "metrics": metrics, "artifacts": sorted(path.name for path in output.iterdir() if path.is_file())}
    _json(output / "pipeline_run.json", pipeline)
    return pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--seed", type=int, default=1506)
    parser.add_argument("--timeout-seconds", type=float, default=2.0)
    args = parser.parse_args()
    print(json.dumps(run(output=args.output, seed=args.seed, timeout_seconds=args.timeout_seconds), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
