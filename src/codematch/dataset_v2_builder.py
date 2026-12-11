"""Deterministic builder for CodeMatch Dataset v2 (datasets/experiment_06b/expanded_v2)."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence

from .contrastive_dataset_exporter import normalized_source_hash
from .dataset import (
    LABEL_RELEVANCE,
    FunctionRecord,
    ParameterRecord,
    QrelRecord,
    QueryRecord,
    SourceReference,
    source_sha256,
    write_jsonl,
)
from .dataset_v2_catalog_advanced import ADVANCED_FAMILIES
from .dataset_v2_catalog_core import CORE_FAMILIES
from .dataset_v2_integrity import (
    alpha_normalized_ast_hash,
    audit_expanded_v1_collisions,
    audit_v2_leakage,
    build_connected_component_splits,
    detect_duplicate_and_near_clone_clusters,
)
from .dataset_v2_legacy_bridge import build_legacy_v2_families
from .dataset_v2_schema import (
    DATASET_V2_ID,
    DATASET_V2_REVISION,
    DATASET_V2_SCHEMA_VERSION,
    FamilyV2Spec,
    sha256_file,
    validate_v2_dataset_dir,
)
from .extractor import extract_features
from .parser import parse_python


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_V2_OUTPUT = ROOT / "datasets" / "experiment_06b" / "expanded_v2"


def all_v2_families() -> tuple[FamilyV2Spec, ...]:
    """Return all Dataset v2 family specs in stable deterministic order."""
    return tuple(build_legacy_v2_families()) + tuple(CORE_FAMILIES) + tuple(ADVANCED_FAMILIES)


def _v2_function_id(name: str) -> str:
    return f"exp06b:python:{name}"


def _v2_query_id(family_id: str) -> str:
    return "exp06b:q:" + family_id.replace(".", ":")


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _write_functions_module(output_dir: Path, families: Sequence[FamilyV2Spec]) -> Path:
    snippets: list[str] = []
    for fam in families:
        for imp in fam.implementations:
            snippets.append(imp.source.rstrip() + "\n")
        for hn in fam.hard_negatives:
            snippets.append(hn.source.rstrip() + "\n")
    header = (
        '"""Generated, deterministic Dataset v2 benchmark functions for Experiment 06B.\n\n'
        "Do not hand-edit this file; regenerate it with:\n"
        "python -m codematch.dataset_v2_builder\n"
        '"""\n\n'
    )
    path = output_dir / "functions.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + "\n".join(snippets), encoding="utf-8")
    return path


