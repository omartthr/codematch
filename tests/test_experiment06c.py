"""Automated test suite for Experiment 06C: Multi-Language LanguageAdapter,
Dataset v3 (expanded_v3) extraction/integrity, split-isolated hard-negative
mining, zero-inflation contrastive export, and persisted artifact verification.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Sequence

import numpy as np
import pytest

from codematch.dataset import (
    FunctionRecord,
    ParameterRecord,
    SourceReference,
    load_validated_dataset,
    read_jsonl,
    source_sha256,
    validate_dataset,
)
from codematch.dataset_v2_schema import sha256_file
from codematch.dataset_v3_builder import (
    ALLOWED_V3_LICENSES,
    DATASET_V3_REVISION,
    DEFAULT_V3_OUTPUT,
    detokenize_xlcost_clike,
    detokenize_xlcost_python,
)
from codematch.dataset_v3_integrity import (
    audit_v3_split_leakage,
    build_v3_connected_component_splits,
    detect_v3_duplicate_and_near_clone_clusters,
)
from codematch.embedding import EmbeddingModelInfo
from codematch.experiment06c_pipeline import (
    DEFAULT_RESULTS_DIR,
    export_v3_contrastive_triplets,
    mine_v3_hard_negatives_for_split,
)
from codematch.language_adapter import (
    SUPPORTED_LANGUAGES,
    extract_functions_from_source,
    get_language_adapter,
)


class _DeterministicStubAdapter:
    """Fast deterministic embedding adapter for unit-testing mining isolation."""

    def __init__(self, dim: int = 32) -> None:
        self._info = EmbeddingModelInfo(
            adapter_id="stub",
            model_id="stub-multilang-embedder",
            revision="test-v1",
            dimension=dim,
            dtype="float32",
            max_length=256,
            pooling="mean",
            normalization="l2",
            preprocessing="raw",
            device="cpu",
            trust_remote_code=False,
            library_versions={},
        )

    @property
    def info(self) -> EmbeddingModelInfo:
        return self._info

    def encode_batch(self, texts: Sequence[str]) -> np.ndarray:
        rows = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            arr = np.frombuffer(digest, dtype=np.uint8).astype(np.float32)[: self._info.dimension]
            arr = arr - float(arr.mean())
            norm = float(np.linalg.norm(arr)) or 1.0
            rows.append(arr / norm)
        return np.vstack(rows).astype(np.float32)


# ---------------------------------------------------------------------------
# 1. Multi-Language LanguageAdapter Tests (Python, Java, C++)
# ---------------------------------------------------------------------------

def test_language_adapter_capabilities_and_default_deny() -> None:
    assert SUPPORTED_LANGUAGES == frozenset({"python", "java", "cpp"})
    py = get_language_adapter("python")
    java = get_language_adapter("java")
    cpp = get_language_adapter("cpp")

    assert py.capabilities.can_parse is True
    assert py.capabilities.can_run_behavioral_worker is True
    assert java.capabilities.can_parse is True
    assert java.capabilities.can_run_behavioral_worker is False
    assert cpp.capabilities.can_parse is True
    assert cpp.capabilities.can_run_behavioral_worker is False

    with pytest.raises(ValueError):
        get_language_adapter("rust")


def test_alpha_renaming_invariance_across_python_java_cpp() -> None:
    py_a = "def add_vals(x, y):\n    # comment\n    res = x + y\n    return res\n"
    py_b = "def sum_nums(a, b):\n    out = a + b\n    return out\n"
    py_diff = "def sub_nums(a, b):\n    out = a - b\n    return out\n"
    fa, fb, fc = (
        extract_functions_from_source(py_a, "python")[0],
        extract_functions_from_source(py_b, "python")[0],
        extract_functions_from_source(py_diff, "python")[0],
    )
    assert fa.normalized_ast_sha256 == fb.normalized_ast_sha256
    assert fa.normalized_ast_sha256 != fc.normalized_ast_sha256

    java_a = "class S { int addVals(int x, int y) { /* c */ int r = x + y; return r; } }"
    java_b = "class T { int sumNums(int a, int b) { int out = a + b; return out; } }"
    java_diff = "class T { int mulNums(int a, int b) { int out = a * b; return out; } }"
    ja, jb, jc = (
        extract_functions_from_source(java_a, "java")[0],
        extract_functions_from_source(java_b, "java")[0],
        extract_functions_from_source(java_diff, "java")[0],
    )
    assert ja.normalized_ast_sha256 == jb.normalized_ast_sha256
    assert ja.normalized_ast_sha256 != jc.normalized_ast_sha256

    cpp_a = "int add_vals(int x, int y) { // c\n int r = x + y; return r; }"
    cpp_b = "int sum_nums(int a, int b) { int out = a + b; return out; }"
    cpp_diff = "int sub_nums(int a, int b) { int out = a - b; return out; }"
    ca, cb, cc = (
        extract_functions_from_source(cpp_a, "cpp")[0],
        extract_functions_from_source(cpp_b, "cpp")[0],
        extract_functions_from_source(cpp_diff, "cpp")[0],
    )
    assert ca.normalized_ast_sha256 == cb.normalized_ast_sha256
    assert ca.normalized_ast_sha256 != cc.normalized_ast_sha256


def test_xlcost_detokenizers_produce_clean_parseable_code() -> None:
    raw_py = (
        "def maxPresum ( a , b ) : NEW_LINE INDENT X = max ( a [ 0 ] , 0 ) NEW_LINE "
        "for i in range ( 1 , len ( a ) ) : NEW_LINE INDENT a [ i ] += a [ i - 1 ] NEW_LINE "
        "X = max ( X , a [ i ] ) NEW_LINE DEDENT return X NEW_LINE DEDENT"
    )
    py_src = detokenize_xlcost_python(raw_py)
    py_tree, _ = get_language_adapter("python").parse_tree(py_src)
    assert not py_tree.has_error
    py_fns = extract_functions_from_source(py_src, "python")
    assert len(py_fns) == 1
    assert py_fns[0].name == "maxPresum"
    assert py_fns[0].parameters == ("a", "b")

    raw_java = (
        "class GFG { static int sumArr ( int [ ] a ) { int s = 0 ; "
        "for ( int i = 0 ; i < a . length ; i ++ ) { s += a [ i ] ; } return s ; } }"
    )
    java_src = detokenize_xlcost_clike(raw_java)
    j_tree, _ = get_language_adapter("java").parse_tree(java_src)
    assert not j_tree.has_error
    j_fns = extract_functions_from_source(java_src, "java")
    assert len(j_fns) == 1
    assert j_fns[0].name == "sumArr"


# ---------------------------------------------------------------------------
# 2. Connected-Component Splitting & Leakage Detection Unit Tests
# ---------------------------------------------------------------------------

def test_connected_component_keeps_alpha_duplicate_in_same_split_and_audit_catches_leaks() -> None:
    sources = [
        ("f1", "python", "fam_a", "def f1(x, y):\n    z = x + y\n    return z\n"),
        # Alpha-renamed duplicate in a DIFFERENT family -> must be linked into same split!
        ("f2", "python", "fam_b", "def f2(a, b):\n    c = a + b\n    return c\n"),
        ("f3", "java", "fam_c", "class C { int f3(int x) { int r = x * 2; return r; } }"),
        ("f4", "cpp", "fam_d", "int f4(int x) { int r = x - 3; return r; }"),
        ("f5", "python", "fam_e", "def f5(xs):\n    t = 0\n    for v in xs:\n        t += v\n    return t\n"),
    ]
    records = []
    for fid, lang, fam, src in sources:
        ext = extract_functions_from_source(src, lang)[0]
        records.append(
            {
                "function_id": fid,
                "name": ext.name,
                "language": lang,
                "family_id": fam,
                "source_code": ext.source_code,
                "content_sha256": ext.content_sha256,
                "normalized_ast_sha256": ext.normalized_ast_sha256,
                "ast_label_multiset": dict(ext.ast_label_multiset),
                "source_dataset": "unit_test",
                "duplicate_group_id": None,
                "canonical_title_key": None,
            }
        )
    dup = detect_v3_duplicate_and_near_clone_clusters(records)
    assert dup["counts"]["alpha_normalized_ast_duplicate_clusters"] == 1

    split_info = build_v3_connected_component_splits(records, dup["near_clone_cluster_of"], seed=42)
    assert split_info["split_of_function_id"]["f1"] == split_info["split_of_function_id"]["f2"]

    # Build FunctionRecords and intentionally break split isolation to confirm auditor catches it
    fn_recs = [
        FunctionRecord(
            function_id=r["function_id"],
            language=r["language"],
            name=r["name"],
            qualified_name=r["name"],
            source_code=r["source_code"],
            parameters=(ParameterRecord(name="x", position=0),),
            source=SourceReference(
                kind="core", dataset="unit", path="unit.py", start_line=1, end_line=3, license_spdx="MIT"
            ),
            split="train" if r["function_id"] == "f1" else "test",
            family_id=r["family_id"],
            content_sha256=r["content_sha256"],
            metadata={"normalized_ast_sha256": r["normalized_ast_sha256"]},
        )
        for r in records[:2]
    ]
    audit = audit_v3_split_leakage(fn_recs, [], near_clone_cluster_of={})
    assert audit["zero_leakage"] is False
    assert audit["counts"]["alpha_normalized_ast_leakage"] == 1


def test_mining_and_export_forbid_test_split_and_avoid_reverse_inflation(tmp_path: Path) -> None:
    stub = _DeterministicStubAdapter()
    fn_specs = [
        ("t1", "python", "fam1", "train", "def a(x):\n    return x + 1\n", "equivalent", False),
        ("t2", "java", "fam1", "train", "class S { int a(int x) { return x + 1; } }", "equivalent", False),
        ("t3", "cpp", "fam2", "train", "int b(int x) { return x * 3; }", "equivalent", False),
        ("t4", "python", "fam2", "train", "def b(x):\n    return x * 3\n", "equivalent", False),
        ("tq", "python", "fam1", "train", "def a_dup(x):\n    return x + 1\n", "quarantined_alias", True),
        ("te", "python", "fam3", "test", "def c(x):\n    return x - 5\n", "equivalent", False),
    ]
    fns = []
    for fid, lang, fam, sp, src, srole, quar in fn_specs:
        ext = extract_functions_from_source(src, lang)[0]
        fns.append(
            FunctionRecord(
                function_id=fid,
                language=lang,
                name=ext.name,
                qualified_name=ext.qualified_name,
                source_code=ext.source_code,
                parameters=(ParameterRecord(name="x", position=0),),
                source=SourceReference(
                    kind="core", dataset="unit", path="u", start_line=1, end_line=2, license_spdx="Apache-2.0"
                ),
                split=sp,
                family_id=fam,
                content_sha256=ext.content_sha256,
                metadata={
                    "semantic_role": srole,
                    "quarantined": quar,
                    "source_dataset": "humaneval_x",
                    "license_tier": "permissive_external",
                    "positive_evidence_type": "external_benchmark_unit_tested_parallel",
                    "normalized_ast_sha256": ext.normalized_ast_sha256,
                    "near_clone_cluster_id": None,
                },
            )
        )

    with pytest.raises(ValueError):
        mine_v3_hard_negatives_for_split(fns, split="test", adapter=stub, cache_dir=tmp_path, dataset_id="unit")
    with pytest.raises(ValueError):
        export_v3_contrastive_triplets(fns, split="test", mined_by_anchor={}, v2_formal_positives=set())

    mined = mine_v3_hard_negatives_for_split(fns, split="train", adapter=stub, cache_dir=tmp_path, dataset_id="unit")
    exported = export_v3_contrastive_triplets(
        fns,
        split="train",
        mined_by_anchor=mined["mined_by_anchor"],
        v2_formal_positives=set(),
    )
    triplets = exported["triplets"]
    assert len(triplets) == 2  # Exactly 1 per canonical positive pair (fam1: t1-t2, fam2: t3-t4)
    all_ids = {
        fid
        for t in triplets
        for fid in (t["anchor_function_id"], t["positive_function_id"], t["hard_negative_function_id"])
    }
    assert "tq" not in all_ids  # Quarantined excluded
    assert "te" not in all_ids  # Test split strictly excluded


# ---------------------------------------------------------------------------
# 3. Persisted Experiment 06C Artifacts & Integrity Verification
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (DEFAULT_V3_OUTPUT / "dataset_manifest.json").exists(),
    reason="Experiment 06C dataset has not been built yet",
)
def test_persisted_expanded_v3_dataset_integrity_and_policy() -> None:
    report = validate_dataset(DEFAULT_V3_OUTPUT)
    assert report.valid, f"expanded_v3 validation errors: {report.errors[:5]}"

    functions, queries, qrels = load_validated_dataset(DEFAULT_V3_OUTPUT)
    langs = {fn.language for fn in functions}
    assert langs == {"python", "java", "cpp"}
    assert len(functions) >= 2000

    for fn in functions:
        assert fn.source.license_spdx in ALLOWED_V3_LICENSES
        assert fn.metadata.get("dataset_revision") == DATASET_V3_REVISION
        if fn.metadata.get("source_type") == "verified_open_source":
            assert fn.metadata.get("execution_eligibility") == "blocked_unreviewed_external"
            assert fn.metadata.get("can_run_behavioral_worker") is False
        if fn.language in {"java", "cpp"}:
            assert fn.metadata.get("can_run_behavioral_worker") is False

    ds_manifest = json.loads((DEFAULT_V3_OUTPUT / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert ds_manifest["zero_leakage"] is True
    for name, expected_sha in ds_manifest["artifact_sha256"].items():
        assert sha256_file(DEFAULT_V3_OUTPUT / name) == expected_sha


@pytest.mark.skipif(
    not (DEFAULT_RESULTS_DIR / "experiment_manifest.json").exists(),
    reason="Experiment 06C pipeline results have not been generated yet",
)
def test_persisted_experiment06c_results_hashes_and_zero_test_leakage() -> None:
    exp_manifest = json.loads((DEFAULT_RESULTS_DIR / "experiment_manifest.json").read_text(encoding="utf-8"))
    for name, expected_sha in exp_manifest["artifact_sha256"].items():
        assert sha256_file(DEFAULT_RESULTS_DIR / name) == expected_sha

    leakage = json.loads((DEFAULT_RESULTS_DIR / "leakage_report.json").read_text(encoding="utf-8"))
    assert leakage["zero_leakage"] is True
    assert leakage["total_leakage_count"] == 0

    functions, _, _ = load_validated_dataset(DEFAULT_V3_OUTPUT)
    by_id = {fn.function_id: fn for fn in functions}
    split_by_id = {fn.function_id: fn.split for fn in functions}
    quarantined_ids = {fn.function_id for fn in functions if fn.metadata.get("quarantined")}

    for split_name, fname in (("train", "contrastive_train.jsonl"), ("dev", "contrastive_dev.jsonl")):
        rows = [row for _, row in read_jsonl(DEFAULT_RESULTS_DIR / fname)]
        assert len(rows) > 0
        seen_canon_pos = set()
        for row in rows:
            a = row["anchor_function_id"]
            p = row["positive_function_id"]
            n = row["hard_negative_function_id"]
            assert split_by_id[a] == split_name
            assert split_by_id[p] == split_name
            assert split_by_id[n] == split_name
            assert a not in quarantined_ids and p not in quarantined_ids and n not in quarantined_ids
            # Hard-negative v2 functions must NEVER be paired as anchor or positive!
            assert by_id[a].metadata.get("semantic_role") == "equivalent"
            assert by_id[p].metadata.get("semantic_role") == "equivalent"
            assert not str(by_id[a].metadata.get("legacy_role", "")).startswith("hard_negative")
            assert not str(by_id[p].metadata.get("legacy_role", "")).startswith("hard_negative")
            canon = (min(a, p), max(a, p))
            assert canon not in seen_canon_pos, f"duplicate canonical positive pair {canon}"
            seen_canon_pos.add(canon)

    metrics = json.loads((DEFAULT_RESULTS_DIR / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["hard_negative_mining"]["test_split_touched_during_mining"] is False
    assert metrics["hard_negative_mining"]["train"]["behavioral_verified_merged_count"] > 0
    assert metrics["contrastive_export"]["train"]["by_positive_evidence_type"].get("formal_exhaustive_domain_proof", 0) > 0
    assert metrics["contrastive_export"]["train"]["by_negative_evidence_type"].get("behavioral_worker_counterexample_verified", 0) > 0
    assert metrics["contrastive_export"]["train"]["by_pair_type"].get("cross_language", 0) > 0
    assert metrics["contrastive_export"]["train"]["by_pair_type"].get("within_language", 0) > 0
    assert metrics["baseline_test_evaluation_frozen_codet5p"]["overall"]["evaluated_queries"] > 0
    assert metrics["baseline_test_evaluation_frozen_codet5p"]["function_name_masked"]["overall"]["evaluated_queries"] > 0
