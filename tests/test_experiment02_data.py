import json

from codematch.dataset import validate_dataset
from codematch.experiment02_data import (
    EXPERIMENT_01,
    LEGACY_LABEL_MAP,
    build_dataset,
    build_records,
)
from codematch.experiment02_evaluate import evaluate_ast_baselines


def test_importer_preserves_all_functions_pairs_labels_and_assumptions(tmp_path):
    functions, queries, qrels = build_records()
    legacy_pairs = json.loads(
        (EXPERIMENT_01 / "pairs.json").read_text(encoding="utf-8")
    )

    assert len(functions) == 20
    assert len(queries) == 8
    assert len(qrels) == len(legacy_pairs) == 13
    for qrel, pair in zip(qrels, legacy_pairs):
        assert qrel.legacy_label == pair["expected"]
        assert qrel.label == LEGACY_LABEL_MAP[pair["expected"]]
        assert qrel.assumptions == pair["assumptions"]
        assert qrel.metadata["legacy_pair"] == [pair["a"], pair["b"]]


def test_generated_dataset_is_valid_and_deterministic(tmp_path):
    first_manifest = build_dataset(tmp_path)
    first_contents = {
        name: (tmp_path / name).read_bytes()
        for name in ("corpus.jsonl", "queries.jsonl", "qrels.jsonl", "manifest.json")
    }
    second_manifest = build_dataset(tmp_path)
    second_contents = {
        name: (tmp_path / name).read_bytes()
        for name in ("corpus.jsonl", "queries.jsonl", "qrels.jsonl", "manifest.json")
    }

    assert first_manifest == second_manifest
    assert first_contents == second_contents
    report = validate_dataset(tmp_path)
    assert report.valid
    assert report.counts == {"functions": 20, "queries": 8, "qrels": 13, "unknown_qrels": 0}


def test_manifest_detects_artifact_tampering(tmp_path):
    build_dataset(tmp_path)
    qrels_path = tmp_path / "qrels.jsonl"
    qrels_path.write_text(qrels_path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    report = validate_dataset(tmp_path)
    assert "artifact_hash_mismatch" in {issue.code for issue in report.errors}


def test_known_near_duplicates_and_families_share_sanity_split():
    functions, _, _ = build_records()
    sums = [record for record in functions if record.family_id == "aggregation.sum"]
    builtin_variants = [
        record for record in sums if record.duplicate_group_id == "near_duplicate.sum_builtin_call"
    ]
    assert len(sums) == 5
    assert len(builtin_variants) == 4
    assert {record.split for record in sums} == {"sanity"}


def test_ast_baselines_run_on_generated_dataset(tmp_path):
    dataset_dir = tmp_path / "dataset"
    build_dataset(dataset_dir)
    result = evaluate_ast_baselines(dataset_dir, output_path=None)

    assert set(result["methods"]) == {"raw_ast", "normalized_ast"}
    for metrics in result["methods"].values():
        assert metrics["query_count"] == 8
        assert metrics["evaluated_query_count"] == 6
        assert metrics["skipped_no_positive"] == 2
        assert 0 <= metrics["mrr"] <= 1
        assert 0 <= metrics["ndcg_at_k"][3] <= 1