def build_dataset_v2(
    output_dir: Path = DEFAULT_V2_OUTPUT,
    *,
    seed: int = 1506,
    cross_domain_qrel_sample: int = 10,
) -> dict[str, Any]:
    """Build and validate the complete Dataset v2 (expanded_v2) revision."""
    output_dir.mkdir(parents=True, exist_ok=True)
    families = all_v2_families()
    family_by_id = {f.family_id: f for f in families}
    if len(family_by_id) != len(families):
        raise ValueError("duplicate family_id in Dataset v2 catalog")

    source_path = _write_functions_module(output_dir, families)
    parsed = parse_python(source_path.read_text(encoding="utf-8"))
    top_level_functions = [fn for fn in parsed.functions if "." not in fn.identifier]
    parsed_by_name = {fn.name: fn for fn in top_level_functions}

    # First pass: collect pre-split candidate metadata for clustering & connected components
    spec_index: dict[str, dict[str, Any]] = {}
    pre_records: list[dict[str, Any]] = []
    for fam in families:
        for idx, imp in enumerate(fam.implementations, 1):
            if imp.name in spec_index:
                raise ValueError(f"duplicate function name in Dataset v2: {imp.name}")
            p_fn = parsed_by_name[imp.name]
            fid = _v2_function_id(imp.name)
            c_sha = source_sha256(p_fn.source)
            n_sha = normalized_source_hash(p_fn.source)
            a_sha = alpha_normalized_ast_hash(p_fn.source)
            entry = {
                "function_id": fid,
                "name": imp.name,
                "family": fam,
                "family_id": fam.family_id,
                "role": f"equivalent_{idx}",
                "is_equivalent": True,
                "spec": imp,
                "parsed": p_fn,
                "source_code": p_fn.source,
                "content_sha256": c_sha,
                "normalized_source_sha256": n_sha,
                "alpha_normalized_ast_sha256": a_sha,
                "duplicate_group_id": f"equivalence_group:{fam.family_id}",
                "source_type": imp.source_type,
                "repository_provenance": dict(imp.repository_provenance),
                "is_finite_domain": fam.contract.is_finite_domain,
                "quarantine_reason": None,
            }
            spec_index[imp.name] = entry
            pre_records.append(entry)

        for idx, hn in enumerate(fam.hard_negatives, 1):
            if hn.name in spec_index:
                raise ValueError(f"duplicate function name in Dataset v2: {hn.name}")
            p_fn = parsed_by_name[hn.name]
            fid = _v2_function_id(hn.name)
            c_sha = source_sha256(p_fn.source)
            n_sha = normalized_source_hash(p_fn.source)
            a_sha = alpha_normalized_ast_hash(p_fn.source)
            entry = {
                "function_id": fid,
                "name": hn.name,
                "family": fam,
                "family_id": fam.family_id,
                "role": f"hard_negative_{idx}",
                "is_equivalent": False,
                "spec": hn,
                "parsed": p_fn,
                "source_code": p_fn.source,
                "content_sha256": c_sha,
                "normalized_source_sha256": n_sha,
                "alpha_normalized_ast_sha256": a_sha,
                "duplicate_group_id": None,
                "source_type": hn.source_type,
                "repository_provenance": dict(hn.repository_provenance),
                "is_finite_domain": fam.contract.is_finite_domain,
                "quarantine_reason": hn.quarantine_reason,
            }
            spec_index[hn.name] = entry
            pre_records.append(entry)

    # Duplicate + near-clone analysis & connected-component splitting
    cluster_report = detect_duplicate_and_near_clone_clusters(pre_records)
    split_result = build_connected_component_splits(
        pre_records,
        cluster_report["near_clone_cluster_of"],
        seed=seed,
    )
    split_of = split_result["split_of_function"]

    # Build final FunctionRecords + companion JSONL tables
    functions: list[FunctionRecord] = []
    contracts_rows: list[dict[str, Any]] = []
    contract_cases_rows: list[dict[str, Any]] = []
    source_manifest_rows: list[dict[str, Any]] = []
    quarantine_rows: list[dict[str, Any]] = []
    review_seed_rows: list[dict[str, Any]] = []

    rel_functions_path = "datasets/experiment_06b/expanded_v2/functions.py"
    for p_fn in top_level_functions:
        entry = spec_index[p_fn.name]
        fam: FamilyV2Spec = entry["family"]
        spec = entry["spec"]
        fid = entry["function_id"]
        split = split_of[fid]
        is_eq = entry["is_equivalent"]
        quarantine_reason = entry["quarantine_reason"]

        if is_eq:
            semantic_task = fam.semantic_task
            output_contract = fam.contract.output_contract
            exception_contract = fam.contract.exception_contract
            mutation_contract = fam.contract.mutation_contract
            side_effects: tuple[str, ...] = ()
            mismatch_type = None
        else:
            semantic_task = spec.semantic_task
            output_contract = spec.output_contract or spec.explanation
            exception_contract = spec.exception_contract or "Intentionally differs from family contract."
            mutation_contract = spec.mutation_contract or "Input arguments must not be mutated."
            side_effects = (mutation_contract,) if spec.mismatch_type == "side_effect" else ()
            mismatch_type = spec.mismatch_type

        if quarantine_reason:
            review_status = "quarantined"
            execution_eligibility = "blocked_quarantined"
        else:
            review_status = "unreviewed"
            execution_eligibility = "eligible_verified_local_fixture"

        near_cid = cluster_report["near_clone_cluster_of"].get(fid)
        record = FunctionRecord(
            function_id=fid,
            language="python",
            name=p_fn.name,
            qualified_name=p_fn.identifier,
            source_code=p_fn.source,
            parameters=tuple(
                ParameterRecord(name=param, position=pos)
                for pos, param in enumerate(p_fn.parameters)
            ),
            source=SourceReference(
                kind="experiment",
                dataset=DATASET_V2_ID,
                path=rel_functions_path,
                start_line=p_fn.node.start_point.row + 1,
                end_line=p_fn.node.end_point.row + 1,
                revision=DATASET_V2_REVISION,
                license_spdx=spec.license_spdx,
            ),
            split=split,
            family_id=fam.family_id,
            duplicate_group_id=entry["duplicate_group_id"],
            content_sha256=entry["content_sha256"],
            input_contract=fam.contract.input_contract,
            output_contract=output_contract,
            assumptions=fam.contract.assumptions,
            side_effects=side_effects,
            exception_behavior=exception_contract,
            metadata={
                "dataset_revision": DATASET_V2_REVISION,
                "domain": fam.domain,
                "category": fam.domain,
                "semantic_task": semantic_task,
                "algorithm_strategy": spec.algorithm_strategy,
                "role": entry["role"],
                "mismatch_type": mismatch_type,
                "domain_kind": fam.contract.domain_kind,
                "is_finite_domain": fam.contract.is_finite_domain,
                "mutation_contract": mutation_contract,
                "source_type": spec.source_type,
                "repository_provenance": dict(spec.repository_provenance),
                "normalized_source_sha256": entry["normalized_source_sha256"],
                "alpha_normalized_ast_sha256": entry["alpha_normalized_ast_sha256"],
                "near_clone_cluster_id": near_cid,
                "review_status": review_status,
                "execution_eligibility": execution_eligibility,
                "trusted_local_fixture": not bool(quarantine_reason),
                "legacy_v1_function_id": spec.legacy_v1_function_id,
                "legacy_v1_family_id": spec.legacy_v1_family_id,
                "collision_note": spec.collision_note,
                "quarantine_reason": quarantine_reason,
                "relationship_evidence_id": None,
                "features": extract_features(p_fn),
            },
        )
        functions.append(record)

        contracts_rows.append(
            {
                "schema_version": DATASET_V2_SCHEMA_VERSION,
                "function_id": fid,
                "family_id": fam.family_id,
                "semantic_task": semantic_task,
                "role": entry["role"],
                "domain_kind": fam.contract.domain_kind,
                "input_contract": fam.contract.input_contract,
                "output_contract": output_contract,
                "assumptions": fam.contract.assumptions,
                "exception_contract": exception_contract,
                "mutation_contract": mutation_contract,
                "is_finite_domain": fam.contract.is_finite_domain,
                "finite_domain_size": (
                    len(fam.contract.finite_domain_inputs) if fam.contract.is_finite_domain else None
                ),
            }
        )
        contract_cases_rows.append(
            {
                "schema_version": "1.0",
                "function_id": fid,
                "family_id": fam.family_id,
                "role": entry["role"],
                "domain_kind": fam.contract.domain_kind,
                "cases": list(fam.cases) if is_eq else [dict(spec.counterexample)],
                "case_policy": (
                    "assert_expected_outcome" if is_eq else "assert_counterexample_differs_from_query"
                ),
            }
        )
        source_manifest_rows.append(
            {
                "schema_version": DATASET_V2_SCHEMA_VERSION,
                "function_id": fid,
                "name": p_fn.name,
                "family_id": fam.family_id,
                "split": split,
                "source_type": spec.source_type,
                "license_spdx": spec.license_spdx,
                "content_sha256": entry["content_sha256"],
                "normalized_source_sha256": entry["normalized_source_sha256"],
                "alpha_normalized_ast_sha256": entry["alpha_normalized_ast_sha256"],
                "repository_provenance": dict(spec.repository_provenance),
                "execution_eligibility": execution_eligibility,
                "collision_note": spec.collision_note,
            }
        )
        if quarantine_reason:
            quarantine_rows.append(
                {
                    "schema_version": DATASET_V2_SCHEMA_VERSION,
                    "function_id": fid,
                    "name": p_fn.name,
                    "family_id": fam.family_id,
                    "semantic_task": semantic_task,
                    "split": split,
                    "quarantine_reason": quarantine_reason,
                    "collision_note": spec.collision_note,
                    "content_sha256": entry["content_sha256"],
                    "normalized_source_sha256": entry["normalized_source_sha256"],
                    "alpha_normalized_ast_sha256": entry["alpha_normalized_ast_sha256"],
                }
            )

    # Queries (one primary anchor per family)
    by_family: dict[str, list[FunctionRecord]] = {}
    for fn in functions:
        by_family.setdefault(fn.family_id, []).append(fn)

    queries: list[QueryRecord] = []
    family_rows: list[dict[str, Any]] = []
    for fam in families:
        members = by_family[fam.family_id]
        base = next(m for m in members if m.metadata["role"] == "equivalent_1")
        queries.append(
            QueryRecord(
                query_id=_v2_query_id(fam.family_id),
                function_id=base.function_id,
                split=base.split,
                family_id=fam.family_id,
                metadata={
                    "domain": fam.domain,
                    "semantic_task": fam.semantic_task,
                    "judgement_coverage": "complete_same_family_and_same_domain_plus_seeded_cross_domain",
                },
            )
        )
        family_rows.append(
            {
                "schema_version": DATASET_V2_SCHEMA_VERSION,
                "family_id": fam.family_id,
                "domain": fam.domain,
                "semantic_task": fam.semantic_task,
                "split": base.split,
                "origin": fam.origin,
                "domain_kind": fam.contract.domain_kind,
                "is_finite_domain": fam.contract.is_finite_domain,
                "finite_domain_size": (
                    len(fam.contract.finite_domain_inputs) if fam.contract.is_finite_domain else None
                ),
                "total_functions": len(members),
                "implementation_count": sum(1 for m in members if str(m.metadata["role"]).startswith("equivalent")),
                "hard_negative_count": sum(1 for m in members if str(m.metadata["role"]).startswith("hard_negative")),
                "quarantined_count": sum(1 for m in members if m.metadata["review_status"] == "quarantined"),
                "algorithm_strategies": sorted({str(m.metadata["algorithm_strategy"]) for m in members}),
                "function_ids": [m.function_id for m in members],
            }
        )

    # Qrels (separated from behavioral evidence; complete within family + within domain + seeded cross-domain)
    rng = random.Random(seed)
    by_id = {fn.function_id: fn for fn in functions}
    by_domain: dict[str, list[FunctionRecord]] = {}
    for fn in functions:
        by_domain.setdefault(str(fn.metadata["domain"]), []).append(fn)

    qrels: list[QrelRecord] = []
    qrel_idx = 1
    for q in queries:
        q_fn = by_id[q.function_id]
        q_dom = str(q_fn.metadata["domain"])
        q_fam = family_by_id[q.family_id]

        same_family_cands = [c for c in by_family[q.family_id] if c.function_id != q.function_id]
        same_domain_other_fam = [c for c in by_domain[q_dom] if c.family_id != q.family_id]
        cross_domain_pool = [c for c in functions if str(c.metadata["domain"]) != q_dom]
        sampled_cross = rng.sample(cross_domain_pool, min(cross_domain_qrel_sample, len(cross_domain_pool)))

        for cand in same_family_cands + same_domain_other_fam + sampled_cross:
            if cand.family_id == q.family_id:
                if str(cand.metadata["role"]).startswith("equivalent"):
                    label = "equivalent"
                    rel_type = "strictly_equivalent_under_declared_contract"
                    assumptions = (
                        f"Declared family contract equivalence (subject to independent review): "
                        f"{q_fam.contract.input_contract} {q_fam.contract.exception_contract}"
                    )
                    hard_neg = False
                else:
                    label = "functionally_related"
                    rel_type = "behaviorally_different"
                    assumptions = f"Hard negative differing from family contract: {cand.output_contract}"
                    hard_neg = True
            elif str(cand.metadata["domain"]) == q_dom:
                label = "functionally_related"
                rel_type = "functionally_related_not_equivalent"
                assumptions = "Same domain category with distinct semantic task and contract."
                hard_neg = False
            else:
                label = "non_equivalent"
                rel_type = "contract_incompatible"
                assumptions = "Different domain and incompatible contract."
                hard_neg = False

            qrels.append(
                QrelRecord(
                    qrel_id=f"exp06b:qrel:{qrel_idx:05d}",
                    query_id=q.query_id,
                    corpus_id=cand.function_id,
                    label=label,
                    relevance=LABEL_RELEVANCE[label],
                    assumptions=assumptions,
                    metadata={
                        "relationship_type": rel_type,
                        "hard_negative": hard_neg,
                        "mismatch_type": cand.metadata.get("mismatch_type"),
                        "query_domain": q_dom,
                        "candidate_domain": cand.metadata.get("domain"),
                        "semantic_task_match": q_fn.metadata["semantic_task"] == cand.metadata["semantic_task"],
                        "qrel_distinct_from_behavioral_evidence": True,
                    },
                )
            )
            qrel_idx += 1

    # Initial review records table (explicitly unreviewed before behavioral/formal pass)
    for fam in families:
        members = by_family[fam.family_id]
        impls = [m for m in members if str(m.metadata["role"]).startswith("equivalent")]
        anchor = impls[0]
        for other in impls[1:]:
            pair_key = f"{anchor.function_id}|{other.function_id}"
            review_seed_rows.append(
                {
                    "review_id": "revseed:" + hashlib.sha256(pair_key.encode("utf-8")).hexdigest()[:16],
                    "query_function_id": anchor.function_id,
                    "candidate_function_id": other.function_id,
                    "family_id": fam.family_id,
                    "split": anchor.split,
                    "contract_revision": DATASET_V2_REVISION,
                    "review_decision": "unreviewed",
                    "independently_reviewed_contract": False,
                    "source_hashes": {
                        anchor.function_id: anchor.content_sha256,
                        other.function_id: other.content_sha256,
                    },
                }
            )

    # Leakage verification BEFORE finalizing
    leakage = audit_v2_leakage(
        functions,
        queries,
        near_clone_cluster_of=cluster_report["near_clone_cluster_of"],
    )
    if leakage["violation_count"] != 0:
        raise RuntimeError(f"Dataset v2 split leakage detected: {leakage}")

    v1_collision_audit = audit_expanded_v1_collisions()

    # Write all Dataset v2 artifacts
    write_jsonl(output_dir / "corpus.jsonl", (fn.to_dict() for fn in functions))
    write_jsonl(output_dir / "queries.jsonl", (q.to_dict() for q in queries))
    write_jsonl(output_dir / "qrels.jsonl", (qr.to_dict() for qr in qrels))
    write_jsonl(output_dir / "contracts.jsonl", contracts_rows)
    write_jsonl(output_dir / "contract_cases.jsonl", contract_cases_rows)
    write_jsonl(output_dir / "function_families.jsonl", family_rows)
    write_jsonl(output_dir / "source_manifest.jsonl", source_manifest_rows)
    write_jsonl(output_dir / "review_records.jsonl", review_seed_rows)
    write_jsonl(output_dir / "quarantine.jsonl", quarantine_rows)

    split_manifest = {
        "schema_version": DATASET_V2_SCHEMA_VERSION,
        "dataset_id": DATASET_V2_ID,
        "dataset_revision": DATASET_V2_REVISION,
        "seed": seed,
        "strategy": "connected_components_over_family_duplicate_normalized_alpha_nearclone_provenance",
        "target_ratios": split_result["target_ratios"],
        "split_function_counts": split_result["split_function_counts"],
        "split_function_ratios": split_result["split_function_ratios"],
        "split_family_counts": split_result["split_family_counts"],
        "component_count": split_result["component_count"],
        "multi_family_components": split_result["multi_family_components"],
        "duplicate_and_near_clone_summary": cluster_report["counts"],
        "leakage_audit": leakage,
        "expanded_v1_collision_resolution": v1_collision_audit,
        "components": split_result["components"],
    }
    _write_json(output_dir / "split_manifest.json", split_manifest)

    artifact_names = (
        "functions.py",
        "corpus.jsonl",
        "queries.jsonl",
        "qrels.jsonl",
        "contracts.jsonl",
        "contract_cases.jsonl",
        "function_families.jsonl",
        "source_manifest.jsonl",
        "review_records.jsonl",
        "split_manifest.json",
        "quarantine.jsonl",
    )
    artifact_hashes = {name: sha256_file(output_dir / name) for name in artifact_names}

    source_type_counts = Counter(str(fn.metadata["source_type"]) for fn in functions)
    domain_counts = Counter(str(fn.metadata["domain"]) for fn in functions)
    strategy_counts = Counter(str(fn.metadata["algorithm_strategy"]) for fn in functions)

    dataset_manifest = {
        "schema_version": DATASET_V2_SCHEMA_VERSION,
        "dataset_id": DATASET_V2_ID,
        "dataset_revision": DATASET_V2_REVISION,
        "seed": seed,
        "counts": {
            "functions": len(functions),
            "queries": len(queries),
            "qrels": len(qrels),
            "families": len(families),
            "quarantined_functions": len(quarantine_rows),
            "finite_domain_families": sum(1 for f in families if f.contract.is_finite_domain),
            "unique_domains": len(domain_counts),
            "unique_algorithm_strategies": len(strategy_counts),
        },
        "source_type_counts": dict(sorted(source_type_counts.items())),
        "domain_function_counts": dict(sorted(domain_counts.items())),
        "split_function_counts": split_result["split_function_counts"],
        "split_family_counts": split_result["split_family_counts"],
        "duplicate_and_near_clone_counts": cluster_report["counts"],
        "leakage_violation_count": leakage["violation_count"],
        "artifacts": artifact_hashes,
    }
    _write_json(output_dir / "dataset_manifest.json", dataset_manifest)

    # Also write compatible manifest.json for codematch.dataset.validate_dataset()
    compat_manifest = {
        "schema_version": "1.0",
        "dataset_id": DATASET_V2_ID,
        "revision": DATASET_V2_REVISION,
        "counts": {
            "functions": len(functions),
            "queries": len(queries),
            "qrels": len(qrels),
        },
        "artifacts": {
            "functions.py": artifact_hashes["functions.py"],
            "corpus.jsonl": artifact_hashes["corpus.jsonl"],
            "queries.jsonl": artifact_hashes["queries.jsonl"],
            "qrels.jsonl": artifact_hashes["qrels.jsonl"],
            "contract_cases.jsonl": artifact_hashes["contract_cases.jsonl"],
            "split_manifest.json": artifact_hashes["split_manifest.json"],
            "dataset_manifest.json": sha256_file(output_dir / "dataset_manifest.json"),
        },
    }
    _write_json(output_dir / "manifest.json", compat_manifest)

    validation = validate_v2_dataset_dir(output_dir)
    if not validation["valid"]:
        raise RuntimeError(f"Dataset v2 validation failed: {validation['errors']}")

    return {
        "status": "completed",
        "output_dir": str(output_dir.resolve()),
        "validation": validation,
        "counts": dataset_manifest["counts"],
        "split_function_counts": dataset_manifest["split_function_counts"],
        "split_family_counts": dataset_manifest["split_family_counts"],
        "duplicate_and_near_clone_counts": cluster_report["counts"],
        "leakage_violation_count": leakage["violation_count"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_V2_OUTPUT)
    parser.add_argument("--seed", type=int, default=1506)
    args = parser.parse_args()
    print(json.dumps(build_dataset_v2(args.output, seed=args.seed), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
