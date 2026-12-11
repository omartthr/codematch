"""Comprehensive regression and integrity test suite for Experiment 06B (Dataset v2)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from codematch.behavioral_contracts import BehavioralTestCase
from codematch.behavioral_v2 import (
    BehavioralEngineV2,
    BehavioralRunnerV2,
    DatasetV2FixtureRegistry,
    V2CaseFactory,
    v2_domain_relation,
    v2_input_domain_status,
)
from codematch.contrastive_dataset_exporter import normalized_source_hash
from codematch.contrastive_v2_exporter import export_v2_contrastive_triplets
from codematch.dataset import DatasetValidationError, load_validated_dataset, read_jsonl
from codematch.dataset_v2_builder import DEFAULT_V2_OUTPUT, all_v2_families, build_dataset_v2
from codematch.dataset_v2_integrity import (
    alpha_normalized_ast_hash,
    audit_expanded_v1_collisions,
    audit_v2_leakage,
    build_connected_component_splits,
    detect_duplicate_and_near_clone_clusters,
)
from codematch.dataset_v2_schema import (
    ContractSpec,
    DATASET_V2_ID,
    DATASET_V2_REVISION,
    sha256_file,
    validate_license_spdx,
    validate_source_provenance,
    validate_v2_dataset_dir,
)
from codematch.embedding import EmbeddingAdapter, EmbeddingModelInfo
from codematch.embedding_experiment import assert_frozen_dataset
from codematch.expanded_benchmark import DEFAULT_OUTPUT as EXPANDED_V1_DIR
from codematch.experiment06b_pipeline import DEFAULT_RESULTS_DIR
from codematch.hard_negative_mining import encode_split_functions, mine_hard_negatives_for_split
from codematch.positive_evidence_review import (
    PositiveReviewRecord,
    build_pending_human_review_record,
    run_finite_domain_formal_verification,
    verify_external_human_review,
)


class _DeterministicUnitAdapter(EmbeddingAdapter):
    """Lightweight deterministic adapter strictly for unit-testing mining isolation."""

    def __init__(self, dim: int = 16) -> None:
        self._info = EmbeddingModelInfo(
            adapter_id="unit-test-deterministic-v1",
            model_id="unit/test-only",
            revision="unit-rev-1",
            dimension=dim,
            dtype="float32",
            max_length=128,
            pooling="unit-hash",
            normalization="l2",
            preprocessing="unit-only",
            device="cpu",
            trust_remote_code=False,
            library_versions={"unit": "1.0"},
        )

    @property
    def info(self) -> EmbeddingModelInfo:
        return self._info

    def _encode_batch(self, source_codes):
        rows = []
        for src in source_codes:
            digest = hashlib.sha256(src.encode("utf-8")).digest()
            vec = np.array([b / 255.0 + 0.01 for b in digest[: self._info.dimension]], dtype=np.float32)
            rows.append(vec / np.linalg.norm(vec))
        return np.stack(rows, axis=0)


def test_legacy_expanded_v1_immutability():
    manifest = assert_frozen_dataset(EXPANDED_V1_DIR)
    assert manifest["counts"] == {"functions": 120, "queries": 24, "qrels": 2856}


def test_expanded_v2_schema_validation_and_unique_ids():
    report = validate_v2_dataset_dir(DEFAULT_V2_OUTPUT)
    assert report["valid"] is True, report["errors"]
    functions, queries, qrels = load_validated_dataset(DEFAULT_V2_OUTPUT)
    assert len(functions) == 600
    assert len(queries) == 117
    assert len({f.function_id for f in functions}) == len(functions)
    assert len({f.name for f in functions}) == len(functions)
    assert len({f.family_id for f in functions}) == 117
    assert len({f.metadata["domain"] for f in functions}) == 20


def test_deterministic_v2_generation(tmp_path: Path):
    out_a = tmp_path / "run_a"
    out_b = tmp_path / "run_b"
    res_a = build_dataset_v2(out_a, seed=1506)
    res_b = build_dataset_v2(out_b, seed=1506)
    assert res_a["counts"] == res_b["counts"]
    for name in (
        "functions.py",
        "corpus.jsonl",
        "queries.jsonl",
        "qrels.jsonl",
        "contracts.jsonl",
        "contract_cases.jsonl",
        "function_families.jsonl",
        "source_manifest.jsonl",
        "split_manifest.json",
        "quarantine.jsonl",
        "dataset_manifest.json",
    ):
        assert sha256_file(out_a / name) == sha256_file(out_b / name), f"non-deterministic {name}"


def test_v1_four_plus_one_collision_audit_and_clone_detection():
    audit = audit_expanded_v1_collisions(EXPANDED_V1_DIR)
    assert audit["reported_06a_collision_count"] == 4
    assert audit["additional_alpha_collision_count"] == 1
    assert audit["additional_alpha_collisions"][0]["pair"] == ["unique_order_dict", "unique_characters"]
    assert normalized_source_hash("def f1(a):\n    return a + 1") == normalized_source_hash("def f2(a):\n    return a + 1")
    assert alpha_normalized_ast_hash("def f1(x):\n    return x + 1") == alpha_normalized_ast_hash("def f2(y):\n    return y + 1")


def test_connected_component_splitting_and_zero_leakage():
    functions, queries, _ = load_validated_dataset(DEFAULT_V2_OUTPUT)
    split_manifest = json.loads((DEFAULT_V2_OUTPUT / "split_manifest.json").read_text(encoding="utf-8"))
    assert split_manifest["leakage_audit"]["violation_count"] == 0
    by_name = {f.name: f for f in functions}
    # All 5 resolved collision pairs must stay within the same split
    for a, b in (
        ("any_occurrence", "contains_target"),
        ("reverse_text", "reversed_text_value"),
        ("min_instead_of_max", "min_values_builtin"),
        ("max_instead_of_min", "max_values_builtin"),
        ("unique_order_dict", "unique_characters"),
    ):
        assert by_name[a].split == by_name[b].split

    # Synthetic chained connected component test: A-B via norm hash, B-C via family -> all 3 same split
    synthetic = [
        {"function_id": "f1", "name": "f1", "family_id": "famA", "duplicate_group_id": None, "content_sha256": "c1", "normalized_source_sha256": "n1", "alpha_normalized_ast_sha256": "a1", "source_type": "controlled_synthetic", "repository_provenance": {}, "is_finite_domain": False},
        {"function_id": "f2", "name": "f2", "family_id": "famB", "duplicate_group_id": None, "content_sha256": "c2", "normalized_source_sha256": "n1", "alpha_normalized_ast_sha256": "a2", "source_type": "controlled_synthetic", "repository_provenance": {}, "is_finite_domain": False},
        {"function_id": "f3", "name": "f3", "family_id": "famB", "duplicate_group_id": None, "content_sha256": "c3", "normalized_source_sha256": "n3", "alpha_normalized_ast_sha256": "a3", "source_type": "controlled_synthetic", "repository_provenance": {}, "is_finite_domain": False},
    ]
    split_out = build_connected_component_splits(synthetic, {}, seed=1506)
    s_map = split_out["split_of_function"]
    assert s_map["f1"] == s_map["f2"] == s_map["f3"]


def test_source_hash_license_and_contract_validation():
    ok, _ = validate_license_spdx("MIT")
    assert ok is True
    bad, reason = validate_license_spdx("UNKNOWN-AMBIGUOUS")
    assert bad is False and "unapproved" in reason

    issues = validate_source_provenance(
        source_type="verified_open_source",
        provenance={"repository_url": "https://example.org/repo", "commit_sha": "short"},
        license_spdx=None,
        source_code="def a():\n    return 1\n",
        expected_sha256="0" * 64,
    )
    assert "content_sha256_mismatch" in issues
    assert "missing_license_spdx" in issues
    assert "invalid_external_commit_sha" in issues

    with pytest.raises(DatasetValidationError):
        ContractSpec(
            domain_kind="finite_empty",
            input_contract="x",
            output_contract="y",
            assumptions="z",
            exception_contract="none",
            is_finite_domain=True,
            finite_domain_inputs=(),
        )


def test_independent_review_evidence_enforcement():
    functions, _, _ = load_validated_dataset(DEFAULT_V2_OUTPUT)
    by_name = {f.name: f for f in functions}
    q = by_name["sum_values_builtin"]
    c = by_name["sum_values_for"]

    # Automated/LLM reviewer cannot set independently_reviewed_contract=True
    with pytest.raises(ValueError):
        PositiveReviewRecord(
            review_id="rev:bad",
            function_pair=(q.function_id, c.function_id),
            contract_revision=DATASET_V2_REVISION,
            reviewer_identity="codex-agent",
            reviewer_type="automated_review_queue",
            evidence_sources=("test",),
            domain_compatibility="same",
            output_compatibility="same",
            exception_compatibility="same",
            mutation_compatibility="same",
            reviewed_test_coverage={},
            review_decision="needs_additional_evidence",
            review_justification="attempt",
            timestamp="2026-12-11T00:00:00+00:00",
            source_hashes={q.function_id: q.content_sha256, c.function_id: c.content_sha256},
            independently_reviewed_contract=True,
            positive_evidence_type="none_pending_review",
        )

    # Codex/LLM identity posing as independent_human is rejected
    with pytest.raises(ValueError):
        verify_external_human_review(
            {
                "review_id": "rev:fake-human",
                "reviewer_type": "independent_human",
                "reviewer_identity": "Codex-Bot",
                "review_decision": "approved",
                "source_hashes": {q.function_id: q.content_sha256, c.function_id: c.content_sha256},
            },
            q,
            c,
        )

    # Source hash mismatch rejected
    with pytest.raises(ValueError):
        verify_external_human_review(
            {
                "review_id": "rev:stale",
                "reviewer_type": "independent_human",
                "reviewer_identity": "Dr. Jane Reviewer",
                "review_decision": "approved",
                "source_hashes": {q.function_id: "0" * 64, c.function_id: c.content_sha256},
            },
            q,
            c,
        )


def test_real_behavioral_worker_v2_counterexample_quarantine_and_formal_proof():
    functions, _, _ = load_validated_dataset(DEFAULT_V2_OUTPUT)
    by_name = {f.name: f for f in functions}
    registry = DatasetV2FixtureRegistry(DEFAULT_V2_OUTPUT)
    engine = BehavioralEngineV2(runner=BehavioralRunnerV2(registry=registry, batch_size=32))
    factory = V2CaseFactory(DEFAULT_V2_OUTPUT)

    # Quarantined legacy duplicate alias must be denied by default-deny registry
    assert registry.is_allowed(by_name["any_occurrence"].function_id) is False
    assert registry.is_allowed(by_name["sum_values_builtin"].function_id) is True

    # Real worker negative counterexample
    q = by_name["sum_values_builtin"]
    neg = by_name["sum_values_fast"]
    cases = factory.generate_pair_cases(q, neg, seed=1506)
    res = engine.compare_pairs_batched([(q.function_id, neg.function_id, cases)])[0]
    assert res.classification == "incompatible"
    assert res.failed_case_count >= 1

    # Unbounded compatible pair goes to review queue, NOT auto-approved
    pos = by_name["sum_values_for"]
    pos_cases = factory.generate_pair_cases(q, pos, seed=1506)
    pos_res = engine.compare_pairs_batched([(q.function_id, pos.function_id, pos_cases)])[0]
    assert pos_res.classification == "compatible_on_tested_inputs"
    queue_rec = build_pending_human_review_record(q, pos, pos_cases, pos_res)
    assert queue_rec.review_decision == "needs_additional_evidence"
    assert queue_rec.independently_reviewed_contract is False
    assert queue_rec.evidence_id is None

    # Finite-domain exhaustive formal verification via real worker
    fam_map = {f.family_id: f for f in all_v2_families()}
    f_q = by_name["month_to_quarter_div"]
    f_c = by_name["month_to_quarter_branch"]
    manifest = json.loads((DEFAULT_V2_OUTPUT / "dataset_manifest.json").read_text(encoding="utf-8"))
    formal_recs, _ = run_finite_domain_formal_verification(
        engine,
        fam_map,
        [(f_q, f_c)],
        artifact_sha256=manifest["artifacts"]["functions.py"],
        timestamp="2026-12-11T00:00:00+00:00",
    )
    assert len(formal_recs) == 1
    assert formal_recs[0].review_decision == "approved"
    assert formal_recs[0].positive_evidence_type == "formal_exhaustive_domain_proof"
    assert formal_recs[0].independently_reviewed_contract is False
    assert formal_recs[0].reviewed_test_coverage["tested_case_count"] == 12


def test_triplet_eligibility_test_exclusion_and_determinism(tmp_path: Path):
    functions, queries, _ = load_validated_dataset(DEFAULT_V2_OUTPUT)
    by_name = {f.name: f for f in functions}

    # Mining must refuse 'test' split
    with pytest.raises(ValueError):
        encode_split_functions(
            functions,
            split="test",
            adapter=_DeterministicUnitAdapter(),
            cache_dir=tmp_path / "cache",
            dataset_id=DATASET_V2_ID,
        )

    # Pick one train family and one test family
    train_fam = next(f.family_id for f in functions if f.split == "train")
    test_fam = next(f.family_id for f in functions if f.split == "test")
    train_members = [f for f in functions if f.family_id == train_fam]
    test_members = [f for f in functions if f.family_id == test_fam]
    tr_a = next(f for f in train_members if f.metadata["role"] == "equivalent_1")
    tr_p = next(f for f in train_members if f.metadata["role"] == "equivalent_2")
    tr_n = next(f for f in train_members if f.metadata["role"] == "hard_negative_1" and f.metadata["review_status"] != "quarantined")
    te_a = next(f for f in test_members if f.metadata["role"] == "equivalent_1")
    te_p = next(f for f in test_members if f.metadata["role"] == "equivalent_2")
    te_n = next(f for f in test_members if f.metadata["role"] == "hard_negative_1")

    pos_rows = [
        # Include reverse pair (tr_p, tr_a) to verify anti-inflation deduplication
        {"query_function_id": tr_a.function_id, "candidate_function_id": tr_p.function_id, "evidence_id": "frmpos:1", "positive_evidence_type": "formal_exhaustive_domain_proof", "independently_reviewed_contract": False},
        {"query_function_id": tr_p.function_id, "candidate_function_id": tr_a.function_id, "evidence_id": "frmpos:1", "positive_evidence_type": "formal_exhaustive_domain_proof", "independently_reviewed_contract": False},
        # Include test split pair to verify exclusion
        {"query_function_id": te_a.function_id, "candidate_function_id": te_p.function_id, "evidence_id": "frmpos:test", "positive_evidence_type": "formal_exhaustive_domain_proof", "independently_reviewed_contract": False},
    ]
    neg_rows = [
        {"query_function_id": tr_a.function_id, "candidate_function_id": tr_n.function_id, "evidence_id": "negcx:1", "negative_source": "codet5p_frozen_hard_negative_mining", "codet5p_cosine_similarity": 0.9},
        {"query_function_id": tr_p.function_id, "candidate_function_id": tr_n.function_id, "evidence_id": "negcx:2", "negative_source": "codet5p_frozen_hard_negative_mining", "codet5p_cosine_similarity": 0.85},
        {"query_function_id": te_a.function_id, "candidate_function_id": te_n.function_id, "evidence_id": "negcx:test", "negative_source": "behavioral_within_family"},
    ]
    out1 = export_v2_contrastive_triplets(functions, queries, pos_rows, neg_rows)
    out2 = export_v2_contrastive_triplets(functions, queries, pos_rows, neg_rows)
    assert out1["train_triplets"] == out2["train_triplets"]
    assert len(out1["train_triplets"]) == 1  # reverse pair deduplicated; test pair excluded
    assert out1["dev_triplets"] == []
    assert out1["leakage_report"]["violation_count"] == 0
    assert out1["fine_tuning_ready"] is False


def test_experiment_06b_result_artifacts_and_hashes():
    manifest_path = DEFAULT_RESULTS_DIR / "experiment_manifest.json"
    if not manifest_path.is_file():
        pytest.skip("experiment_06b results not generated yet")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for name, expected_sha in manifest["artifact_hashes"].items():
        path = DEFAULT_RESULTS_DIR / name
        assert path.is_file(), f"missing result artifact {name}"
        assert sha256_file(path) == expected_sha, f"SHA-256 mismatch for {name}"
    leakage = json.loads((DEFAULT_RESULTS_DIR / "leakage_report.json").read_text(encoding="utf-8"))
    assert leakage["violation_count"] == 0
    metrics = json.loads((DEFAULT_RESULTS_DIR / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["dataset"]["total_function_count"] == 600
    assert metrics["dataset"]["unique_family_count"] == 117
    assert metrics["integrity"]["split_leakage_count"] == 0
    assert metrics["training_readiness"]["fine_tuning_ready"] is False
