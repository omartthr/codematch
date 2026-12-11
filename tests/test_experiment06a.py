"""Focused regression checks for v1.5 evidence and fail-closed export."""

from dataclasses import replace

import pytest

from codematch.behavioral_cases import BehavioralCaseFactory
from codematch.behavioral_comparison import BehavioralCompatibilityEngine
from codematch.behavioral_label_validator import validate_label
from codematch.behavioral_test_generator import domain_relation, generate_cases, input_domain_status
from codematch.contrastive_dataset_exporter import export_triplets, leakage_audit, normalized_source_hash
from codematch.dataset import DatasetValidationError, load_validated_dataset
from codematch.expanded_benchmark import DEFAULT_OUTPUT


def _records():
    functions, _, _ = load_validated_dataset(DEFAULT_OUTPUT)
    return functions, {item.name: item for item in functions}


def test_generation_is_seeded_and_detects_narrow_domain():
    functions, by_name = _records()
    factory = BehavioralCaseFactory(functions)
    query = by_name["sum_values_builtin"]
    candidate = by_name["average_values_builtin"]
    first = generate_cases(factory, query, candidate, seed=9)
    second = generate_cases(factory, query, candidate, seed=9)
    assert [case.to_dict() for case in first] == [case.to_dict() for case in second]
    assert [case.to_dict() for case in first] != [case.to_dict() for case in generate_cases(factory, query, candidate, seed=10)]
    assert input_domain_status(query, candidate, ([],)) == "query_only_valid"
    assert input_domain_status(query, candidate, ([2, 9, 4],)) == "valid_shared_domain"
    assert input_domain_status(query, candidate, (["2"],)) == "out_of_domain"
    string_record = replace(candidate, input_contract="text is a string.")
    assert domain_relation(query, string_record) == "disjoint_declared_domains"
    assert input_domain_status(query, string_record, ([2],)) == "query_only_valid"
    assert input_domain_status(query, string_record, ("a",)) == "candidate_only_valid"
    assert {"negative_values", "duplicate_values", "boundary_input"}.issubset({case.category for case in first})


def test_worker_counterexample_and_conservative_positive():
    functions, by_name = _records()
    factory = BehavioralCaseFactory(functions)
    engine = BehavioralCompatibilityEngine()
    query = by_name["max_values_for"]
    different = by_name["min_values_for"]
    cases = [case for case in generate_cases(factory, query, different) if case.args == ([2, 9, 4],)]
    assert len(cases) == 1
    result = engine.compare_pair(query.function_id, different.function_id, cases)
    audit = validate_label(query, different, cases, result, "equivalent")
    assert audit["training_eligibility"] == "negative_counterexample_verified"
    assert audit["suspected_labeling_issue"]
    assert audit["counterexamples"][0]["input_domain_status"] == "valid_shared_domain"
    same = by_name["max_values_sorted"]
    cases = [case for case in generate_cases(factory, query, same) if case.args == ([2, 9, 4],)]
    result = engine.compare_pair(query.function_id, same.function_id, cases)
    audit = validate_label(query, same, cases, result, "equivalent")
    assert audit["training_eligibility"] == "needs_manual_review"


def test_export_rejects_missing_evidence_and_cross_split():
    functions, by_name = _records()
    anchor = by_name["sum_values_builtin"]
    positive = by_name["sum_values_for"]
    negative = by_name["sum_absolute_values"]
    base = {"query_function_id": anchor.function_id, "suspected_labeling_issue": False}
    pos = {**base, "candidate_function_id": positive.function_id, "training_eligibility": "positive_verified_for_training", "evidence_id": "reviewed-1"}
    neg = {**base, "candidate_function_id": negative.function_id, "training_eligibility": "negative_counterexample_verified", "counterexamples": [{"evidence_id": "worker-1"}]}
    train, _, leakage = export_triplets(functions, [pos, neg])
    assert leakage["violation_count"] > 0
    assert train == []
    train, _, _ = export_triplets([anchor, positive, negative], [pos, neg])
    assert len(train) == 1
    assert train[0]["positive_evidence_id"] == "reviewed-1"
    train, _, _ = export_triplets([anchor, positive, negative], [{**pos, "evidence_id": None}, neg])
    assert train == []
    train, _, _ = export_triplets([anchor, positive, negative], [pos, pos, neg, neg])
    assert len(train) == 1
    train, _, _ = export_triplets([anchor, positive, negative], [{**pos, "suspected_labeling_issue": True}, neg])
    assert train == []
    unlicensed = replace(negative, source=replace(negative.source, license_spdx=None))
    train, _, _ = export_triplets([anchor, positive, unlicensed], [pos, neg])
    assert train == []
    with pytest.raises(DatasetValidationError):
        replace(negative, content_sha256="0" * 64)
    cross = replace(negative, split="dev")
    train, _, _ = export_triplets([anchor, positive, cross], [pos, neg])
    assert train == []


def test_normalized_source_and_family_leakage():
    functions, by_name = _records()
    assert normalized_source_hash("def a(x):\n    return x + 1") == normalized_source_hash("def b(x):\n    return x + 1")
    anchor = by_name["sum_values_builtin"]
    related = replace(by_name["sum_values_for"], split="dev")
    report = leakage_audit([anchor, related])
    assert any(row["kind"] == "family" for row in report["violations"])
