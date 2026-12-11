import hashlib
import json

from codematch.dataset import detect_split_leakage, load_validated_dataset, read_jsonl, validate_dataset
from codematch.expanded_ast_experiment import run_experiment
from codematch.expanded_benchmark import build_dataset
from codematch.functional_validation import validate_functions


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def test_expanded_dataset_has_required_scale_diversity_and_complete_labels(tmp_path):
    dataset = tmp_path / "dataset"
    manifest = build_dataset(dataset)
    functions, queries, qrels = load_validated_dataset(dataset)

    assert manifest["counts"] == {"functions": 120, "queries": 24, "qrels": 2856}
    assert manifest["category_count"] == 12
    assert manifest["family_count"] == 24
    assert manifest["split_counts"] == {"dev": 30, "test": 30, "train": 60}
    assert manifest["label_counts"] == {
        "equivalent": 48,
        "functionally_related": 168,
        "non_equivalent": 2640,
    }
    assert not detect_split_leakage(functions)
    assert validate_dataset(dataset).valid

    corpus_ids = {item.function_id for item in functions}
    for query in queries:
        judged = [item for item in qrels if item.query_id == query.query_id]
        assert len(judged) == 119
        assert query.function_id not in {item.corpus_id for item in judged}
        assert {item.corpus_id for item in judged} == corpus_ids - {query.function_id}
        assert sum(item.label == "equivalent" for item in judged) == 2
        assert sum(bool(item.metadata.get("hard_negative")) for item in judged) == 2


def test_every_function_has_contract_metadata_and_controlled_cases(tmp_path):
    dataset = tmp_path / "dataset"
    build_dataset(dataset)
    functions, _, _ = load_validated_dataset(dataset)
    case_rows = [row for _, row in read_jsonl(dataset / "contract_cases.jsonl")]

    assert len(case_rows) == len(functions) == 120
    assert {row["function_id"] for row in case_rows} == {
        item.function_id for item in functions
    }
    for function in functions:
        assert function.input_contract
        assert function.output_contract
        assert function.assumptions
        assert function.exception_behavior
        assert function.metadata["category"]
        assert function.metadata["role"]


def test_functional_validation_executes_contracts_and_counterexamples(tmp_path):
    dataset = tmp_path / "dataset"
    results = tmp_path / "results"
    build_dataset(dataset)
    result = validate_functions(dataset, results)
    assert result["summary"] == {
        "function_count": 120,
        "functions_with_cases": 120,
        "missing_case_count": 0,
        "executed_case_count": 276,
        "equivalent_contract_checks": 228,
        "hard_negative_counterexample_checks": 48,
        "passed": 276,
        "failed": 0,
    }
    assert (results / "functional_validation.json").is_file()


def test_full_corpus_ast_experiment_ranks_every_non_self_candidate(tmp_path):
    dataset = tmp_path / "dataset"
    results = tmp_path / "results"
    build_dataset(dataset)
    validate_functions(dataset, results)
    result = run_experiment(dataset, results)

    assert result["dataset"]["comparison_count_per_method"] == 2856
    assert result["dataset"]["fully_ranked"] is True
    assert result["dataset"]["fully_labelled_except_self"] is True
    assert result["engine"]["embedding_model_used"] is False
    assert result["engine"]["semantic_equivalence_claimed"] is False
    for name in ("raw_ast_full_rankings.jsonl", "normalized_ast_full_rankings.jsonl"):
        rows = [row for _, row in read_jsonl(results / name)]
        assert len(rows) == 24
        assert all(row["candidate_count"] == 119 for row in rows)
        assert all(
            row["query_function_id"] not in {
                candidate["candidate_id"] for candidate in row["candidates"]
            }
            for row in rows
        )
    assert (results / "metrics.csv").is_file()
    assert (results / "experiment_results.json").is_file()


def test_experiment_01_artifacts_remain_byte_identical():
    from codematch.expanded_benchmark import ROOT

    expected = {
        "datasets/experiment_01/functions.py": "7332C8E17620F7C0EC2B757C9B7654765EF41761CC4FDA6A9A426E83F1BE372E",
        "datasets/experiment_01/pairs.json": "E0F23679E737335038B24803A4151A8BF91C7D232AC1658EEBAA46BD71B49F24",
        "results/experiment_01.csv": "A931F1621D33C0828F89BC5B1920A72C2454D36CFA2BAEBBC0AF082B88EBEEBD",
        "results/experiment_01_report.md": "5F9D8924D91482A03607D55FCA7D356ACDE8A36EEC2D2577BB6FAED477115EB9",
    }
    assert {name: file_hash(ROOT / name) for name in expected} == expected
