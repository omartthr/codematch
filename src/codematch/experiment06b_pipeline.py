"""End-to-end Experiment 06B pipeline: Dataset v2 expansion, integrity, behavioral evidence,
positive review, frozen CodeT5+ hard-negative mining, and contrastive readiness audit.

Run directly from terminal:
    PYTHONPATH=src python -m codematch.experiment06b_pipeline
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from collections import Counter
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from .behavioral_v2 import (
    BehavioralEngineV2,
    BehavioralRunnerV2,
    DatasetV2FixtureRegistry,
    V2CaseFactory,
    v2_domain_relation,
)
from .behavioral_runner import BehavioralExecutionPolicy
from .contrastive_v2_exporter import export_v2_contrastive_triplets
from .dataset import load_validated_dataset, read_jsonl, write_jsonl
from .dataset_v2_builder import DEFAULT_V2_OUTPUT, all_v2_families, build_dataset_v2
from .dataset_v2_integrity import (
    audit_expanded_v1_collisions,
    detect_duplicate_and_near_clone_clusters,
)
from .dataset_v2_schema import (
    DATASET_V2_ID,
    DATASET_V2_REVISION,
    sha256_file,
    validate_license_spdx,
    validate_source_provenance,
    validate_v2_dataset_dir,
)
from .embedding import EmbeddingAdapter
from .hard_negative_mining import (
    DEFAULT_MODEL_DIR,
    load_frozen_codet5p_adapter,
    mine_hard_negatives_for_split,
)
from .positive_evidence_review import (
    build_pending_human_review_record,
    run_finite_domain_formal_verification,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULTS_DIR = ROOT / "results" / "experiment_06b_dataset_v2_integrity"
DEFAULT_REVIEW_TIMESTAMP = "2026-12-11T00:00:00+00:00"


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _pkg_version(name: str) -> str | None:
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def run_experiment_06b(
    *,
    dataset_dir: Path = DEFAULT_V2_OUTPUT,
    results_dir: Path = DEFAULT_RESULTS_DIR,
    model_dir: Path = DEFAULT_MODEL_DIR,
    seed: int = 1506,
    batch_size: int = 64,
    timeout_seconds: float = 8.0,
    mining_top_k: int = 12,
    mining_max_per_anchor: int = 4,
    review_timestamp: str = DEFAULT_REVIEW_TIMESTAMP,
    adapter_override: EmbeddingAdapter | None = None,
) -> dict[str, Any]:
    """Execute full Experiment 06B pipeline and emit all 18 auditable artifacts."""
    total_start = time.perf_counter()
    results_dir.mkdir(parents=True, exist_ok=True)

    # Stage 1 & 2: Build + validate Dataset v2 (leaves expanded_v1 completely untouched)
    build_summary = build_dataset_v2(dataset_dir, seed=seed)
    v2_validation = validate_v2_dataset_dir(dataset_dir)
    if not v2_validation["valid"]:
        raise RuntimeError(f"Dataset v2 validation failed: {v2_validation['errors']}")

    functions, queries, qrels = load_validated_dataset(dataset_dir)
    dataset_manifest = json.loads((dataset_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    split_manifest = json.loads((dataset_dir / "split_manifest.json").read_text(encoding="utf-8"))
    family_inventory = [row for _, row in read_jsonl(dataset_dir / "function_families.jsonl")]
    quarantine_rows = [row for _, row in read_jsonl(dataset_dir / "quarantine.jsonl")]

    # Stage 3: Function inventory, source/license audit, duplicate & near-clone clusters
    function_inventory: list[dict[str, Any]] = []
    source_audit_rows: list[dict[str, Any]] = []
    provenance_violations = 0
    license_failures = 0
    family_label_disagreements = 0

    for fn in functions:
        meta = fn.metadata
        prov_issues = validate_source_provenance(
            source_type=str(meta.get("source_type", "")),
            provenance=meta.get("repository_provenance") or {},
            license_spdx=fn.source.license_spdx,
            source_code=fn.source_code,
            expected_sha256=fn.content_sha256,
        )
        lic_ok, lic_status = validate_license_spdx(fn.source.license_spdx)
        if prov_issues:
            provenance_violations += 1
        if not lic_ok:
            license_failures += 1
        sem_mismatch = fn.family_id != meta.get("semantic_task")
        if sem_mismatch:
            family_label_disagreements += 1

        function_inventory.append(
            {
                "function_id": fn.function_id,
                "name": fn.name,
                "family_id": fn.family_id,
                "semantic_task": meta.get("semantic_task"),
                "domain": meta.get("domain"),
                "role": meta.get("role"),
                "algorithm_strategy": meta.get("algorithm_strategy"),
                "domain_kind": meta.get("domain_kind"),
                "is_finite_domain": meta.get("is_finite_domain"),
                "split": fn.split,
                "source_type": meta.get("source_type"),
                "license_spdx": fn.source.license_spdx,
                "review_status": meta.get("review_status"),
                "execution_eligibility": meta.get("execution_eligibility"),
                "content_sha256": fn.content_sha256,
                "normalized_source_sha256": meta.get("normalized_source_sha256"),
                "alpha_normalized_ast_sha256": meta.get("alpha_normalized_ast_sha256"),
                "near_clone_cluster_id": meta.get("near_clone_cluster_id"),
                "dataset_revision": DATASET_V2_REVISION,
            }
        )
        source_audit_rows.append(
            {
                "function_id": fn.function_id,
                "name": fn.name,
                "source_type": meta.get("source_type"),
                "license_spdx": fn.source.license_spdx,
                "license_status": lic_status,
                "provenance_valid": not prov_issues,
                "provenance_issues": prov_issues,
                "execution_eligibility": meta.get("execution_eligibility"),
                "repository_provenance": meta.get("repository_provenance"),
                "content_sha256": fn.content_sha256,
            }
        )

    cluster_inputs = [
        {
            "function_id": fn.function_id,
            "name": fn.name,
            "family_id": fn.family_id,
            "source_code": fn.source_code,
            "content_sha256": fn.content_sha256,
            "normalized_source_sha256": fn.metadata["normalized_source_sha256"],
            "alpha_normalized_ast_sha256": fn.metadata["alpha_normalized_ast_sha256"],
        }
        for fn in functions
    ]
    cluster_report = detect_duplicate_and_near_clone_clusters(cluster_inputs)
    duplicate_clusters = cluster_report["clusters"]
    near_clone_map = cluster_report["near_clone_cluster_of"]

    # Stage 4: Behavioral Engine v1.5 (batched real subprocess worker) on all within-family pairs
    beh_start = time.perf_counter()
    registry = DatasetV2FixtureRegistry(dataset_dir)
    policy = BehavioralExecutionPolicy(timeout_seconds=timeout_seconds)
    runner = BehavioralRunnerV2(registry=registry, policy=policy, batch_size=batch_size)
    engine = BehavioralEngineV2(runner=runner)
    case_factory = V2CaseFactory(dataset_dir)

    by_family: dict[str, list[Any]] = {}
    for fn in functions:
        by_family.setdefault(fn.family_id, []).append(fn)

    family_spec_map = {fam.family_id: fam for fam in all_v2_families()}

    within_family_pairs: list[tuple[Any, Any, str]] = []
    pair_case_bundles: list[tuple[str, str, tuple[Any, ...]]] = []
    blocked_pairs_log: list[dict[str, Any]] = []

    for fam_id in sorted(by_family.keys()):
        members = by_family[fam_id]
        anchor = next(m for m in members if m.metadata["role"] == "equivalent_1")
        for cand in members:
            if cand.function_id == anchor.function_id:
                continue
            pair_kind = (
                "within_family_equivalent"
                if str(cand.metadata["role"]).startswith("equivalent")
                else "within_family_hard_negative"
            )
            cases = case_factory.generate_pair_cases(anchor, cand, seed=seed)
            within_family_pairs.append((anchor, cand, pair_kind))
            pair_case_bundles.append((anchor.function_id, cand.function_id, cases))

    within_results = engine.compare_pairs_batched(pair_case_bundles)

    behavioral_evidence_rows: list[dict[str, Any]] = []
    verified_negative_pairs: list[dict[str, Any]] = []
    compatible_unbounded_pairs: list[tuple[Any, Any, tuple[Any, ...], Any]] = []
    finite_candidate_pairs: list[tuple[Any, Any]] = []
    observable_diffs = {
        "execution_status",
        "exception_type",
        "return_type",
        "return_value",
        "input_mutation",
        "observable_input_state",
    }

    compatible_pair_count = 0
    insufficient_evidence_count = 0
    execution_blocked_pair_count = 0
    worker_error_pair_count = 0
    total_generated_cases = 0
    total_executed_cases = 0
    total_counterexamples = 0

    for (anchor, cand, pair_kind), (_, _, cases), res in zip(
        within_family_pairs, pair_case_bundles, within_results
    ):
        total_generated_cases += len(cases)
        case_lookup = {c.case_id: c for c in cases}
        counterexamples = []
        for comp in res.comparisons:
            case = case_lookup[comp.case_id]
            if comp.status not in {"ignored_out_of_domain", "execution_blocked"}:
                total_executed_cases += 1
            behavioral_evidence_rows.append(
                {
                    "source_stage": pair_kind,
                    "query_function_id": anchor.function_id,
                    "candidate_function_id": cand.function_id,
                    "case_id": comp.case_id,
                    "case_status": comp.status,
                    "differences": list(comp.differences),
                    "input_domain_status": case.metadata.get("input_domain_status"),
                    "query_result": comp.query_result.to_dict(),
                    "candidate_result": comp.candidate_result.to_dict(),
                    "counterexample": comp.counterexample,
                }
            )
            if (
                comp.counterexample
                and case.metadata.get("input_domain_status") == "valid_shared_domain"
                and observable_diffs.intersection(comp.differences)
            ):
                ev_id = "negcx:" + hashlib.sha256(
                    f"{anchor.function_id}|{cand.function_id}|{comp.case_id}".encode("utf-8")
                ).hexdigest()[:18]
                cx = dict(comp.counterexample)
                cx["evidence_id"] = ev_id
                cx["input_domain_status"] = "valid_shared_domain"
                counterexamples.append(cx)
                total_counterexamples += 1

        if res.classification == "execution_blocked":
            execution_blocked_pair_count += 1
            blocked_pairs_log.append(
                {
                    "pair": [anchor.function_id, cand.function_id],
                    "reason": "execution_blocked_default_deny_registry",
                    "candidate_review_status": cand.metadata.get("review_status"),
                    "candidate_quarantine_reason": cand.metadata.get("quarantine_reason"),
                }
            )
        elif res.classification == "execution_error":
            worker_error_pair_count += 1
            blocked_pairs_log.append(
                {
                    "pair": [anchor.function_id, cand.function_id],
                    "reason": "worker_execution_error",
                }
            )
        elif counterexamples:
            verified_negative_pairs.append(
                {
                    "query_function_id": anchor.function_id,
                    "candidate_function_id": cand.function_id,
                    "query_name": anchor.name,
                    "candidate_name": cand.name,
                    "query_family_id": anchor.family_id,
                    "candidate_family_id": cand.family_id,
                    "split": anchor.split,
                    "same_family": True,
                    "negative_source": "behavioral_within_family_hard_negative",
                    "codet5p_cosine_similarity": None,
                    "declared_domain_relation": v2_domain_relation(anchor, cand),
                    "counterexample_count": len(counterexamples),
                    "evidence_id": counterexamples[0]["evidence_id"],
                    "counterexamples": counterexamples,
                    "source_hashes": {
                        anchor.function_id: anchor.content_sha256,
                        cand.function_id: cand.content_sha256,
                    },
                }
            )
        elif res.classification == "compatible_on_tested_inputs":
            compatible_pair_count += 1
            if family_spec_map[anchor.family_id].contract.is_finite_domain:
                finite_candidate_pairs.append((anchor, cand))
            else:
                compatible_unbounded_pairs.append((anchor, cand, cases, res))
        else:
            insufficient_evidence_count += 1
            blocked_pairs_log.append(
                {
                    "pair": [anchor.function_id, cand.function_id],
                    "reason": "insufficient_evidence",
                }
            )

    # Stage 5: Positive Evidence Review (narrow finite-domain formal proof vs human review queue)
    formal_reviews, formal_results = run_finite_domain_formal_verification(
        engine,
        family_spec_map,
        finite_candidate_pairs,
        artifact_sha256=dataset_manifest["artifacts"]["functions.py"],
        timestamp=review_timestamp,
    )
    for (q_id, c_id), f_res in formal_results.items():
        total_generated_cases += len(f_res.comparisons)
        total_executed_cases += f_res.tested_case_count

    verified_positive_pairs: list[dict[str, Any]] = []
    positive_review_queue: list[dict[str, Any]] = []

    for rec in formal_reviews:
        row = rec.to_dict()
        if rec.review_decision == "approved" and rec.evidence_id:
            verified_positive_pairs.append(row)
        else:
            positive_review_queue.append(row)

    for anchor, cand, cases, res in compatible_unbounded_pairs:
        q_rec = build_pending_human_review_record(
            anchor, cand, cases, res, timestamp=review_timestamp
        )
        positive_review_queue.append(q_rec.to_dict())

    beh_duration = time.perf_counter() - beh_start

    # Stage 6: Frozen CodeT5+ 110M split-isolated hard-negative mining (train & dev ONLY; NEVER test)
    mining_start = time.perf_counter()
    if adapter_override is not None:
        adapter = adapter_override
        smoke_test: dict[str, Any] = {"passed": True, "real_model": False, "adapter_override": True}
    else:
        adapter, smoke_test = load_frozen_codet5p_adapter(model_dir)

    cache_dir = results_dir / "cache"
    train_mining = mine_hard_negatives_for_split(
        functions,
        split="train",
        adapter=adapter,
        engine=engine,
        case_factory=case_factory,
        registry=registry,
        cache_dir=cache_dir,
        dataset_id=DATASET_V2_ID,
        top_k=mining_top_k,
        max_candidates_per_anchor=mining_max_per_anchor,
        seed=seed,
    )
    dev_mining = mine_hard_negatives_for_split(
        functions,
        split="dev",
        adapter=adapter,
        engine=engine,
        case_factory=case_factory,
        registry=registry,
        cache_dir=cache_dir,
        dataset_id=DATASET_V2_ID,
        top_k=mining_top_k,
        max_candidates_per_anchor=mining_max_per_anchor,
        seed=seed,
    )
    mining_duration = time.perf_counter() - mining_start

    # Merge mined evidence and mined verified hard negatives
    for mine_res in (train_mining, dev_mining):
        for ev_row in mine_res["evidence_rows"]:
            total_generated_cases += 1
            if ev_row["case_status"] not in {"ignored_out_of_domain", "execution_blocked"}:
                total_executed_cases += 1
            behavioral_evidence_rows.append(ev_row)
        for neg_row in mine_res["verified_negatives"]:
            total_counterexamples += neg_row["counterexample_count"]
            verified_negative_pairs.append(neg_row)

    # Deduplicate verified_negative_pairs cleanly while preserving CodeT5+ score when available
    dedup_negs: dict[tuple[str, str], dict[str, Any]] = {}
    for row in verified_negative_pairs:
        key = (row["query_function_id"], row["candidate_function_id"])
        prev = dedup_negs.get(key)
        if prev is None or (
            row["negative_source"] == "codet5p_frozen_hard_negative_mining"
            and prev["negative_source"] != "codet5p_frozen_hard_negative_mining"
        ):
            dedup_negs[key] = row
    final_verified_negatives = [dedup_negs[k] for k in sorted(dedup_negs)]

    # Stage 7: Contrastive triplet export & post-export 7-way leakage verification
    export_result = export_v2_contrastive_triplets(
        functions,
        queries,
        verified_positive_pairs,
        final_verified_negatives,
        near_clone_cluster_of=near_clone_map,
        mined_train_function_ids=train_mining["indexed_function_ids"],
        max_negatives_per_positive=3,
    )

    train_triplets = export_result["train_triplets"]
    dev_triplets = export_result["dev_triplets"]
    excluded_pairs = blocked_pairs_log + export_result["excluded_pairs"]
    leakage_report = export_result["leakage_report"]

    # Write all deterministic artifacts
    _write_json(results_dir / "dataset_manifest.json", dataset_manifest)
    write_jsonl(results_dir / "function_inventory.jsonl", function_inventory)
    write_jsonl(results_dir / "family_inventory.jsonl", family_inventory)
    write_jsonl(results_dir / "source_audit.jsonl", source_audit_rows)
    write_jsonl(results_dir / "duplicate_clusters.jsonl", duplicate_clusters)
    _write_json(results_dir / "split_manifest.json", split_manifest)
    _write_json(results_dir / "leakage_report.json", leakage_report)
    write_jsonl(results_dir / "behavioral_evidence.jsonl", behavioral_evidence_rows)
    write_jsonl(results_dir / "positive_review_queue.jsonl", positive_review_queue)
    write_jsonl(results_dir / "verified_positive_pairs.jsonl", verified_positive_pairs)
    write_jsonl(results_dir / "verified_negative_pairs.jsonl", final_verified_negatives)
    write_jsonl(results_dir / "contrastive_train.jsonl", train_triplets)
    write_jsonl(results_dir / "contrastive_dev.jsonl", dev_triplets)
    write_jsonl(results_dir / "excluded_pairs.jsonl", excluded_pairs)
    write_jsonl(results_dir / "quarantine.jsonl", quarantine_rows)

    # Compute all mandatory Section 14 metrics with explicit denominators
    source_counts = Counter(str(fn.metadata["source_type"]) for fn in functions)
    impl_counts_per_family = [row["implementation_count"] for row in family_inventory]
    total_tested_pairs = (
        len(within_family_pairs)
        + train_mining["evaluated_candidate_pair_count"]
        + dev_mining["evaluated_candidate_pair_count"]
    )
    train_unique_anchors = len({r["anchor_function_id"] for r in train_triplets})
    train_unique_positives = len({r["positive_function_id"] for r in train_triplets})
    train_unique_negatives = len({r["hard_negative_function_id"] for r in train_triplets})
    train_unique_families = len({r["family_id"] for r in train_triplets})
    training_eligible_code_count = len(
        {
            fid
            for r in train_triplets
            for fid in (r["anchor_function_id"], r["positive_function_id"], r["hard_negative_function_id"])
        }
    )
    train_total_functions = split_manifest["split_function_counts"]["train"]
    manually_reviewed_positive_count = sum(
        1 for r in verified_positive_pairs if r.get("positive_evidence_type") == "independent_human_review"
    )
    formally_verified_positive_count = sum(
        1 for r in verified_positive_pairs if r.get("positive_evidence_type") == "formal_exhaustive_domain_proof"
    )

    metrics = {
        "dataset": {
            "total_function_count": len(functions),
            "newly_added_function_count": source_counts.get("controlled_synthetic", 0),
            "existing_carried_function_count": source_counts.get("carried_from_expanded_v1", 0),
            "unique_family_count": len(family_inventory),
            "mean_implementations_per_family": round(sum(impl_counts_per_family) / len(impl_counts_per_family), 4),
            "unique_algorithm_strategy_count": dataset_manifest["counts"]["unique_algorithm_strategies"],
            "controlled_synthetic_function_count": source_counts.get("controlled_synthetic", 0),
            "verified_external_function_count": source_counts.get("verified_open_source", 0),
            "quarantined_function_count": len(quarantine_rows),
            "exact_duplicate_count": cluster_report["counts"]["exact_duplicate_clusters"],
            "near_clone_cluster_count": cluster_report["counts"]["cross_family_near_clone_clusters"],
            "near_clone_pair_count": cluster_report["counts"]["cross_family_near_clone_pairs"],
            "split_function_counts": split_manifest["split_function_counts"],
            "split_family_counts": split_manifest["split_family_counts"],
        },
        "integrity": {
            "split_leakage_count": leakage_report["violation_count"],
            "normalized_source_collision_count": cluster_report["counts"]["normalized_source_collision_clusters"],
            "alpha_renamed_collision_count": cluster_report["counts"]["alpha_renamed_duplicate_clusters"],
            "source_provenance_violations": provenance_violations,
            "license_verification_failures": license_failures,
            "unreviewed_contracts": len(positive_review_queue),
            "family_label_disagreements": family_label_disagreements,
        },
        "behavioral": {
            "tested_pair_count": total_tested_pairs,
            "within_family_pair_count": len(within_family_pairs),
            "codet5p_mined_evaluated_pair_count": (
                train_mining["evaluated_candidate_pair_count"] + dev_mining["evaluated_candidate_pair_count"]
            ),
            "generated_case_count": total_generated_cases,
            "executed_case_count": total_executed_cases,
            "verified_counterexample_count": total_counterexamples,
            "compatible_on_tested_inputs_pair_count": compatible_pair_count,
            "manually_reviewed_positive_count": manually_reviewed_positive_count,
            "formally_verified_positive_count": formally_verified_positive_count,
            "pending_human_review_queue_count": len(positive_review_queue),
            "insufficient_evidence_count": insufficient_evidence_count,
            "execution_blocked_count": execution_blocked_pair_count,
            "worker_error_count": worker_error_pair_count,
        },
        "training_readiness": {
            "verified_positive_pair_count": len(verified_positive_pairs),
            "verified_negative_pair_count": len(final_verified_negatives),
            "codet5p_mined_hard_negative_pair_count": (
                train_mining["verified_hard_negative_pair_count"] + dev_mining["verified_hard_negative_pair_count"]
            ),
            "codet5p_mined_cross_family_hard_negative_count": (
                train_mining["cross_family_hard_negative_count"] + dev_mining["cross_family_hard_negative_count"]
            ),
            "unique_anchor_count": train_unique_anchors,
            "unique_positive_count": train_unique_positives,
            "unique_hard_negative_count": train_unique_negatives,
            "train_triplet_count": len(train_triplets),
            "dev_triplet_count": len(dev_triplets),
            "dev_unique_family_count": len({r["family_id"] for r in dev_triplets}),
            "unique_training_family_count": train_unique_families,
            "training_eligible_code_count": training_eligible_code_count,
            "training_dataset_acceptance_rate": (
                round(training_eligible_code_count / train_total_functions, 4) if train_total_functions else 0.0
            ),
            "fine_tuning_ready": export_result["fine_tuning_ready"],
            "readiness_blocking_reasons": export_result["readiness_blocking_reasons"],
        },
        "denominators": {
            "mean_implementations_per_family": "equivalent implementations / 117 unique families",
            "training_dataset_acceptance_rate": "unique functions appearing in exported train triplets / total train split functions",
            "unreviewed_contracts": "compatible unbounded-domain within-family equivalent pairs awaiting independent human review",
            "family_label_disagreements": "functions whose true semantic_task differs from assigned family_id (explicitly tracked hard negatives)",
        },
    }
    _write_json(results_dir / "metrics.json", metrics)

    # Experiment manifest with SHA-256 of all datasets, source modules, and deterministic artifacts
    deterministic_artifacts = (
        "dataset_manifest.json",
        "function_inventory.jsonl",
        "family_inventory.jsonl",
        "source_audit.jsonl",
        "duplicate_clusters.jsonl",
        "split_manifest.json",
        "leakage_report.json",
        "positive_review_queue.jsonl",
        "verified_positive_pairs.jsonl",
        "verified_negative_pairs.jsonl",
        "contrastive_train.jsonl",
        "contrastive_dev.jsonl",
        "excluded_pairs.jsonl",
        "quarantine.jsonl",
        "metrics.json",
    )
    all_output_artifacts = deterministic_artifacts + ("behavioral_evidence.jsonl",)

    source_modules = (
        "dataset_v2_schema.py",
        "dataset_v2_legacy_bridge.py",
        "dataset_v2_catalog_core.py",
        "dataset_v2_catalog_advanced.py",
        "dataset_v2_integrity.py",
        "dataset_v2_builder.py",
        "behavioral_v2.py",
        "behavioral_worker_v2.py",
        "positive_evidence_review.py",
        "hard_negative_mining.py",
        "contrastive_v2_exporter.py",
        "experiment06b_pipeline.py",
    )

    experiment_manifest = {
        "experiment_id": "experiment_06b_dataset_v2_integrity",
        "dataset_id": DATASET_V2_ID,
        "dataset_revision": DATASET_V2_REVISION,
        "seed": seed,
        "batch_size": batch_size,
        "timeout_seconds": timeout_seconds,
        "mining_top_k": mining_top_k,
        "mining_max_per_anchor": mining_max_per_anchor,
        "review_timestamp": review_timestamp,
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "pytest_version": _pkg_version("pytest"),
            "numpy_version": _pkg_version("numpy"),
            "torch_version": _pkg_version("torch"),
            "transformers_version": _pkg_version("transformers"),
            "tree_sitter_version": _pkg_version("tree-sitter"),
        },
        "security_boundaries": {
            "registry_default_deny": True,
            "worker_is_os_sandbox": False,
            "allow_untrusted_code": False,
            "external_code_executed": False,
            "codet5p_fine_tuned": False,
            "test_split_used_in_mining": False,
            "test_split_exported_for_training": False,
        },
        "codet5p_mining_model": {
            "adapter_id": adapter.info.adapter_id,
            "model_id": adapter.info.model_id,
            "revision": adapter.info.revision,
            "device": adapter.info.device,
            "dimension": adapter.info.dimension,
            "smoke_test_passed": bool(smoke_test.get("passed")),
            "real_model_executed": bool(smoke_test.get("real_model")),
        },
        "dataset_v2_artifact_hashes": dataset_manifest["artifacts"],
        "source_module_hashes": {
            name: sha256_file(ROOT / "src" / "codematch" / name) for name in source_modules
        },
        "artifact_hashes": {
            name: sha256_file(results_dir / name) for name in all_output_artifacts
        },
        "deterministic_artifact_hashes": {
            name: sha256_file(results_dir / name) for name in deterministic_artifacts
        },
    }
    _write_json(results_dir / "experiment_manifest.json", experiment_manifest)

    total_duration = time.perf_counter() - total_start
    pipeline_run = {
        "status": "completed",
        "experiment_id": "experiment_06b_dataset_v2_integrity",
        "dataset_dir": str(dataset_dir.resolve()),
        "results_dir": str(results_dir.resolve()),
        "timings_seconds": {
            "behavioral_and_formal_seconds": round(beh_duration, 3),
            "codet5p_mining_seconds": round(mining_duration, 3),
            "total_seconds": round(total_duration, 3),
        },
        "mining_summary": {
            "train": {
                "indexed_count": len(train_mining["indexed_function_ids"]),
                "evaluated_pairs": train_mining["evaluated_candidate_pair_count"],
                "verified_hard_negatives": train_mining["verified_hard_negative_pair_count"],
                "cross_family_hard_negatives": train_mining["cross_family_hard_negative_count"],
                "cache_hit": train_mining["encoding_metadata"]["cache_hit"],
            },
            "dev": {
                "indexed_count": len(dev_mining["indexed_function_ids"]),
                "evaluated_pairs": dev_mining["evaluated_candidate_pair_count"],
                "verified_hard_negatives": dev_mining["verified_hard_negative_pair_count"],
                "cross_family_hard_negatives": dev_mining["cross_family_hard_negative_count"],
                "cache_hit": dev_mining["encoding_metadata"]["cache_hit"],
            },
        },
        "metrics": metrics,
        "artifacts": sorted(p.name for p in results_dir.iterdir() if p.is_file()),
    }
    _write_json(results_dir / "pipeline_run.json", pipeline_run)
    return pipeline_run


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_V2_OUTPUT)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--seed", type=int, default=1506)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--timeout-seconds", type=float, default=8.0)
    parser.add_argument("--mining-top-k", type=int, default=12)
    parser.add_argument("--mining-max-per-anchor", type=int, default=4)
    args = parser.parse_args()
    summary = run_experiment_06b(
        dataset_dir=args.dataset_dir,
        results_dir=args.results_dir,
        model_dir=args.model_dir,
        seed=args.seed,
        batch_size=args.batch_size,
        timeout_seconds=args.timeout_seconds,
        mining_top_k=args.mining_top_k,
        mining_max_per_anchor=args.mining_max_per_anchor,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
